# Validation and Windows acceptance

See [Windows CI results](RELEASE-VALIDATION.md) for the successful compiled build and service lifecycle checks. The checklist below also includes production-machine checks that CI does not cover.

## Executed in development

Linux, Python 3.12, Paramiko 5.1.0. The original engine/integration suite had 31 passing tests; current totals are recorded in TEST-RESULTS.txt. Run `python -m pytest -q` from the repository root. Automated tests cover copy idempotency, source retention on conflicts/corruption, verified move backup, backup failure and timestamp retry, source mutation, local symlink escape, unsafe Windows names, nested download, crash-after-rename recovery, recent-file deferral, overlapping root rejection, exclusive commits, mirror quarantine/limits/empty-source guard, credential review alerts, missing destination recreation and cancellation.

Loopback integration starts a real Paramiko SSH/SFTP server with password authentication. It verifies missing remote directories, upload and download moves with content readback, and rejection of a mismatched host fingerprint. It does not substitute for testing the actual provider's SFTP server implementation.

## Windows release gate (CI subset verified; target-server checks remain)

- [ ] Run `build.bat` on a clean Windows x64 builder using the bundled offline Python 3.13.12 runtime. Preserve complete test and PyInstaller output.
- [ ] Check the packaged executable starts without Python installed on a clean target; inspect antivirus/code-signing requirements.
- [ ] Run elevated `setup.bat`, verify delayed auto start, LocalService identity, enabled service SID, protected executable/data ACLs and recovery settings.
- [ ] Open UI as Administrator; verify a standard user cannot open protected config or read DPAPI blobs from ProgramData.
- [ ] Configure test-only server and disabled job. Test correct/incorrect fingerprint, password, encrypted private key and passphrase.
- [ ] Provision local/backup folders with `Grant-Path.ps1`; verify service creates nested local/remote paths, and refuses unauthorized paths without deleting source.
- [ ] For domain shares, configure the actual service identity and verify share and NTFS access after reboot without an interactive login.
- [ ] Test representative nested files, zero-byte files, large files, non-ASCII names, duplicate names, case collisions and Windows-incompatible remote filenames.
- [ ] Compare source/destination SHA256 using independent tools; inspect backup and journal entries.
- [ ] Interrupt network mid-transfer, terminate the service process, reboot the machine, and retry. Confirm no exposed partial finals and no duplicate timestamp filenames.
- [ ] Test disk full, remote quota, permission loss, changed source and changed destination. Confirm sources survive failed move and backups.
- [ ] Test mirror on disposable roots: extras go to recoverable trash, empty source blocks removal, >10 extras blocks removal. Restore an item and inspect audit.
- [ ] Test stop/start, automatic crash restart and duplicate console-worker refusal; verify UI closes independently of service.
- [ ] Rotate credentials with overlapping old/new authorization, test jobs, then revoke old authorization. Verify review-date warning.
- [ ] Test upgrade, rollback and uninstall; confirm data preservation.
- [ ] Run a 48–72-hour workload soak. Record idle/peak memory, CPU, files/second, transfer throughput, extra hash I/O, free space and worst-case stop duration.
- [ ] Disable legacy WinSCP scheduler before the isolated production pilot. Maintain a reviewed rollback process.

Do not mark these steps passed from source inspection or CI packaging alone. Archive actual results with the release.

## Offline packaging release gate

- [ ] Disable internet access on a clean Windows x64 build PC with no Python installed; extract the full OfflineKit and run build.bat.
- [ ] Confirm no external package index is contacted; all 22 wheel hashes and the installer hash match.
- [ ] Run both compiled EXEs with --self-test; verify Tcl/Tk, SQLite, SSH crypto, service imports and DPAPI.
- [ ] Copy ONLY the deployment ZIP to a second offline Windows PC with no Python; run setup.bat and test.bat.
- [ ] Test UAC elevation, friendly pre-install launch messages, START-HERE flow and all persistent error logs.

## Setup.exe release acceptance (0.3.0)

- Build release/Setup.exe with the bundled offline Inno compiler.
- Install it on Windows x64 without a preinstalled Python runtime; accept UAC.
- Confirm automatic runtime test, service Running status, desktop/Start menu shortcuts and default working directories.
- Open the desktop app and use Run self-test; configure a test server/job.
- Repair by rerunning Setup.exe; verify saved configuration, history and service identity remain.
- Uninstall through Installed apps; verify the service is removed while operational data remains.

Windows CI automates unattended install, GUI initialization, self-test, repair and uninstall. Manually verify the interactive wizard and actual target environment before production.
