"""Offline, credential-free packaged application smoke test. Never touches configured roots."""
import json
import os
from pathlib import Path
import platform
import tempfile


def run(verbose=True):
    from .core import Store, Engine, Local
    import paramiko
    results = {'platform':platform.platform(),'python':platform.python_version(),'checks':[]}
    # Imports deliberately exercised inside the frozen EXE to catch missing DLLs/modules.
    import tkinter
    tkinter.Tcl().eval('expr 1 + 1')
    results['checks'].append('Tcl/Tk runtime import')
    if os.name == 'nt':
        import servicemanager, win32service, win32serviceutil, win32timezone
        from .security import protect, unprotect
        assert unprotect(protect('offline-self-test'))=='offline-self-test'
        results['checks'] += ['Windows service DLL imports','Machine DPAPI encrypt/decrypt']
    with tempfile.TemporaryDirectory(prefix='SftpSync-selftest-') as directory:
        root=Path(directory)
        local=Local(root/'local'); remote=Local(root/'remote')
        local.path('sample.txt').write_bytes(b'SFTP Sync offline self-test\x00\xff')
        os.utime(local.path('sample.txt'),(1,1))
        store=Store(root/'state')
        job={'id':'selftest','local':str(local.root),'remote':'/test','direction':'upload','mode':'move',
             'backup':str(root/'backup'),'settle':1}
        Engine(store,lambda s,r:remote).run_job(job,{})
        assert not local.exists('sample.txt')
        assert remote.path('sample.txt').read_bytes()==b'SFTP Sync offline self-test\x00\xff'
        assert next((root/'backup').glob('sample_*.txt')).read_bytes()==remote.path('sample.txt').read_bytes()
        assert any(e['event']=='transferred' for e in store.history())
        results['checks'] += ['SQLite journal','Verified move','Verified backup','Audit history']
    key=paramiko.RSAKey.generate(2048)
    from .remote import fingerprint
    assert fingerprint(key).startswith('SHA256:')
    results['checks'].append('SSH crypto/key generation')
    results['status']='PASS'
    if verbose:
        print(json.dumps(results,indent=2))
    return results
