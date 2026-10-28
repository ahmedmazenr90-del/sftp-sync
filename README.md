# SFTP Sync for Windows — offline build and installation

**Version 0.2.0.** Start with [START-HERE.txt](START-HERE.txt). The repository now carries the **actual Python 3.13.12 x64 installer and all 22 Windows dependency wheels**, including the compiler and test dependencies. Build and installation use no package-index access. Python does not need to be installed beforehand.

**Windows CI verified:** [run 40683133187 passed](https://github.com/ahmedmazenr90-del/sftp-sync/actions/runs/40683133187). Both EXEs compiled, all 39 tests and compiled self-tests passed, and packaged service installation/start/restart/removal passed on Windows Server 2022 x64. [Download the compiled offline deployment artifact](https://github.com/ahmedmazenr90-del/sftp-sync/actions/runs/40683133187/artifacts/12814046216). See [validation evidence and remaining production checks](docs/RELEASE-VALIDATION.md).

The source checkout does not contain precompiled application EXEs; download the artifact to install without building. Extract the downloaded artifact ZIP, then extract its included deployment ZIP and run `setup.bat`, `test.bat`, and `manage.bat`.

## Which batch file do I run?

| File | What it does | When to use it |
|---|---|---|
| `build.bat` | Initializes the bundled Python runtime, installs hash-pinned local wheels, tests code, builds both EXEs, tests EXEs and creates the deployment ZIP | Once on a Windows x64 build PC; internet and a preinstalled Python launcher are not required |
| `setup.bat` | Requests Administrator access, installs an **already compiled** app, protects data, registers and starts its Windows service | On the offline target server after building/extracting the deployment ZIP |
| `test.bat` | Runs an offline self-test in temporary folders, including verified move/backup, database, crypto and Windows imports/DPAPI | After build or installation; needs no server credentials |
| `manage.bat` | Opens the installed management UI with Administrator elevation | To configure servers/jobs and view health/history |
| `diagnose.bat` | Records OS/runtime/package/service checks without printing credentials | If build or setup fails |

Batch windows stay open. Logs are in `logs\build-latest.log`, `logs\setup-latest.log`, `logs\self-test-latest.log` and `logs\diagnostics-latest.log`. `--ci` suppresses batch pauses where supported.

## Offline build on Windows

1. Extract the **complete** source OfflineKit ZIP to a writable path, for example `C:\SftpSyncBuild`. Do not run within the ZIP, a protected Program Files folder, or a network share.
2. Double-click `build.bat`. No `py` command, system Python installation, `pip install` from the internet, or manual dependency setup is needed. All downloaded binaries are checked against `runtime\manifest.json`; pip uses `--no-index --require-hashes`.
3. Wait for **SUCCESS**. The result is `release\SftpSync-Offline-Deploy.zip`.
4. Copy that release ZIP to the offline Windows server. The full build kit is not needed on the target.

First build initializes a project-local Python installation under `runtime\python` and a clean `.venv-offline`. The official Python installer can register its per-user installation for maintenance, but PATH, Python launcher, file associations and shortcuts are disabled. If a conflicting same-version Python installation prevents the local target being created, the installer reports it in `logs\python-install.log`; do not guess from a disappearing batch window.

## Compiled output

| Output | Contents/use |
|---|---|
| `dist\SftpSync\SftpSync.exe` and `dist\SftpSync\runtime\` | Service/application bundle. Python DLL, Python modules, cryptography, pywin32, Tcl/Tk and other native libraries are included. Keep the whole directory together. |
| `dist\SftpSync-Portable.exe` | Single EXE containing its Python runtime and dependencies; extracts them into a temporary directory at launch. Intended as an alternate management launcher, not the installed service binary. |
| `release\SftpSync-Offline-Deploy.zip` | Both compiled forms, setup/management/test scripts, checksummed deployment manifest and instructions. Contains no SFTP credentials. |

No compiled application is included in a source-only checkout until a Windows build completes. Python's compiler and development files are not required on the server; required runtime dependencies travel with the app.

## Offline install and first transfer

1. Extract the complete deployment ZIP on the server and double-click `setup.bat`. Accept elevation. It copies the bundle to `%ProgramFiles%\SftpSync` and sets up `%ProgramData%\SftpSync` and the `SftpSync` Windows service.
2. Run `test.bat`; expect **PASS**.
3. Open elevated PowerShell in the extracted folder and create/grant your dedicated directories:
   ```powershell
   .\scripts\Grant-Path.ps1 -Path 'D:\SftpSync\Incoming'
   .\scripts\Grant-Path.ps1 -Path 'D:\SftpSync\Backup'
   ```
4. Run `manage.bat`. Add a server with hostname, port 22, username, trusted provider SHA256 fingerprint, and password or OpenSSH private key. Select it and click **Test selected**. You can enter/save configuration without internet; testing an actual cloud server requires network access.
5. Add a job: choose server ID, Upload/Download, **Copy**, absolute local/remote roots, optional local backup, pattern `*`, interval `60`, settle `30`, and initially Enabled=False. Upload means local → SFTP; Download means SFTP → local.
6. Use separate test folders. Enable the job, add a small source file, wait more than settle+interval and click **Refresh**. Confirm the destination, a successful Health row and `transferred` history. Follow [acceptance](docs/ACCEPTANCE.md) before switching to Move/Mirror or production paths.

The UI can close while the service continues. Windows Server 2019/2022/2025 Desktop Experience and Windows 10/11 x64 are intended targets; Windows certification/soak tests remain pending. Server Core has no desktop management surface. UNC shares require a suitable domain service identity plus share and NTFS permissions; see [operations](docs/OPERATIONS.md).

## Transfer and safety features

Scheduled upload/download; copy/move; recursive missing directories; optional verified local backup; prefix/UTC timestamps; SHA256 readback; durable recovery journal; mandatory host-key pinning; DPAPI-encrypted credentials; audit history and CSV export. Mirror removes extras into recoverable quarantine, with empty-source protection and a 10-file batch cap. Conflicting destination contents are not overwritten. Key generation and controlled manual rotation are supported; generic automatic provider credential renewal is not.

## Documentation and repository

- [Offline packaging details and troubleshooting](docs/OFFLINE.md)
- [Architecture and transfer semantics](docs/ARCHITECTURE.md)
- [Operations and permissions](docs/OPERATIONS.md)
- [Security and credential rotation](docs/SECURITY.md)
- [Windows release acceptance](docs/ACCEPTANCE.md)
- [Feature scope and limitations](docs/SCOPE.md)

The development working copy has a local Git history; download ZIPs contain a source snapshot. The publishing script initializes Git if needed. `scripts\Publish-GitHub.ps1` can create/push a private repository using an authenticated GitHub CLI. GitHub repository: [ahmedmazenr90-del/sftp-sync](https://github.com/ahmedmazenr90-del/sftp-sync).

Developer-only online installation remains possible with `requirements-build.txt`; the normal offline build uses the committed wheelhouse and `runtime\requirements-offline.lock` instead.

The bundled Python installer is stored as three hashed binary parts to fit the repository upload connection limit. Build automatically reconstructs and verifies it locally; internet is not needed. Keep all three .part files.
