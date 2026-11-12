import os
from pathlib import Path
import threading
import pytest
from sftpsync.core import Store, Local, Engine, safe_relative, copy_verified, validate


def setup(tmp_path,mode='copy',backup=False):
    source=tmp_path/'source'; source.mkdir(); (source/'a.txt').write_bytes(b'hello')
    os.utime(source/'a.txt',(1,1))
    store=Store(tmp_path/'state')
    job={'id':'j','server':'s','local':str(source),'remote':'/remote','direction':'upload','mode':mode,'settle':1,'interval':10,'timestamp':False}
    if backup:
        job['backup']=str(tmp_path/'backup')
    remote=Local(tmp_path/'remote')
    engine=Engine(store,lambda s,r:remote)
    return source,store,job,remote,engine


def test_copy_and_idempotent(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    e.run_job(j,{})
    e.run_job(j,{})
    assert (source/'a.txt').exists()
    assert remote.path('a.txt').read_bytes()==b'hello'
    assert len([r for r in store.history() if r['event']=='transferred'])==1


def test_move_with_backup(tmp_path):
    source,store,j,remote,e=setup(tmp_path,'move',True)
    e.run_job(j,{})
    assert not (source/'a.txt').exists()
    assert next((tmp_path/'backup').rglob('a.txt')).read_bytes()==b'hello'


def test_conflict_retains_source(tmp_path):
    source,store,j,remote,e=setup(tmp_path,'move')
    remote.path('a.txt').write_bytes(b'other')
    with pytest.raises(FileExistsError): e.run_job(j,{})
    assert (source/'a.txt').exists()
    assert remote.path('a.txt').read_bytes()==b'other'


def test_failure_then_retry_uses_same_timestamp(tmp_path,monkeypatch):
    source,store,j,remote,e=setup(tmp_path,'move',True); j['timestamp']=True
    real=Local.write
    def fail(self,n):
        if self.root==tmp_path/'backup': raise PermissionError('denied')
        return real(self,n)
    with monkeypatch.context() as m:
        m.setattr(Local,'write',fail)
        with pytest.raises(PermissionError): e.run_job(j,{})
    assert (source/'a.txt').exists()
    e.run_job(j,{})
    assert len(list((tmp_path/'remote').glob('*.txt')))==1
    assert not (source/'a.txt').exists()


@pytest.mark.parametrize('path',['../x','/a','a/../../b','a\\b','C:/x','CON.txt','a:stream','NUL','a./x'])
def test_path_rejected(path):
    with pytest.raises(ValueError): safe_relative(path)


def test_symlink_escape(tmp_path):
    a=Local(tmp_path/'a'); (tmp_path/'outside').mkdir()
    try: (a.root/'link').symlink_to(tmp_path/'outside',target_is_directory=True)
    except OSError: pytest.skip('Symlink permission unavailable')
    with pytest.raises(ValueError): a.write('link/secret')


def test_changed_source_no_delete(tmp_path,monkeypatch):
    source,store,j,remote,e=setup(tmp_path,'move')
    real=remote.rename
    def rename(a,b):
        real(a,b); (source/'a.txt').write_bytes(b'changed')
    monkeypatch.setattr(remote,'rename',rename)
    with pytest.raises(IOError): e.run_job(j,{})
    assert (source/'a.txt').read_bytes()==b'changed'


def test_corrupt_transfer_not_committed(tmp_path,monkeypatch):
    src=Local(tmp_path/'src'); dst=Local(tmp_path/'dst'); src.path('a').write_bytes(b'correct')
    import sftpsync.core as core
    real=core.digest
    monkeypatch.setattr(core,'digest',lambda endpoint,n:'bad' if endpoint is dst else real(endpoint,n))
    with pytest.raises(IOError): copy_verified(src,'a',dst,'a')
    assert not dst.exists('a')
    assert not list(dst.root.iterdir())


def test_download_nested_and_prefix(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    remote.path('sub').mkdir(); remote.path('sub/a.txt').write_bytes(b'remote'); os.utime(remote.path('sub/a.txt'),(1,1))
    j.update(direction='download',prefix='new_',recursive=True)
    e.run_job(j,{})
    assert (source/'sub/new_a.txt').read_bytes()==b'remote'


def test_restart_pending_commit_recovery(tmp_path,monkeypatch):
    source,store,j,remote,e=setup(tmp_path,'move')
    real=remote.rename
    def rename(a,b):
        real(a,b); raise ConnectionError('connection lost after rename')
    monkeypatch.setattr(remote,'rename',rename)
    with pytest.raises(ConnectionError): e.run_job(j,{})
    monkeypatch.setattr(remote,'rename',real)
    Engine(Store(tmp_path/'state'),lambda s,r:remote).run_job(j,{})
    assert not (source/'a.txt').exists()
    assert remote.path('a.txt').read_bytes()==b'hello'


def test_recent_file_deferred(tmp_path):
    source,store,j,remote,e=setup(tmp_path); os.utime(source/'a.txt',None)
    e.run_job(j,{})
    assert not remote.exists('a.txt')


def test_config_validation_overlap(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    s={'id':'s','host':'example','username':'user','fingerprint':'SHA256:trusted','key_path':'key'}
    bad=dict(j,id='j2',local=str(source/'nested'))
    with pytest.raises(ValueError): validate({'servers':[s],'jobs':[j,bad]})


def test_destination_never_overwritten(tmp_path):
    a=Local(tmp_path); a.path('one').write_bytes(b'1'); a.path('two').write_bytes(b'2')
    with pytest.raises(FileExistsError): a.rename('one','two')
    assert a.path('two').read_bytes()==b'2'


def test_mirror_quarantines_and_preserves_bytes(tmp_path):
    source,store,j,remote,e=setup(tmp_path); j['mode']='mirror'
    remote.path('stale.txt').write_bytes(b'old')
    e.run_job(j,{})
    assert not remote.exists('stale.txt')
    assert next((tmp_path/'remote/.sftpsync-trash').rglob('stale.txt')).read_bytes()==b'old'
    e.run_job(j,{})
    assert len(list((tmp_path/'remote/.sftpsync-trash').rglob('stale.txt')))==1


def test_mirror_empty_source_guard(tmp_path):
    source,store,j,remote,e=setup(tmp_path); j['mode']='mirror'; (source/'a.txt').unlink()
    remote.path('stale.txt').write_bytes(b'old')
    with pytest.raises(ValueError): e.run_job(j,{})
    assert remote.exists('stale.txt')


def test_mirror_quarantine_cap(tmp_path):
    source,store,j,remote,e=setup(tmp_path); j.update(mode='mirror',max_quarantine=1)
    remote.path('b').write_bytes(b'b'); remote.path('c').write_bytes(b'c')
    with pytest.raises(ValueError): e.run_job(j,{})
    assert remote.exists('b') and remote.exists('c')


def test_credential_review_alert(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    e.run_job(j,{'review_date':'2000-01-01'})
    with store.db() as c:
        assert c.execute('SELECT ok FROM health').fetchone()[0]==0


def test_deleted_destination_is_restored(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    e.run_job(j,{})
    remote.remove('a.txt')
    e.run_job(j,{})
    assert remote.path('a.txt').read_bytes()==b'hello'


def test_cancelled_copy_keeps_source(tmp_path):
    a=Local(tmp_path/'a'); b=Local(tmp_path/'b'); a.path('x').write_bytes(b'data')
    stop=threading.Event(); stop.set()
    with pytest.raises(InterruptedError): copy_verified(a,'x',b,'x',stop)
    assert a.path('x').exists() and not b.path('x').exists()


def test_copy_changed_to_move_removes_after_verification(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    e.run_job(j,{})
    j['mode']='move'
    e.run_job(j,{})
    assert not (source/'a.txt').exists()


def test_backup_enabled_after_copy(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    e.run_job(j,{})
    j['backup']=str(tmp_path/'backup')
    e.run_job(j,{})
    assert next((tmp_path/'backup').rglob('a.txt')).read_bytes()==b'hello'


@pytest.mark.parametrize('direction',['upload','download'])
def test_txt_filter_defaults_to_root_only_and_move_retains_other_files(tmp_path,direction):
    source,store,j,remote,e=setup(tmp_path,'move')
    j.update(direction=direction,pattern='text.txt')
    src=Local(source) if direction=='upload' else remote
    dst=remote if direction=='upload' else Local(source)
    for name in ('text.txt','another.txt','image.csv','Order/text.txt','Order/child.txt'):
        with src.write(name) as f: f.write(name.encode())
        os.utime(src.path(name),(1,1))
    e.run_job(j,{})
    assert dst.path('text.txt').read_bytes()==b'text.txt'
    assert not src.exists('text.txt')
    for name in ('another.txt','image.csv','Order/text.txt','Order/child.txt'):
        assert src.exists(name)
    assert not dst.exists('Order')
    assert not dst.exists('another.txt')


def test_recursive_txt_requires_opt_in(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    (source/'nested').mkdir(); (source/'nested/child.txt').write_bytes(b'nested')
    os.utime(source/'nested/child.txt',(1,1))
    j['pattern']='*.txt'
    e.run_job(j,{})
    assert remote.exists('a.txt') and not remote.exists('nested')
    j['recursive']=True
    e.run_job(j,{})
    assert remote.path('nested/child.txt').read_bytes()==b'nested'


def test_root_only_mirror_leaves_destination_subfolders_untouched(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    j['mode']='mirror'
    with remote.write('archive/keep.txt') as f: f.write(b'keep')
    e.run_job(j,{})
    assert remote.path('archive/keep.txt').read_bytes()==b'keep'


def test_timestamp_readable_and_same_second_collision_preserves_both_versions(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    j['timestamp']=True
    # Freeze filename formatting so updated source versions collide in the same second.
    import sftpsync.core as core
    real=core.dt.datetime
    class Frozen(real):
        @classmethod
        def now(cls,tz=None): return cls(2026,10,28,19,33,50,tzinfo=dt.timezone.utc)
    import datetime as dt
    from unittest.mock import patch
    with patch.object(core.dt,'datetime',Frozen):
        e.run_job(j,{})
        (source/'a.txt').write_bytes(b'updated');os.utime(source/'a.txt',(2,2))
        e.run_job(j,{})
    assert remote.path('a_2026-10-28_19-33-50_UTC.txt').read_bytes()==b'hello'
    assert remote.path('a_2026-10-28_19-33-50_UTC_2.txt').read_bytes()==b'updated'


def test_disabled_timestamp_preserves_source_filename(tmp_path):
    source,store,j,remote,e=setup(tmp_path)
    j['timestamp']=False
    e.run_job(j,{})
    assert [name for name,info in remote.files()]==['a.txt']


def test_daily_backup_and_retry(tmp_path):
    source,store,j,remote,e=setup(tmp_path,backup=True)
    j['recursive']=True
    (source/'nested').mkdir()
    (source/'nested'/'a.txt').write_bytes(b'other')
    os.utime(source/'nested'/'a.txt',(1,1))
    e.run_job(j,{})
    import datetime
    folder=tmp_path/'backup'/datetime.datetime.now().strftime('%Y-%m-%d')
    files=list(folder.glob('*.txt'))
    assert {p.name for p in files}=={'a.txt','a_2.txt'}
    assert {p.read_bytes() for p in files}=={b'hello',b'other'}
    e.run_job(j,{})
    assert set(folder.glob('*.txt'))==set(files)


def test_daily_log_contains_job_history(tmp_path):
    source,store,j,remote,e=setup(tmp_path,'move',True)
    j['name']='B2B Download'
    # Store the operational profile as the UI/service normally do.
    with store.db() as c:
        import json
        c.execute('UPDATE settings SET body=?',(json.dumps({'servers':[],'jobs':[j]}),))
    e.run_job(j,{})
    logs=list((tmp_path/'backup').rglob('*.log'))
    assert len(logs)==1 and logs[0].name=='history.log'
    rows=[json.loads(line) for line in logs[0].read_text().splitlines()]
    assert [r['event'] for r in rows]==['backup_verified','transferred']
    assert all(r['job']=='B2B Download' and r['action']=='move' for r in rows)
    assert 'a.txt' in rows[-1]['detail']


def test_local_to_local_copy_without_sftp_connection(tmp_path):
    source=tmp_path/'Order_Temp'; source.mkdir()
    (source/'order.txt').write_bytes(b'order contents')
    os.utime(source/'order.txt',(1,1))
    target=tmp_path/'Order'
    store=Store(tmp_path/'state')
    job={'id':'local1','server':'','local':str(source),'remote':str(target),
         'direction':'local','mode':'copy','settle':1,'interval':300,'pattern':'*'}
    validate({'servers':[],'jobs':[job]})
    def no_network(*args):
        raise AssertionError('Local transfer must not connect to SFTP')
    engine=Engine(store,no_network)
    engine.run_job(job,None)
    engine.run_job(job,None)
    assert (source/'order.txt').read_bytes()==b'order contents'
    assert (target/'order.txt').read_bytes()==b'order contents'
    assert len([e for e in store.history() if e['event']=='transferred'])==1


def test_local_to_local_move_removes_source_after_verification(tmp_path):
    source=tmp_path/'source'; source.mkdir()
    (source/'order.txt').write_bytes(b'backup')
    os.utime(source/'order.txt',(1,1))
    store=Store(tmp_path/'state')
    job={'id':'localmove','server':'','local':str(source),'remote':str(tmp_path/'target'),
         'direction':'local','mode':'move','settle':1,'interval':60}
    Engine(store,lambda *args: (_ for _ in ()).throw(AssertionError('network call'))).run_job(job,None)
    assert not (source/'order.txt').exists()
    assert (tmp_path/'target/order.txt').read_bytes()==b'backup'


def test_local_to_local_rejects_self_overlap_and_preserves_conflict(tmp_path):
    src=tmp_path/'src'; src.mkdir()
    (src/'order.txt').write_bytes(b'original');os.utime(src/'order.txt',(1,1))
    job={'id':'local','server':'','local':str(src),'remote':str(src/'child'),
         'direction':'local','mode':'copy','interval':60,'settle':1}
    with pytest.raises(ValueError,match='must not overlap'):
        validate({'servers':[],'jobs':[job]})
    target=tmp_path/'target';target.mkdir()
    (target/'order.txt').write_bytes(b'old')
    job.update(remote=str(target))
    with pytest.raises(FileExistsError):
        Engine(Store(tmp_path/'state'),lambda *args: None).run_job(job,None)
    assert (src/'order.txt').read_bytes()==b'original'
    assert (target/'order.txt').read_bytes()==b'old'


def test_local_destination_can_feed_separate_sftp_upload_job(tmp_path):
    src=tmp_path/'Order_Temp'; intermediate=tmp_path/'Order'
    j1={'id':'stage','server':'','local':str(src),'remote':str(intermediate),
        'direction':'local','mode':'copy','interval':300,'settle':30}
    j2={'id':'backup','server':'s','local':str(intermediate),'remote':'/Backup/Order',
        'direction':'upload','mode':'copy','interval':300,'settle':30}
    server={'id':'s','host':'example.invalid','username':'user','key_path':'key','fingerprint':'SHA256:trusted'}
    validate({'servers':[server],'jobs':[j1,j2]})


def test_download_staging_shared_with_local_copy_or_move(tmp_path):
    staging=tmp_path/'Order_Temp'
    order=tmp_path/'Order'
    download={'id':'download','server':'s','direction':'download','local':str(staging),
              'remote':'/Order','mode':'copy','interval':300,'settle':30}
    local={'id':'stage','server':'','direction':'local','local':str(staging),
           'remote':str(order),'mode':'copy','interval':300,'settle':30}
    server={'id':'s','host':'example.invalid','username':'user',
            'key_path':'key','fingerprint':'SHA256:trusted'}
    for mode in ('copy','move'):
        consumer={**local,'mode':mode}
        validate({'servers':[server],'jobs':[download,consumer]})
        validate({'servers':[server],'jobs':[consumer,download]})
    # The handoff is exact-root only; no nesting or two local consumers.
    with pytest.raises(ValueError,match='non-overlapping'):
        validate({'servers':[server],'jobs':[download,{**local,'mode':'move','local':str(staging/'nested')}]})
    with pytest.raises(ValueError,match='non-overlapping'):
        validate({'servers':[server],'jobs':[download,local,{**local,'id':'other','mode':'move'}]})


def test_download_move_then_local_move_then_backup_upload(tmp_path):
    source=Local(tmp_path/'oracle_order')
    source.path('order.txt').write_bytes(b'order')
    os.utime(source.path('order.txt'),(1,1))
    stage=tmp_path/'Order_Temp'
    order=tmp_path/'Order'
    archive=Local(tmp_path/'oracle_backup')
    store=Store(tmp_path/'state')
    download={'id':'download','server':'s','direction':'download','local':str(stage),
              'remote':'/Order','mode':'move','interval':300,'settle':1}
    move={'id':'move','server':'','direction':'local','local':str(stage),
          'remote':str(order),'mode':'move','interval':300,'settle':1}
    backup={'id':'backup','server':'s','direction':'upload','local':str(order),
            'remote':'/Backup/Order','mode':'move','interval':300,'settle':1}
    server={'id':'s','host':'example.invalid','username':'u',
            'fingerprint':'SHA256:trusted','key_path':'key'}
    validate({'servers':[server],'jobs':[download,move,backup]})
    def connect(server,path):
        return source if path=='/Order' else archive
    engine=Engine(store,connect)
    engine.run_job(download,server)
    assert (stage/'order.txt').read_bytes()==b'order'
    assert not source.exists('order.txt')
    # Download produced a new local file. Simulate its settling before the
    # next scheduled local job scan rather than processing it immediately.
    os.utime(stage/'order.txt',(1,1))
    engine.run_job(move,None)
    assert not (stage/'order.txt').exists()
    assert (order/'order.txt').read_bytes()==b'order'
    # The staging move creates a new destination file subject to source-age
    # protection in the next upload job.
    os.utime(order/'order.txt',(1,1))
    engine.run_job(backup,server)
    assert not (order/'order.txt').exists()
    assert archive.path('order.txt').read_bytes()==b'order'


def test_clear_history_preserves_transfer_tracking_and_backups(tmp_path):
    source,store,job,remote,engine=setup(tmp_path,'copy',True)
    # Daily audit files are written only for a job registered in settings.
    # setup() creates the job object but does not persist its configuration.
    server={'id':'s','host':'example.invalid','username':'user',
            'fingerprint':'SHA256:trusted','key_path':'key'}
    store.save({'servers':[server],'jobs':[job]})
    engine.run_job(job,{})
    assert store.history()
    with store.db() as c:
        transfers_before=c.execute('SELECT COUNT(*) FROM transfers').fetchone()[0]
        backups_before=c.execute('SELECT COUNT(*) FROM backups').fetchone()[0]
        health_before=c.execute('SELECT COUNT(*) FROM health').fetchone()[0]
    assert transfers_before > 0 and backups_before > 0
    archive_logs=list((tmp_path/'backup').rglob('history.log'))
    assert archive_logs
    log_contents=[p.read_bytes() for p in archive_logs]
    count=store.clear_history()
    assert count > 0
    assert store.history()==[]
    assert store.clear_history()==0
    with store.db() as c:
        assert c.execute('SELECT COUNT(*) FROM transfers').fetchone()[0]==transfers_before
        assert c.execute('SELECT COUNT(*) FROM backups').fetchone()[0]==backups_before
        assert c.execute('SELECT COUNT(*) FROM health').fetchone()[0]==health_before
    assert [p.read_bytes() for p in archive_logs]==log_contents
    engine.run_job(job,{})
    assert not [e for e in store.history() if e['event']=='transferred']


def test_copy_with_backup_does_not_repeat_events_on_rescan(tmp_path):
    source,store,job,remote,engine=setup(tmp_path,'copy',True)
    engine.run_job(job,{})
    events_before=[e for e in store.history() if e['event'] in ('transferred','backup_verified')]
    assert len(events_before)==2
    engine.run_job(job,{})
    events_after=[e for e in store.history() if e['event'] in ('transferred','backup_verified')]
    assert len(events_after)==2


def test_missing_backup_is_restored_without_overwriting_destination(tmp_path):
    source,store,job,remote,engine=setup(tmp_path,'copy',True)
    engine.run_job(job,{})
    archive=next((tmp_path/'backup').rglob('a.txt'))
    archive.unlink()
    engine.run_job(job,{})
    assert archive.read_bytes()==b'hello'
    assert remote.path('a.txt').read_bytes()==b'hello'


def test_modified_backup_conflict_does_not_silently_skip(tmp_path):
    source,store,job,remote,engine=setup(tmp_path,'copy',True)
    engine.run_job(job,{})
    archive=next((tmp_path/'backup').rglob('a.txt'))
    archive.write_bytes(b'tampered')
    with pytest.raises(IOError,match='Backup conflict'):
        engine.run_job(job,{})
    assert archive.read_bytes()==b'tampered'
    assert source.joinpath('a.txt').read_bytes()==b'hello'
