"""Transfer engine. No UI or Windows dependencies; all timestamps UTC."""
import contextlib
import datetime as dt
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sqlite3
import stat
import threading
import time
import uuid


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def safe_relative(value):
    p = PurePosixPath(value)
    if p.is_absolute() or not p.parts or any(x in ('..', '.') for x in p.parts) or '\\' in value or ':' in value:
        raise ValueError('Unsafe relative path')
    for part in p.parts:
        if part.endswith((' ', '.')) or any(c in part for c in '<>"|?*') or part.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}:
            raise ValueError('Unsafe Windows filename')
    return p.as_posix()


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with self.db() as c:
            c.executescript('''PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, at TEXT, job TEXT, event TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS transfers(job TEXT, path TEXT, signature TEXT, target TEXT, state TEXT, PRIMARY KEY(job,path,signature));
CREATE TABLE IF NOT EXISTS backups(job TEXT, path TEXT, signature TEXT, root TEXT, target TEXT, PRIMARY KEY(job,path,signature,root));
CREATE TABLE IF NOT EXISTS health(job TEXT PRIMARY KEY, at TEXT, ok INTEGER, detail TEXT);
''')
            c.execute("INSERT OR IGNORE INTO settings VALUES(1, ?)", (json.dumps({'servers': [], 'jobs': []}),))
    @contextlib.contextmanager
    def db(self):
        with self.lock:
            c = sqlite3.connect(self.root/'state.db', timeout=30)
            c.row_factory = sqlite3.Row
            try:
                with c:
                    yield c
            finally:
                c.close()
    def config(self):
        with self.db() as c:
            return json.loads(c.execute('SELECT body FROM settings').fetchone()[0])
    def save(self, config):
        validate(config)
        with self.db() as c:
            c.execute('UPDATE settings SET body=?', (json.dumps(config),))
            c.execute('INSERT INTO history(at,job,event,detail) VALUES(?,?,?,?)', (utc(),'system','config_saved','Configuration changed'))
    def event(self, job, event, detail):
        with self.db() as c:
            c.execute('INSERT INTO history(at,job,event,detail) VALUES(?,?,?,?)', (utc(),job,event,str(detail)))
        # Mirror job audit events into one readable daily file beside backups.
        cfg=self.config()
        profile=next((j for j in cfg['jobs'] if j['id']==job),None)
        if profile and profile.get('backup'):
            folder=Path(profile['backup'])/dt.datetime.now().strftime('%Y-%m-%d')
            folder.mkdir(parents=True,exist_ok=True)
            entry={'time':dt.datetime.now().astimezone().isoformat(timespec='seconds'),
                   'job':profile.get('name') or profile.get('remote','Transfer'),
                   'direction':profile.get('direction'),'action':profile.get('mode'),
                   'local':profile.get('local'),'remote':profile.get('remote'),
                   'event':event,'detail':str(detail)}
            with self.lock, (folder/'history.log').open('a',encoding='utf-8') as log:
                log.write(json.dumps(entry,ensure_ascii=False)+'\n')
                log.flush()
                os.fsync(log.fileno())
    def health(self, job, ok, detail):
        with self.db() as c:
            c.execute('INSERT OR REPLACE INTO health VALUES(?,?,?,?)', (job,utc(),int(ok),detail))
    def history(self):
        with self.db() as c:
            return [dict(r) for r in c.execute('SELECT * FROM history ORDER BY id DESC LIMIT 1000')]
    def clear_history(self):
        """Delete displayed database events only, never transfer journals or backup audit files."""
        with self.db() as c:
            count=c.execute('SELECT COUNT(*) FROM history').fetchone()[0]
            c.execute('DELETE FROM history')
            return count


def validate(cfg):
    servers = cfg['servers']; jobs = cfg['jobs']
    ids = [s['id'] for s in servers]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate server ID')
    for s in servers:
        if not s['host'] or not s['username']:
            raise ValueError('Host and username are required')
        mode=s.get('host_key_mode','pinned')
        if mode not in ('automatic','pinned'):
            raise ValueError('Invalid server verification mode')
        if mode=='pinned' and not s.get('fingerprint','').startswith('SHA256:'):
            raise ValueError('Pinned mode requires a trusted SHA256 fingerprint')
        if not 1 <= int(s.get('port',22)) <= 65535:
            raise ValueError('Invalid port')
        if not s.get('password') and not s.get('key_path'):
            raise ValueError('Password or private key required')
    jobids = [j['id'] for j in jobs]
    if len(set(jobids)) != len(jobids):
        raise ValueError('Duplicate job ID')
    paths = []
    for j in jobs:
        if j['direction'] not in ('upload','download','local') or j['mode'] not in ('copy','move','mirror') or (j['direction'] != 'local' and j.get('server') not in ids):
            raise ValueError('Invalid server, direction or mode')
        if not os.path.isabs(j['local']) or (j['direction']=='local' and not os.path.isabs(j['remote'])) or (j['direction']!='local' and (not j['remote'].startswith('/') or '..' in PurePosixPath(j['remote']).parts)):
            raise ValueError('Absolute local and remote roots required')
        if not 10 <= int(j.get('interval',60)) <= 86400 or int(j.get('settle',30)) < 1:
            raise ValueError('Interval must be 10–86400 seconds; settle must be positive')
        if 'recursive' in j and not isinstance(j['recursive'],bool):
            raise ValueError('Include subfolders must be True or False')
        if j['mode']=='mirror' and (j.get('timestamp') or j.get('prefix') or j.get('pattern','*')!='*'):
            raise ValueError('Mirror requires unchanged names and pattern *')
        if j.get('backup') and not os.path.isabs(j['backup']):
            raise ValueError('Backup must be an absolute local path')
        if j.get('prefix'):
            safe_relative(j['prefix']+'file')
            if '/' in j['prefix']:
                raise ValueError('Prefix cannot contain directory separators')
        local = os.path.normcase(os.path.abspath(j['local']))
        if j.get('backup'):
            backup = os.path.normcase(os.path.abspath(j['backup']))
            try:
                overlap = os.path.commonpath([local,backup]) in (local,backup)
            except ValueError:
                overlap = False
            if overlap:
                raise ValueError('Backup and local root must not overlap')
        if j['direction']=='local':
            destination=os.path.normcase(os.path.abspath(j['remote']))
            try:
                overlap=os.path.commonpath([local,destination]) in (local,destination)
            except ValueError:  # Different Windows drive letters cannot overlap.
                overlap=False
            if overlap:
                raise ValueError('Local source and destination must not overlap')
            if j.get('backup'):
                try:
                    overlap=os.path.commonpath([backup,destination]) in (backup,destination)
                except ValueError:
                    overlap=False
                if overlap:
                    raise ValueError('Backup and local destination must not overlap')
        # Permit a single handoff between an SFTP download destination and
        # a local copy/move source. The engine scans jobs sequentially and
        # copy_verified commits only complete files, so the local move will
        # not consume a partial download. All other shared roots and nested
        # overlaps remain forbidden.
        for prior_root,prior in paths:
            try:
                overlap = os.path.commonpath([prior_root,local]) in (prior_root,local)
            except ValueError:
                overlap = False
            handoff = (
                prior_root == local
                and (
                    (prior['direction']=='download' and j['direction']=='local' and j['mode'] in ('copy','move'))
                    or (j['direction']=='download' and prior['direction']=='local' and prior['mode'] in ('copy','move'))
                )
            )
            if overlap and not handoff:
                raise ValueError('Jobs must use non-overlapping local roots')
        paths.append((local,j))


class Local:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.is_symlink():
            raise ValueError('Symlink root forbidden')
        self.root = self.root.resolve()
    def path(self, name):
        p = self.root / safe_relative(name)
        current = p
        while current != self.root:
            if current.is_symlink() or (hasattr(current, 'is_junction') and current.is_junction()):
                raise ValueError('Links/junctions forbidden')
            current = current.parent
        if not p.resolve().is_relative_to(self.root):
            raise ValueError('Path escapes root')
        return p
    def files(self, recursive=True):
        for base, dirs, names in os.walk(self.root, followlinks=False):
            dirs[:] = [d for d in dirs if '.sftpsync-' not in d and not (Path(base)/d).is_symlink() and not (hasattr(Path(base)/d,'is_junction') and (Path(base)/d).is_junction())]
            if not recursive:
                dirs[:]=[]
            for n in sorted(names):
                p = Path(base)/n
                if p.is_symlink() or '.sftpsync-' in n:
                    continue
                rel = p.relative_to(self.root).as_posix()
                yield rel, self.info(rel)
    def info(self, n):
        s = self.path(n).stat()
        return (s.st_size,s.st_mtime_ns)
    def exists(self,n):
        return self.path(n).exists()
    def read(self,n):
        return self.path(n).open('rb')
    def write(self,n):
        p = self.path(n); p.parent.mkdir(parents=True,exist_ok=True)
        return p.open('wb')
    def rename(self,a,b):
        # Exclusive commit: never overwrite an existing destination.
        # Windows rename is exclusive; POSIX hardlink+unlink provides equivalent behavior.
        a,b = self.path(a),self.path(b)
        b.parent.mkdir(parents=True,exist_ok=True)
        if os.name == 'nt':
            os.rename(a,b)
        else:
            os.link(a,b); a.unlink()
    def remove(self,n):
        self.path(n).unlink()
    def close(self):
        pass


def digest(endpoint, name):
    h = hashlib.sha256()
    with endpoint.read(name) as f:
        for block in iter(lambda:f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def copy_verified(src, name, dst, target, stop=None):
    temp = target+'.sftpsync-'+uuid.uuid4().hex
    try:
        with src.read(name) as a, dst.write(temp) as b:
            while True:
                if stop is not None and stop.is_set():
                    raise InterruptedError('Service stopping')
                block = a.read(1024*1024)
                if not block:
                    break
                b.write(block)
            b.flush()
            if isinstance(dst, Local):
                os.fsync(b.fileno())
        checksum = digest(src,name)
        if digest(dst,temp) != checksum:
            raise IOError('SHA256 mismatch; source retained')
        dst.rename(temp,target)
        return checksum
    finally:
        if dst.exists(temp):
            dst.remove(temp)


class Engine:
    def __init__(self, store, connect, stop=None):
        self.store,self.connect = store,connect
        self.stop = stop or threading.Event()
        self.last = {}
    def run_job(self,j,s):
        remote = None
        try:
            local = Local(j['local'])
            if j['direction']=='local':
                src,dst = local,Local(j['remote'])
            else:
                remote = self.connect(s,j['remote'])
                src,dst = (local,remote) if j['direction']=='upload' else (remote,local)
            backup = Local(j['backup']) if j.get('backup') else None
            # Reconcile crash after source deletion but before final journal update.
            with self.store.db() as c:
                interrupted = c.execute("SELECT * FROM transfers WHERE job=? AND state='committed'",(j['id'],)).fetchall()
            recursive=j.get('recursive',False)
            for row in interrupted:
                if not recursive and '/' in row['path']:
                    continue
                if not src.exists(row['path']) and dst.exists(row['target']) and digest(dst,row['target'])==row['signature'].split(':')[-1]:
                    with self.store.db() as c:
                        c.execute("UPDATE transfers SET state='done' WHERE job=? AND path=? AND signature=?",(j['id'],row['path'],row['signature']))
                    self.store.event(j['id'],'recovered',row['path'])
            snapshot = list(src.files(recursive=recursive))
            for name, info in snapshot:
                if self.stop.is_set():
                    break
                safe_relative(name)
                if not fnmatch.fnmatch(name,j.get('pattern','*')):
                    continue
                # Local nanoseconds / SFTP integer seconds normalized by adapters.
                mtime = info[1]/1e9
                if time.time()-mtime < j.get('settle',30):
                    continue
                checksum = digest(src,name)
                if src.info(name) != info:
                    raise IOError('Source changed during hashing')
                sig = f'{info[0]}:{info[1]}:{checksum}'
                with self.store.db() as c:
                    row = c.execute('SELECT * FROM transfers WHERE job=? AND path=? AND signature=?',(j['id'],name,sig)).fetchone()
                    if row and row['state']=='done' and j['mode']!='move' and dst.exists(row['target']):
                        if digest(dst,row['target']) != checksum:
                            raise FileExistsError('Destination changed after previous transfer')
                        if backup:
                            # The completed transfer can be skipped only when
                            # its original archive still exists with matching
                            # content. An archive added later or removed since
                            # the last run must be created again.
                            backup_root=os.path.normcase(os.path.abspath(j['backup']))
                            saved=c.execute(
                                'SELECT target FROM backups WHERE job=? AND path=? AND signature=? AND root=?',
                                (j['id'],name,sig,backup_root)).fetchone()
                            if saved:
                                if backup.exists(saved['target']):
                                    if digest(backup,saved['target']) != checksum:
                                        raise IOError('Backup conflict')
                                    continue
                        else:
                            continue
                    if row:
                        target = row['target']
                    else:
                        p = PurePosixPath(name)
                        suffix = dt.datetime.now(dt.timezone.utc).strftime('_%Y-%m-%d_%H-%M-%S_UTC') if j.get('timestamp') else ''
                        target = str(p.parent / (j.get('prefix','')+p.stem+suffix+p.suffix))
                        if j.get('timestamp'):
                            base=PurePosixPath(target); number=2
                            while dst.exists(target) and digest(dst,target)!=checksum:
                                if number>10000:
                                    raise FileExistsError('Too many same-second filename conflicts')
                                target=str(base.parent/(base.stem+f'_{number}'+base.suffix)); number+=1
                        c.execute('INSERT INTO transfers VALUES(?,?,?,?,?)',(j['id'],name,sig,target,'pending'))
                if dst.exists(target):
                    # Only recover a previously committed transfer when its exact bytes match.
                    if digest(dst,target) != checksum:
                        raise FileExistsError('Destination conflict: '+target)
                else:
                    copy_verified(src,name,dst,target,self.stop)
                if src.info(name) != info or digest(src,name) != checksum:
                    raise IOError('Source changed; not deleting')
                if backup:
                    # Persist the readable name so retries reuse the verified archive.
                    backup_root=os.path.normcase(os.path.abspath(j['backup']))
                    with self.store.db() as c:
                        saved=c.execute('SELECT target FROM backups WHERE job=? AND path=? AND signature=? AND root=?',
                                        (j['id'],name,sig,backup_root)).fetchone()
                        if saved:
                            archive=saved['target']
                        else:
                            p=PurePosixPath(name)
                            day=dt.datetime.now().strftime('%Y-%m-%d')
                            base=day+'/'+p.stem
                            archive=base+p.suffix
                            if archive.lower()==day+'/history.log':
                                archive=base+'_2'+p.suffix
                            number=2
                            while backup.exists(archive) or c.execute('SELECT 1 FROM backups WHERE root=? AND target=?',(backup_root,archive)).fetchone():
                                archive=base+f'_{number}'+p.suffix
                                number+=1
                            c.execute('INSERT INTO backups VALUES(?,?,?,?,?)',(j['id'],name,sig,backup_root,archive))
                    if backup.exists(archive):
                        if digest(backup,archive) != checksum:
                            raise IOError('Backup conflict')
                    else:
                        copy_verified(src,name,backup,archive,self.stop)
                    self.store.event(j['id'],'backup_verified',json.dumps({'source':name,'backup':archive,'sha256':checksum}))
                with self.store.db() as c:
                    c.execute("UPDATE transfers SET state='committed' WHERE job=? AND path=? AND signature=?",(j['id'],name,sig))
                if j['mode']=='move':
                    if src.info(name) != info or digest(src,name) != checksum:
                        raise IOError('Source changed before deletion')
                    src.remove(name)
                with self.store.db() as c:
                    c.execute("UPDATE transfers SET state='done' WHERE job=? AND path=? AND signature=?",(j['id'],name,sig))
                self.store.event(j['id'],'transferred',json.dumps({'source':name,'target':target,'sha256':checksum,'mode':j['mode']}))
            if j['mode']=='mirror' and not self.stop.is_set():
                source_names = {name for name,info in snapshot}
                extras = [(name,info) for name,info in dst.files(recursive=recursive) if name not in source_names]
                # Refuse an unexpectedly empty source and bound destructive changes.
                if extras and (not source_names or len(extras)>int(j.get('max_quarantine',10))):
                    raise ValueError('Mirror deletion guard: empty source or quarantine limit exceeded')
                batch = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S')+'_'+uuid.uuid4().hex[:8]
                for name,info in extras:
                    if self.stop.is_set():
                        break
                    if dst.info(name)!=info or src.exists(name):
                        raise IOError('Mirror inventory changed; retry required')
                    trash = '.sftpsync-trash/'+batch+'/'+name
                    checksum = digest(dst,name)
                    self.store.event(j['id'],'quarantine_planned',json.dumps({'path':name,'trash':trash,'sha256':checksum}))
                    dst.rename(name,trash)
                    self.store.event(j['id'],'quarantined',json.dumps({'path':name,'trash':trash}))
            review = (s or {}).get('review_date','')
            due = bool(review and review <= dt.datetime.now(dt.timezone.utc).date().isoformat())
            self.store.health(j['id'],not due,'Credential review overdue' if due else 'Connection and job scan completed')
        except Exception as e:
            # No exception text from SSH libraries: it can contain authentication details.
            self.store.event(j['id'],'failed',type(e).__name__)
            self.store.health(j['id'],False,type(e).__name__)
            raise
        finally:
            if remote:
                remote.close()
    def serve(self):
        # An OS file lock is released automatically on process death.
        self.instance_lock = (self.store.root/'worker.lock').open('a+b')
        self.instance_lock.write(b'0'); self.instance_lock.flush(); self.instance_lock.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(self.instance_lock.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(self.instance_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.store.event('system','started','Scheduler started')
        while not self.stop.is_set():
            try:
                cfg = self.store.config(); servers = {s['id']:s for s in cfg['servers']}
                for j in cfg['jobs']:
                    if self.stop.is_set():
                        break
                    now = time.monotonic()
                    if not j.get('enabled',False) or now-self.last.get(j['id'],-1e20) < j.get('interval',60):
                        continue
                    try:
                        self.run_job(j,servers.get(j.get('server')) if j['direction']=='local' else servers[j['server']])
                    except Exception:
                        pass
                    self.last[j['id']] = time.monotonic()
            except Exception as e:
                self.store.event('system','scheduler_error',type(e).__name__)
            self.stop.wait(2)
        self.store.event('system','stopped','Scheduler stopped')
        self.instance_lock.close()
