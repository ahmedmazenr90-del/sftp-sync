# SFTP Sync for Windows

A self-hosted Windows service and native desktop management application for reliable, scheduled file exchange between Windows folders and cloud SFTP servers. Version **0.1.0 — deployment candidate**.

**Release status:** source and automated core/real-SSH integration tests are provided. Windows binaries must be built on Windows. Installation, SCM lifecycle, DPAPI and NTFS permissions have not been executed on a Windows host in this development environment. Complete [Windows acceptance](docs/ACCEPTANCE.md) before replacing your current production scheduler.

## Included

- Native desktop UI: multiple servers and jobs, test connection, upload/download, copy/move/mirror, filename prefix, UTC timestamps, glob filtering, backups, interval scheduling, enable/disable, health and history, CSV export.
- Background Windows service independent of the UI and user sign-in; delayed start and automatic restart on process failure.
- Password or OpenSSH private-key authentication, encrypted passphrases/passwords using Windows machine DPAPI, mandatory SHA256 host-key pinning.
- Recursive missing-directory creation on each side, dedicated Windows service SID, least-privilege default service identity, explicit path ACL provisioning script.
- Streamed temporary writes, SHA256 readback, exclusive destination commit, source-change checks, durable SQLite journal and retry recovery.
- Mirror removal uses a recoverable destination quarantine, never permanent deletion. Empty-source and batch limits protect against mass removal.
- Local health status, network timeout/keepalive, retry on next interval, credential review due alerts.
- Windows build/setup/upgrade/uninstall scripts, GitHub CI, tests, architecture/security/operations documentation.

## Build and install

Use Windows Server 2019/2022/2025 with Desktop Experience or Windows 10/11 x64. These are intended deployment targets, not yet a certified compatibility matrix. Server Core can run the service, but the native management UI requires a desktop session.

1. Install **Python 3.12 x64** with the `py` launcher on your build PC. Build dependencies require internet access. Run `build.bat` from the repository root.
2. Copy the repository's `dist`, `scripts`, `docs`, `setup.bat`, `manage.bat` and `README.md` to your target server, preserving layout. Python is bundled; it is not required on that server.
3. Open Command Prompt **as Administrator** and run `setup.bat`.
4. For each local/backup directory, run from elevated PowerShell:
   ```powershell
   .\scripts\Grant-Path.ps1 -Path 'D:\Transfers\Inbound'
   .\scripts\Grant-Path.ps1 -Path 'D:\Transfers\Backup'
   ```
5. Run `manage.bat` as Administrator. Add a server with its fingerprint obtained from the provider through a trusted channel; test it. Add a **disabled copy job** and choose roots. Source and destination are determined by Upload/Download.
6. Enable the test job and inspect Health/History. Follow the acceptance checklist before enabling move or mirror.

No Windows administrator password or SFTP secret should be committed to Git. Initial configuration is empty; no connections or transfers occur until jobs are enabled.

## Create the GitHub repository

This deliverable contains an initialized local Git repository and commit. On a machine with Git and GitHub CLI authenticated to your account:

```powershell
.\scripts\Publish-GitHub.ps1 -Name sftp-sync
```

This creates a **private** repository and pushes `main`. To use an organization, pass `organization/sftp-sync`. A hosted repository has not been created automatically because the connected GitHub tools do not expose repository creation.

## Documentation

- [Design and transfer state machine](docs/ARCHITECTURE.md)
- [Installation, operation, permissions, recovery and migration](docs/OPERATIONS.md)
- [Security and SSH key lifecycle](docs/SECURITY.md)
- [Windows acceptance checklist and measured test evidence](docs/ACCEPTANCE.md)
- [Feature coverage and explicit limitations](docs/SCOPE.md)

## Development

```sh
python -m pip install -r requirements-build.txt
python -m pytest -q
```

Run tests from this repository directory. The integration tests start a real loopback SSH/SFTP server and need permission to bind a local TCP port. Windows-specific modules are imported only in the Windows UI/service entry points.

Low resource design: one active job at a time, 1 MiB transfer buffers, no web server, polling sleeps when idle. File inventories and journaling grow with workload; hashing adds disk/network reads. No CPU/RAM benchmark claim is made until measured against your file counts and sizes.
