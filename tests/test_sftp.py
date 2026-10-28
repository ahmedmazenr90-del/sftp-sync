"""Loopback SFTP integration: real SSH transport, authentication and host pinning."""
import errno
import os
from pathlib import Path
import socket
import threading
import time
import paramiko
import pytest
from sftpsync.core import Store, Engine
from sftpsync.remote import Remote, fingerprint


@pytest.fixture
def server(tmp_path):
    root=tmp_path/'sftp'; root.mkdir()
    key=paramiko.RSAKey.generate(2048)
    key_box=[key]
    class Auth(paramiko.ServerInterface):
        def check_auth_password(self,user,password):
            return paramiko.AUTH_SUCCESSFUL if (user,password)==('test','test-only') else paramiko.AUTH_FAILED
        def get_allowed_auths(self,user): return 'password'
        def check_channel_request(self,kind,chanid):
            return paramiko.OPEN_SUCCEEDED if kind=='session' else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
    class Files(paramiko.SFTPServerInterface):
        def path(self,p):
            result=(root/p.lstrip('/')).resolve()
            if not result.is_relative_to(root): raise OSError(errno.EACCES,'escape')
            return result
        def canonicalize(self,p): return '/'+p.strip('/')
        def stat(self,p):
            try: return paramiko.SFTPAttributes.from_stat(self.path(p).stat())
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
        lstat=stat
        def list_folder(self,p):
            try:
                result=[]
                for child in self.path(p).iterdir():
                    a=paramiko.SFTPAttributes.from_stat(child.stat()); a.filename=child.name; result.append(a)
                return result
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
        def mkdir(self,p,attr):
            try: self.path(p).mkdir(); return paramiko.SFTP_OK
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
        def open(self,p,flags,attr):
            try:
                descriptor=os.open(self.path(p),flags,0o600)
                stream=os.fdopen(descriptor,'wb' if flags & os.O_WRONLY else 'rb')
                handle=paramiko.SFTPHandle(flags)
                if flags & os.O_WRONLY: handle.writefile=stream
                else: handle.readfile=stream
                return handle
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
        def rename(self,a,b):
            try: os.link(self.path(a),self.path(b)); self.path(a).unlink(); return paramiko.SFTP_OK
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
        def remove(self,p):
            try: self.path(p).unlink(); return paramiko.SFTP_OK
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
    listener=socket.socket(); listener.bind(('127.0.0.1',0)); listener.listen(5); listener.settimeout(.2)
    stop=threading.Event(); transports=[]
    def serve():
        while not stop.is_set():
            try: sock,_=listener.accept()
            except socket.timeout: continue
            except OSError: break
            t=paramiko.Transport(sock); transports.append(t); t.add_server_key(key_box[0])
            t.set_subsystem_handler('sftp',paramiko.SFTPServer,Files)
            try: t.start_server(server=Auth())
            except (EOFError,ConnectionError,paramiko.SSHException): t.close()
    thread=threading.Thread(target=serve,daemon=True); thread.start()
    config={'host':'127.0.0.1','port':listener.getsockname()[1],'username':'test','password':'test-only','fingerprint':fingerprint(key)}
    def rotate():
        key_box[0]=paramiko.RSAKey.generate(2048)
        return fingerprint(key_box[0])
    config['rotate_key']=rotate
    yield config,root
    stop.set(); listener.close()
    for t in transports: t.close()
    thread.join(timeout=3)


def test_real_sftp_upload_and_download(tmp_path,server):
    config,root=server
    source=tmp_path/'local'; source.mkdir(); (source/'file.txt').write_bytes(b'integration'*10000); os.utime(source/'file.txt',(1,1))
    job={'id':'j','local':str(source),'remote':'/nested/new','direction':'upload','mode':'move','settle':1}
    store=Store(tmp_path/'state'); engine=Engine(store,lambda s,r:Remote(s,r,lambda value:value))
    engine.run_job(job,config)
    assert not (source/'file.txt').exists()
    assert (root/'nested/new/file.txt').read_bytes()==b'integration'*10000
    os.utime(root/'nested/new/file.txt',(1,1))
    job.update(id='download',direction='download')
    engine.run_job(job,config)
    assert (source/'file.txt').read_bytes()==b'integration'*10000
    assert not (root/'nested/new/file.txt').exists()


def test_host_key_mismatch_is_rejected(server):
    config,root=server
    config['fingerprint']='SHA256:incorrect'
    with pytest.raises(paramiko.SSHException): Remote(config,'/',lambda value:value)


def test_discover_host_fingerprint_without_credentials(server):
    from sftpsync.remote import scan_fingerprint
    config,root=server
    result=scan_fingerprint(config['host'],config['port'])
    assert result['fingerprint']==config['fingerprint']
    assert result['algorithm']=='ssh-rsa'
    assert result['bits']==2048


def test_automatic_accepts_new_and_rotated_keys_without_fingerprint(server):
    config,root=server
    config['host_key_mode']='automatic'
    old=config.pop('fingerprint')
    connection=Remote(config,'/automatic',lambda value:value); connection.close()
    assert config['rotate_key']()!=old
    connection=Remote(config,'/automatic',lambda value:value); connection.close()


def test_automatic_still_requires_correct_password(server):
    config,root=server
    config.update(host_key_mode='automatic',password='incorrect')
    with pytest.raises(paramiko.AuthenticationException):
        Remote(config,'/',lambda value:value)


def test_validation_requires_a_pin_only_for_pinned_mode():
    from sftpsync.core import validate
    config={'servers':[{'id':'s','host':'example','username':'user','password':'encrypted','host_key_mode':'automatic'}],'jobs':[]}
    validate(config)
    config['servers'][0]['host_key_mode']='pinned'
    with pytest.raises(ValueError): validate(config)
    config['servers'][0]['host_key_mode']='invalid'
    with pytest.raises(ValueError): validate(config)



def test_real_sftp_root_only_filter_does_not_move_subfolder_files(tmp_path,server):
    config,root=server
    (root/'B2B/Order').mkdir(parents=True)
    for name in ('text.txt','other.txt','Order/text.txt','Order/other.txt'):
        file=root/'B2B'/name;file.write_bytes(name.encode());os.utime(file,(1,1))
    job={'id':'root-only','local':str(tmp_path/'download'),'remote':'/B2B','direction':'download','mode':'move','settle':1,'pattern':'text.txt','recursive':False}
    engine=Engine(Store(tmp_path/'state'),lambda s,r:Remote(s,r,lambda value:value))
    engine.run_job(job,config)
    assert (tmp_path/'download/text.txt').read_bytes()==b'text.txt'
    assert not (root/'B2B/text.txt').exists()
    assert (root/'B2B/other.txt').exists()
    assert (root/'B2B/Order/text.txt').exists()
    assert (root/'B2B/Order/other.txt').exists()
    assert not (tmp_path/'download/Order').exists()
