"""Create/verify the offline kit and resolve wheel metadata for Windows, not host OS."""
import argparse
import email
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def wheel_metadata(path):
    with zipfile.ZipFile(path) as z:
        metadata = next(n for n in z.namelist() if n.endswith('.dist-info/METADATA'))
        return email.message_from_bytes(z.read(metadata))


def verify_dependencies(wheels):
    # packaging is included in the wheelhouse and installed in the build environment.
    from packaging.markers import default_environment
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    packages = {}
    for path in wheels:
        m = wheel_metadata(path)
        key = canonicalize_name(m['Name'])
        if key in packages:
            raise ValueError('Multiple wheel versions for '+key)
        if not any(tag in path.name for tag in ('win_amd64','none-any')):
            raise ValueError('Wrong-platform wheel: '+path.name)
        packages[key] = m
    env = default_environment()
    env.update(os_name='nt',sys_platform='win32',platform_system='Windows',platform_machine='AMD64',
        python_version='3.13',python_full_version='3.13.12',implementation_name='cpython',extra='')
    for m in packages.values():
        for spec in m.get_all('Requires-Dist',[]):
            req = Requirement(spec)
            if req.marker and not req.marker.evaluate(env):
                continue
            dep = packages.get(canonicalize_name(req.name))
            if dep is None or dep['Version'] not in req.specifier:
                raise ValueError(f"Unsatisfied Windows dependency of {m['Name']}: {spec}")
    return packages


def write_manifest(root=ROOT):
    runtime = root/'runtime'
    wheels = sorted((runtime/'wheels').glob('*.whl'))
    if not wheels:
        raise ValueError('No Windows wheels found')
    packages = verify_dependencies(wheels)
    installer = runtime/'installers/python-3.13.12-amd64.exe'
    if installer.read_bytes()[:2] != b'MZ':
        raise ValueError('Python installer is not a Windows executable')
    requirements = []
    for path in wheels:
        m = wheel_metadata(path)
        requirements.append(f"{m['Name']}=={m['Version']} --hash=sha256:{sha256(path)}")
    (runtime/'requirements-offline.lock').write_text('\n'.join(sorted(requirements,key=str.lower))+'\n',encoding='utf-8')
    files = [installer,runtime/'installers/innosetup-6.7.3.exe',*sorted(installer.parent.glob(installer.name+'.part*')),*wheels,runtime/'requirements-offline.lock',runtime/'requirements-seed.txt']
    doc = {'schema':1,'target':'Windows x64 / CPython 3.13.12','python':'3.13.12',
        'installer_url':'https://www.python.org/ftp/python/3.13.12/python-3.13.12-amd64.exe',
        'package_source':'PyPI wheels downloaded with pip --only-binary=:all:',
        'files':[{'path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':sha256(p)} for p in files]}
    (runtime/'manifest.json').write_text(json.dumps(doc,indent=2)+'\n',encoding='utf-8')
    return len(packages)


def ensure_installer(root, manifest):
    installer=root/'runtime/installers/python-3.13.12-amd64.exe'
    if installer.is_file():
        return
    parts=sorted((root/'runtime/installers').glob('python-3.13.12-amd64.exe.part*'))
    expected=[entry for entry in manifest['files'] if '.exe.part' in entry['path']]
    if len(parts)!=3 or len(expected)!=3:
        raise ValueError('Offline Python installer parts are missing')
    for entry in expected:
        part=root/entry['path']
        if not part.is_file() or part.stat().st_size!=entry['bytes'] or sha256(part)!=entry['sha256']:
            raise ValueError('Damaged Python installer part: '+entry['path'])
    temp=installer.with_suffix('.assembling')
    try:
        with temp.open('wb') as dst:
            for part in parts:
                with part.open('rb') as src:
                    for block in iter(lambda:src.read(1024*1024),b''): dst.write(block)
        entry=next(x for x in manifest['files'] if x['path'].endswith('.exe'))
        if sha256(temp)!=entry['sha256']:
            raise ValueError('Reassembled installer checksum failed')
        temp.replace(installer)
    finally:
        if temp.exists(): temp.unlink()


def verify_manifest(root=ROOT):
    manifest = json.loads((root/'runtime/manifest.json').read_text(encoding='utf-8'))
    if any(x['path'].endswith('.exe') for x in manifest['files']):
        ensure_installer(root, manifest)
    for item in manifest['files']:
        p = root/item['path']
        if not p.is_file() or p.stat().st_size != item['bytes'] or sha256(p) != item['sha256']:
            raise ValueError('Missing or damaged offline asset: '+item['path'])
    expected = {item['path'] for item in manifest['files'] if item['path'].endswith('.whl')}
    actual = {p.relative_to(root).as_posix() for p in (root/'runtime/wheels').glob('*.whl')}
    if actual != expected:
        raise ValueError('Unexpected or missing wheel files')
    return len(expected)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['write','verify']); args=parser.parse_args()
    count = write_manifest() if args.action=='write' else verify_manifest()
    print(f'Offline kit {args.action}: {count} Windows wheels verified')
