import base64
import errno
import hashlib
import posixpath
import stat
from .core import safe_relative


def fingerprint(key):
    return 'SHA256:'+base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip('=')


def create_client(server):
    """Use the same explicitly selected host-key behavior for tests and transfers."""
    import paramiko
    client=paramiko.SSHClient()
    mode=server.get('host_key_mode','pinned')
    if mode=='automatic':
        # No persistent cache: rotated keys are accepted on each new connection.
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    elif mode=='pinned':
        expected=server.get('fingerprint','')
        if not expected.startswith('SHA256:'):
            raise ValueError('Pinned mode requires a trusted SHA256 fingerprint')
        class Pinned(paramiko.MissingHostKeyPolicy):
            def missing_host_key(self,client,hostname,key):
                if fingerprint(key)!=expected:
                    raise paramiko.SSHException('Host fingerprint mismatch')
        client.set_missing_host_key_policy(Pinned())
    else:
        raise ValueError('Invalid server verification mode')
    return client


class Remote:
    def __init__(self, server, root, unprotect):
        import paramiko
        self.client = create_client(server)
        try:
            self.client.connect(server['host'],port=int(server.get('port',22)),username=server['username'],
                password=unprotect(server['password']) if server.get('password') else None,
                key_filename=server.get('key_path') or None,
                passphrase=unprotect(server['passphrase']) if server.get('passphrase') else None,
                timeout=30,banner_timeout=30,auth_timeout=30,allow_agent=False,look_for_keys=False)
            self.client.get_transport().set_keepalive(30)
            self.sftp = self.client.open_sftp()
            self.sftp.get_channel().settimeout(60)
            self.root = root.rstrip('/') or '/'
            self.mkdir(self.root)
            self.root = self.sftp.normalize(self.root)
        except Exception:
            self.client.close()
            raise
    def mkdir(self,p):
        current = '/'
        for part in p.split('/'):
            if not part:
                continue
            if part in ('.','..'):
                raise ValueError('Invalid remote path')
            current = posixpath.join(current,part)
            try:
                mode = self.sftp.lstat(current).st_mode
            except OSError as e:
                if e.errno != errno.ENOENT:
                    raise
                self.sftp.mkdir(current,mode=0o700)
                mode = self.sftp.lstat(current).st_mode
            if not stat.S_ISDIR(mode) or stat.S_ISLNK(mode):
                raise ValueError('Remote links/non-directories forbidden')
    def path(self,n):
        rel = safe_relative(n)
        current = self.root
        for part in rel.split('/'):
            current = posixpath.join(current,part)
            try:
                if stat.S_ISLNK(self.sftp.lstat(current).st_mode):
                    raise ValueError('Remote symlinks forbidden')
            except OSError as e:
                if e.errno != errno.ENOENT:
                    raise
        return current
    def files(self, recursive=True):
        def walk(directory,relative=''):
            for item in self.sftp.listdir_attr(directory):
                rel = posixpath.join(relative,item.filename)
                safe_relative(rel)
                if '.sftpsync-' in item.filename or stat.S_ISLNK(item.st_mode):
                    continue
                if stat.S_ISDIR(item.st_mode):
                    if recursive:
                        yield from walk(posixpath.join(directory,item.filename),rel)
                elif stat.S_ISREG(item.st_mode):
                    yield rel,(item.st_size,int(item.st_mtime*1e9))
        yield from walk(self.root)
    def info(self,n):
        s = self.sftp.lstat(self.path(n))
        return s.st_size,int(s.st_mtime*1e9)
    def exists(self,n):
        try:
            self.sftp.lstat(self.path(n)); return True
        except OSError as e:
            if e.errno == errno.ENOENT:
                return False
            raise
    def read(self,n):
        return self.sftp.open(self.path(n),'rb')
    def write(self,n):
        p = self.path(n)
        self.mkdir(posixpath.dirname(p))
        return self.sftp.open(p,'wb')
    def rename(self,a,b):
        self.mkdir(posixpath.dirname(self.path(b)))
        # Standard SFTP rename must reject an existing destination.
        self.sftp.rename(self.path(a),self.path(b))
    def remove(self,n):
        self.sftp.remove(self.path(n))
    def close(self):
        self.client.close()


def scan_fingerprint(host, port=22):
    """Read the presented SSH host key without sending credentials or trusting it."""
    import socket
    import paramiko
    if not host.strip() or not 1 <= int(port) <= 65535:
        raise ValueError('A hostname and valid port are required')
    with socket.create_connection((host.strip(),int(port)),timeout=15) as connection:
        transport=paramiko.Transport(connection)
        try:
            transport.banner_timeout=15
            transport.start_client(timeout=15)
            key=transport.get_remote_server_key()
            return {'fingerprint':fingerprint(key),'algorithm':key.get_name(),'bits':key.get_bits()}
        finally:
            transport.close()
