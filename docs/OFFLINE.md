# Offline package design and troubleshooting

## Why the old build could fail

The previous batch assumed `py -3.12` was installed and could create a virtual environment, then called online pip. A missing launcher, wrong Python version, no network, proxy/TLS failure or dependency install error could stop the build. It did not retain a transcript or pause reliably. The earlier package was source code, not a compiled deployment release. Without the actual error output, the exact cause on your PC cannot be identified retrospectively.

The new offline build uses its own bundled Python installer, a local wheelhouse, SHA256 verification, a fresh environment, explicit error checking and persistent transcripts. It compiles the service folder bundle and a one-file alternative, then runs self-tests on **both**. Setup refuses a missing compiled runtime instead of attempting to install source code.

## What stays offline

- Build: local installer + local hashed wheels; no package-index queries. No global `py` or `python` discovery.
- Installation: compiled files already carry Python/native DLLs; no pip, download, WinSCP or Python installer is invoked on the target server.
- Management: server/job configuration, local audit/history and offline self-test work offline.
- Transfers: a cloud SFTP host naturally requires network connectivity to that host. Offline provisioning does not mean offline cloud file transfer.

The build kit includes the compiler requirements; the runtime release contains application requirements only. The folder service is used for predictable startup without one-file runtime extraction. `SftpSync-Portable.exe` contains dependencies inside the EXE but unpacks them into a temporary folder during execution. Neither is native machine-code compilation of all Python sources; PyInstaller bundles interpreter, bytecode and native libraries.

## Troubleshooting table

| Symptom | Check/action |
|---|---|
| `py` not found | New build does not use it; ensure you replaced the old package completely. |
| Missing runtime/manifest/installer/wheels | Extract the entire OfflineKit ZIP. GitHub source-only copies must include the committed runtime binaries. |
| Checksum failed | Re-extract a clean kit. Do not download arbitrary replacement files or disable verification. |
| Windows Python installer exit code | Read `logs\python-install.log`. Target must be writable; same-version existing installations can affect per-user installer behavior. A requested reboot (3010) needs a restart before retry. |
| Tests fail with WinError 5 under `Temp\pytest-of-...` | Update the repository and rerun build.bat. Each build now uses its own `logs\build-work-<id>` temporary workspace and explicit pytest base directory. No profile-folder ACL changes are needed. |
| Access denied while building | Extract to `C:\SftpSyncBuild` or another writable local directory, not Program Files. Close any process holding `.venv-offline`. |
| Missing pip/package/module | Inspect the failing step in `logs\build-latest.log`; wheelhouse and lock file must belong to the same snapshot. |
| Compiled app/runtime missing in setup | Build has not succeeded, or you copied only the EXE. Use the full deployment ZIP. |
| Setup says service exists | Use `scripts\Upgrade.ps1` from the new compiled release. Back up ProgramData first. |
| Application DLL missing | Keep `SftpSync.exe` with its entire `runtime` directory. Run `test.bat`. |
| Service access denied for transfer folder | Run `Grant-Path.ps1` on dedicated local/backup roots; use proper domain credentials for UNC shares. |
| Cloud server test fails offline | Offline setup does not provide a route to a remote server. Check network/firewall/DNS separately. |
| Nothing happens after enabling | Wait for settle time plus interval, click Refresh, inspect Health/History and Windows service state. |

Run `diagnose.bat` and provide the resulting diagnostics plus build/setup transcript when a problem persists. These diagnostics do not dump saved passwords, private keys or database content. Avoid including those secrets with troubleshooting messages.

## Maintainer refresh

The committed installer and wheelhouse make the delivered snapshot usable offline; users do not run a preparation/download script. To deliberately update the snapshot, a maintainer downloads an official full Python installer and compatible Windows binary wheels on a connected machine, resolves **all target-Windows markers**, regenerates hashes/lock with `tools/runtime_manifest.py write`, and commits assets with the source changes. Then run `build.bat --ci` and the Windows installation acceptance workflow. Do not claim a Windows build succeeded based only on a Linux wheel dependency check.
