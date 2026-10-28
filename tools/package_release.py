"""Package both frozen EXEs, their runtime and offline installer/support scripts."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def package(root=ROOT):
    source=root/'dist/SftpSync'
    portable=root/'dist/SftpSync-Portable.exe'
    if not (source/'SftpSync.exe').is_file() or not (source/'runtime/python313.dll').is_file() or not portable.is_file():
        raise ValueError('Compile both Windows applications with build.bat first; bundled Python DLL is required.')
    target=root/'release/SftpSync-Offline-Deploy'
    if target.exists(): shutil.rmtree(target)
    (target/'dist').mkdir(parents=True)
    shutil.copytree(source,target/'dist/SftpSync')
    shutil.copy2(portable,target/portable.name)
    shutil.copytree(root/'scripts',target/'scripts')
    shutil.copytree(root/'docs',target/'docs')
    for name in ('setup.bat','manage.bat','test.bat','diagnose.bat','README.md','START-HERE.txt'):
        shutil.copy2(root/name,target/name)
    # Preserve redistributable upstream license/notice texts alongside the binaries.
    licenses=target/'third-party-licenses'
    licenses.mkdir()
    for wheel in (root/'runtime/wheels').glob('*.whl'):
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                base=Path(name).name.lower()
                if not name.endswith('/') and any(token in base for token in ('license','copying','notice')):
                    destination=licenses/wheel.stem/name
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    destination.write_bytes(z.read(name))
    python_license=root/'runtime/python/LICENSE.txt'
    if python_license.exists(): shutil.copy2(python_license,licenses/'Python-LICENSE.txt')
    for terms in (root/'runtime/python/tcl').glob('*/license.terms'):
        shutil.copy2(terms,licenses/(terms.parent.name+'-license.terms'))
    entries=[]
    for p in sorted(target.rglob('*')):
        if p.is_file():
            h=hashlib.sha256()
            with p.open('rb') as f:
                for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
            entries.append({'path':p.relative_to(target).as_posix(),'bytes':p.stat().st_size,'sha256':h.hexdigest()})
    (target/'deploy-manifest.json').write_text(json.dumps({'schema':1,'files':entries},indent=2)+'\n',encoding='utf-8')
    archive=target.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(target.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(target.parent))
    print(f'Offline deployment release: {archive}')
    return archive


if __name__=='__main__': package()
