# Shared runtime, separate service and desktop entry points.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all
root = Path(SPECPATH).parent
paramiko_data, paramiko_binaries, paramiko_imports = collect_all('paramiko')
a = Analysis([str(root/'main.py')], pathex=[str(root)],
    binaries=paramiko_binaries, datas=paramiko_data,
    hiddenimports=paramiko_imports+['win32timezone','servicemanager','win32serviceutil','win32crypt','sftpsync.service'],
    hookspath=[], runtime_hooks=[], excludes=[])
pyz = PYZ(a.pure)
service = EXE(pyz,a.scripts,[],exclude_binaries=True,name='SftpSync.Service',
    debug=False,strip=False,upx=False,console=True,contents_directory='runtime')
app = EXE(pyz,a.scripts,[],exclude_binaries=True,name='SftpSync',
    debug=False,strip=False,upx=False,console=False,uac_admin=True,contents_directory='runtime')
coll = COLLECT(service,app,a.binaries,a.datas,strip=False,upx=False,name='SftpSync')
