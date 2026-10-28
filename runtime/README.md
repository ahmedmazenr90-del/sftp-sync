# Offline runtime assets (Windows x64 / Python 3.13.12)

These are real binary files, not placeholders or download-at-build stubs:

- `installers/python-3.13.12-amd64.exe`: official full Python installer, including pip, Tcl/Tk, standard library and native runtime components required for this build.
- `wheels/*.whl`: all 22 resolved application, Windows, packaging and test dependency wheels.
- `requirements-offline.lock`: exact package versions and SHA256 hashes. Do not edit independently of the wheelhouse.
- `manifest.json`: Python installer, seed/lock files and wheel sizes/checksums. Checked before bootstrapping.
- `requirements-seed.txt`: maintainer input used to assemble this snapshot.

`build.bat` initializes `python/` locally, then installs only these wheels in `.venv-offline`. Generated runtime directories are not committed; installer and wheels **are** committed and travel in the download.

The compiled folder build contains a different `dist/SftpSync/runtime/` folder created by PyInstaller. It includes only the runtime needed by the application, not the full compiler/wheelhouse. The single EXE embeds its own runtime internally. Neither form needs a separate Python install on the target server.

`python tools/runtime_manifest.py verify` verifies local bytes. The metadata dependency check is evaluated against Windows/CPython 3.13, so platform-specific dependencies such as colorama, pefile and pywin32-ctypes are included even when the kit is assembled on Linux.

Upstream licenses are included in the official installer and wheel metadata. Keep these upstream assets and compiled third-party license metadata when redistributing. Obtain updated assets from official Python.org/PyPI sources and rerun Windows acceptance for a new dependency snapshot. Checksums detect accidental changes; they are not an independent signature trust root.

The bundled Python installer is stored as three hashed binary parts to fit the repository upload connection limit. Build automatically reconstructs and verifies it locally; internet is not needed. Keep all three .part files.
