"""Stage the compiled application for a single Inno Setup installer."""
from pathlib import Path
import shutil
import zipfile
ROOT=Path(__file__).resolve().parents[1]


def package(root=ROOT):
    source=root/'dist/SftpSync'
    if not (source/'SftpSync.exe').is_file() or not (source/'SftpSync.Service.exe').is_file() or not (source/'runtime/python313.dll').is_file():
        raise ValueError('Compile the desktop app and service with build.bat first; the shared Python runtime is required.')
    target=root/'build/installer-payload'
    if target.exists(): shutil.rmtree(target)
    shutil.copytree(source,target)
    (target/'support').mkdir()
    shutil.copy2(root/'installer/Service.ps1',target/'support/Service.ps1')
    shutil.copy2(root/'installer/Service.cmd',target/'support/Service.cmd')
    shutil.copytree(root/'docs',target/'docs')
    licenses=target/'third-party-licenses'; licenses.mkdir()
    for wheel in (root/'runtime/wheels').glob('*.whl'):
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                if not name.endswith('/') and any(t in Path(name).name.lower() for t in ('license','copying','notice')):
                    dest=licenses/wheel.stem/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(name))
    python_license=root/'runtime/python/LICENSE.txt'
    if python_license.exists(): shutil.copy2(python_license,licenses/'Python-LICENSE.txt')
    for terms in (root/'runtime/python/tcl').glob('*/license.terms'):
        shutil.copy2(terms,licenses/(terms.parent.name+'-license.terms'))
    print(f'Installer payload: {target}')
    return target


if __name__=='__main__': package()
