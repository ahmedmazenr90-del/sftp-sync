# Operations runbook

Version 0.3.0 installs through **Setup.exe**. Run the wizard and open the **SFTP Sync** desktop/Start menu shortcut. Runtime verification is automatic; use **Run self-test** inside the app for a local test. Rerun Setup.exe to repair or upgrade; uninstall through Windows Installed apps. Configuration and history survive upgrades/uninstall.

## Accounts and directories

Default service identity is `NT AUTHORITY\LocalService`. Its enabled service SID `NT SERVICE\SftpSync` receives Modify on `%ProgramData%\SftpSync`, and only explicitly provisioned transfer/backup folders. Administrators and SYSTEM retain full control. Executables in `%ProgramFiles%\SftpSync` are not writable by the service. Configuration and private keys are never placed under a transfer root.

`Grant-Path.ps1` creates a local directory if absent and adds an inheritable Modify grant for the service SID, preserving existing ACLs. Grant only dedicated transfer roots, never the system drive or an application installation. Modify is needed for temporary writes, rename, move deletion and quarantine. Provision every local/backup path before enabling a job; a service cannot create `D:\NewFolder` if it lacks create rights on the parent. Remote paths are created by the SFTP account and require corresponding server permissions.

For **UNC shares**, LocalService does not supply your interactive domain credentials. Use Services → SFTP Sync → Log On to select a dedicated domain service identity (or have your Windows administrator configure a gMSA). Grant that identity Log on as a service, NTFS access and SMB share access; verify the service SID remains enabled for ProgramData. Use UNC paths, never mapped drive letters. The installer does not create AD users, set domain policy or grant remote share permissions. Do not put account passwords in batch files.

Private key paths must be readable by the service identity. Generate a key with `scripts\Generate-Key.ps1` and grant required parent traversal access. Do not use a key inside your user profile unless the service has explicit access.

## Common service actions

Run elevated PowerShell:

```powershell
Get-Service SftpSync
Stop-Service SftpSync
Start-Service SftpSync
Get-WinEvent -LogName Application -MaxEvents 100 | Where-Object ProviderName -Match 'SftpSync|Python'
```

`SftpSync.Service.exe --console` runs the worker interactively for diagnosis only; stop the service first. It uses the same OS worker lock and data location. Do not run it under a different ProgramData override. The service processes one job at a time; the UI can close without stopping it.

Health contains the last completed scan result per job, not a live network monitor or independent heartbeat. Compare its timestamp to the job interval plus expected processing time. A frozen worker may still appear Running in SCM; external monitoring is needed for hangs. SCM recovery handles process termination. Credential review dates are administrator-defined reminders, not discovered expiry dates.

## Backups and history

The application stores its database under `%ProgramData%\SftpSync\state.db` (with WAL/SHM during operation). Back up the whole directory **while the service and UI are stopped**, or use SQLite's online backup API in a separately controlled backup job. Copying the live `.db` alone is unsafe. DPAPI machine-encrypted credentials normally cannot be restored on a different machine; re-enter credentials after disaster recovery to a new server.

File backup archives are content-addressed and retained indefinitely. Mirror quarantine is retained indefinitely. History and transfer journals have no automatic retention deletion. Monitor free space and archive them deliberately; removing journal rows affects idempotency. The UI shows/exports the latest 1,000 history events; the database retains all events. CSV fields are neutralized for spreadsheet formula injection.

History failures intentionally record exception classes. For access failures check the selected job roots, Windows effective permissions and remote account permissions. For SSHException verify host pin, provider key changes and supported algorithms. Use provider logs for authentication detail; never enable verbose secret-bearing SSH logs into shared folders.

## Restore a quarantined file

1. Disable the mirror job, wait for its active scan to finish, then stop the service.
2. Find `quarantined`/`quarantine_planned` in history. Both original and trash-relative paths are recorded.
3. Verify target absence and restore the file using Windows Explorer or a trusted SFTP client. Compare the recorded SHA256 when available.
4. Resolve the reason it was absent on the source before restarting. Otherwise the next mirror scan will quarantine it again.

No irreversible file/folder purge is automatic. Empty directories remain after move or mirror.

## Migration from WinSCP and Task Scheduler

1. Record existing directions, includes/excludes, overwrite behavior, rename rules, run times, accounts and credentials. Keep the original scripts as rollback material.
2. Create isolated test local and remote paths. Start with a disabled **copy** job, no mirror. Obtain the trusted provider fingerprint independently.
3. Run Windows acceptance, including denied permission, interrupted transfer, restart and conflict cases. Size resource usage on representative files.
4. Pause the legacy scheduler and confirm no `.bat` or WinSCP process is still transferring. Do not let both systems own the same roots.
5. Enable the new service for a small pilot, compare manifests/hashes and check health/history.
6. Enable move or mirror only after the copy pilot succeeds. Mirror quarantines extras, with empty-source protection and 10-file batch cap. Larger deliberate cleanups should be handled separately after reviewing the file list.
7. Keep backups and rollback scripts throughout the pilot. To roll back: stop SftpSync, inspect committed move records and both sides, reconcile moved files, then resume the legacy scheduler.

## Upgrade and uninstall

Run the new **Setup.exe**. It stops the existing service, replaces application files, retains configuration/history and any domain service identity, verifies the runtime, and restarts the service. The installer creates a Windows uninstaller and shortcuts. Back up ProgramData before upgrading.

Use Windows Installed apps → SFTP Sync → Uninstall to remove the application and service. Configuration, history, keys, transfer folders and backups remain for recovery. If installation fails, review the setup log and `%TEMP%\SftpSync-install-error.log`; rerunning Setup.exe is the supported repair path.
