import json
from pathlib import Path
import shutil
import zipfile

import pytest
from tools.runtime_manifest import verify_manifest, verify_dependencies
from tools.package_release import package
from sftpsync.selftest import run

ROOT=Path(__file__).resolve().parents[1]


def test_committed_offline_assets_are_complete_and_hashed():
    assert verify_manifest(ROOT)==22
    packages=verify_dependencies(sorted((ROOT/'runtime/wheels').glob('*.whl')))
    assert {'pywin32','pywin32-ctypes','pefile','colorama','paramiko','pyinstaller'}<=packages.keys()


def test_missing_windows_dependency_detected():
    wheels=[w for w in (ROOT/'runtime/wheels').glob('*.whl') if not w.name.startswith('pefile-')]
    with pytest.raises(ValueError,match='Unsatisfied Windows dependency'):
        verify_dependencies(wheels)


def test_corrupt_offline_asset_rejected(tmp_path):
    (tmp_path/'runtime').mkdir()
    content={'files':[{'path':'runtime/fake.whl','bytes':4,'sha256':'not-the-correct-hash'}]}
    (tmp_path/'runtime/manifest.json').write_text(json.dumps(content))
    (tmp_path/'runtime/fake.whl').write_bytes(b'bad!')
    with pytest.raises(ValueError,match='Missing or damaged'):
        verify_manifest(tmp_path)


def test_packager_requires_both_compiled_executables(tmp_path):
    with pytest.raises(ValueError,match='Compile both'):
        package(tmp_path)


def test_package_preserves_runtime_and_root_layout(tmp_path):
    # Synthetic fixture validates ZIP structure; these bytes are NOT a real compiled release.
    (tmp_path/'dist/SftpSync/runtime').mkdir(parents=True)
    (tmp_path/'dist/SftpSync/SftpSync.exe').write_bytes(b'fixture')
    (tmp_path/'dist/SftpSync/runtime/python313.dll').write_bytes(b'fixture')
    (tmp_path/'dist/SftpSync-Portable.exe').write_bytes(b'fixture')
    for directory in ('scripts','docs'):
        (tmp_path/directory).mkdir(); (tmp_path/directory/'example.txt').write_text('fixture')
    for name in ('setup.bat','manage.bat','test.bat','diagnose.bat','README.md','START-HERE.txt'):
        (tmp_path/name).write_text('fixture')
    archive=package(tmp_path)
    with zipfile.ZipFile(archive) as z:
        base='SftpSync-Offline-Deploy/'
        assert base+'setup.bat' in z.namelist()
        assert base+'dist/SftpSync/runtime/python313.dll' in z.namelist()
        assert base+'SftpSync-Portable.exe' in z.namelist()
        doc=json.loads(z.read(base+'deploy-manifest.json'))
        assert any(e['path']=='dist/SftpSync/runtime/python313.dll' for e in doc['files'])


def test_selftest_does_not_use_live_configuration(monkeypatch,tmp_path):
    monkeypatch.setenv('PROGRAMDATA',str(tmp_path))
    result=run()
    assert result['status']=='PASS'
    assert not (tmp_path/'SftpSync').exists()


def test_installer_reassembles_offline_from_verified_parts(tmp_path):
    import hashlib
    from tools.runtime_manifest import ensure_installer
    directory=tmp_path/'runtime/installers'; directory.mkdir(parents=True)
    payload=b'MZ'+bytes(range(256))*30
    entries=[]
    for i,block in enumerate((payload[:1000],payload[1000:3000],payload[3000:]),1):
        path=directory/f'python-3.13.12-amd64.exe.part{i:02d}';path.write_bytes(block)
        entries.append({'path':path.relative_to(tmp_path).as_posix(),'bytes':len(block),'sha256':hashlib.sha256(block).hexdigest()})
    entries.append({'path':'runtime/installers/python-3.13.12-amd64.exe','bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()})
    ensure_installer(tmp_path,{'files':entries})
    assert (directory/'python-3.13.12-amd64.exe').read_bytes()==payload


def test_hashed_runtime_files_survive_windows_git_checkout(tmp_path):
    import subprocess
    from tools.runtime_manifest import sha256
    subprocess.run(['git','init',str(tmp_path)],check=True,capture_output=True)
    shutil.copy2(ROOT/'.gitattributes',tmp_path/'.gitattributes')
    (tmp_path/'runtime').mkdir()
    for name in ('requirements-offline.lock','requirements-seed.txt'):
        shutil.copy2(ROOT/'runtime'/name,tmp_path/'runtime'/name)
    subprocess.run(['git','-C',str(tmp_path),'add','.'],check=True,capture_output=True)
    subprocess.run(['git','-C',str(tmp_path),'-c','core.autocrlf=true','checkout-index','--all','--force'],check=True,capture_output=True)
    for name in ('requirements-offline.lock','requirements-seed.txt'):
        assert sha256(tmp_path/'runtime'/name)==sha256(ROOT/'runtime'/name)
