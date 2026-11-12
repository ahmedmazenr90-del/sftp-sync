# SFTP Sync — install with Setup.exe

The build now follows the same **Inno Setup installer** approach as Advanced MC. **Version 0.3.11** produces one installer:

```text
release\Setup.exe
```

## Windows Server 2012 R2 compatibility

Version 0.3.7 uses a native CMD/SC/ICACLS service installation hook on Windows versions before 10.0, for servers that cannot execute PowerShell. Modern Windows retains the original PowerShell service hook. A first install still requires administrator elevation and permission to create Windows services. The native hook preserves the existing account on repair but cannot override software restriction policies. Test it on a disposable legacy server and inspect service status after installation. 

The installer now allows Windows NT 6.3 (Windows Server 2012 R2). The build checks compiled PE headers for minimum OS/subsystem versions exceeding 6.3. This does **not** establish end-to-end compatibility of Python, its native dependencies, Windows APIs, the UI, or the service. CI runs on Server 2022, so test installation, service startup, SSH authentication, transfers, repair and uninstall on a disposable Server 2012 R2 machine before production. This legacy operating system is outside standard Microsoft support.

## Install and test

1. Double-click **Setup.exe** and accept Administrator access.
2. Follow the wizard. It installs the app, bundled Python/native runtime, Windows service, permissions, default working folders, desktop/Start menu shortcuts and uninstaller. Runtime verification is automatic.
3. Leave **Open SFTP Sync** selected on the final page, or open the **SFTP Sync** desktop shortcut.
4. Click **Run self-test** in the app. Then add your SFTP server, test the connection and create a disabled **Copy** job using test paths before enabling it.

You do **not** run setup/test/manage batch files. You do not install Python, pip, WinSCP or Inno Setup on the target server. Setup and configuration work offline; connecting to a cloud SFTP server still needs network connectivity.

The default local test folders are under `%ProgramData%\SftpSync\Transfers\Incoming`, `Outgoing` and `Backup`. They are created with service access. Use separate local folders for different jobs. For custom folders outside this tree or domain/UNC shares, grant the actual service identity appropriate rights; see [operations](docs/OPERATIONS.md).

## Build from this repository

Extract/clone the complete repository to a writable local Windows x64 folder, then run the **one developer batch file**:

```bat
build.bat
```

**Every build first empties and recreates `build`, `dist`, and `release`**, so old EXEs/installers cannot be mistaken for new output. Close any application running from those folders before building. Source files, bundled dependencies, logs and installed application data are retained.

All requirements are included: Python 3.13.12 full installer (three verified parts), 22 locked Windows dependency wheels, and Inno Setup 6.7.3 installer/compiler. The build verifies hashes, initializes its local tools, runs tests, compiles the desktop app and service, tests the compiled runtime and creates **release\Setup.exe**. No build-time downloads are required. Logs are in `logs\build-latest.log`.

The compiler is initialized under `runtime\inno`, Python under `runtime\python`, and packages in `.venv-offline`. These are development tools; the final Setup.exe carries only what the installed application needs. Compiled intermediate files in `dist` are not the deployment package.

## Update or remove

- **Update/repair:** run the new Setup.exe over an existing installation. It stops the worker before replacing files, preserves configuration/history/keys and existing service account identity, verifies the runtime, and restarts the service. Back up operational data before upgrades.
- **Uninstall:** use Windows Installed apps → SFTP Sync → Uninstall. The service and program files are removed; configuration, logs, keys and transferred/backup files remain for recovery.
- **Background operation:** closing the UI does not stop synchronization. The Windows service continues after sign-out and starts automatically after reboot.

## Features

Scheduled one-way upload/download; copy, verified move and recoverable mirror quarantine; missing-directory creation; optional local backup; prefixes and UTC timestamps; SSH host fingerprint pinning; encrypted passwords/passphrases; transfer journal, audit history, CSV export and health status. Conflicting destination contents are not silently overwritten. SSH key generation/manual rotation is supported; automatic provider-specific credential renewal is outside this release.

## Validation

The previous folder-based release passed Windows Server 2022 CI, including real SSH/SFTP tests, compiled self-tests and service lifecycle. The new Setup.exe pipeline additionally tests the real installation wizard in unattended mode, desktop UI initialization, repair/data preservation and uninstall. Check the latest [GitHub Actions run](https://github.com/ahmedmazenr90-del/sftp-sync/actions) for the result of the installer version you download. Interactive wizard use and your actual provider/workload still require acceptance testing.

[Operations](docs/OPERATIONS.md) · [Offline build details](docs/OFFLINE.md) · [Security](docs/SECURITY.md) · [Architecture](docs/ARCHITECTURE.md) · [Acceptance](docs/ACCEPTANCE.md) · [Feature scope](docs/SCOPE.md)

## First SFTP connection with a username/password

New server profiles default to **Server verification: automatic**. Enter hostname, port, username and password, then Save and Test selected. Leave private key and key passphrase blank for password login. No fingerprint is required, displayed or confirmed in Automatic mode. New and changed host keys are accepted on every connection, including scheduled transfers.

Automatic mode encrypts traffic but does not authenticate the server's identity; an impersonating server could receive your login/files. Choose **pinned** if you need server identity protection: Get fingerprint, verify it through a trusted source and save it. Existing profiles retain their pinned behavior until explicitly changed to Automatic. Automatic mode does not bypass passwords, network/firewall restrictions or account expiry.

## Local-to-local jobs (no external scheduler)

Version 0.3.8 adds a third direction, **local**. In Transfer jobs choose **Local folders (no SFTP server)**, direction **local**, Local source path `E:\\SFTP_TZW\\B2B\\Order_Temp` and destination path `E:\\SFTP_TZW\\B2B\\Order` (entered in **Remote path / local destination**). Set action **copy**, pattern `*`, scan interval **300 seconds**, minimum source age **30 seconds**, and enable only after validating both directories. Source and destination must not overlap. A local destination may be used as the source of a separate upload job; independent jobs do not enforce backup-before-Oracle-delete sequencing. Use **move** to consume files from Order_Temp after a verified local transfer, or **copy** to retain them. This exact-root handoff is allowed only between one SFTP download job and one local job. For a download configured as **copy**, moving the local staging file may cause it to be downloaded again on a later scan; use an appropriate source lifecycle. The three jobs do not enforce remote backup before deleting the Oracle Order source. No PowerShell, Task Scheduler or WinSCP is needed for the local handoff.

## Selecting exactly which files to transfer

**Include subfolders defaults to False**, including older jobs without this setting. Only files immediately inside the configured source folder are considered. Set True explicitly to recurse into child folders. File pattern `text.txt` selects that exact root-relative name; `*.txt` selects all matching text files in the selected scope; `*` selects all files. In root-only mode, mirror also leaves destination subfolders untouched.

For `/SFTP_TZW/B2B/text.txt` only: Remote path `/SFTP_TZW/B2B`, File pattern `text.txt`, Include subfolders False. Start with Copy while testing; Move deletes source files after verification/backup. A timestamp changes the destination name, not which source files match. Already completed moves are not automatically undone by changing the filter.

## Names, timestamps and filename preservation

Give each server and transfer job a **name** and optional **description**. Tables, server selection, health, history and CSV exports show friendly names; IDs remain internal and existing references are preserved. Older unnamed servers display their hostname; unnamed jobs display their direction and remote folder until you name them.

History/health show readable **local Windows time**, for example `28-Oct-2026 10:33:50 PM`; the database retains the precise UTC audit values. Transfer details show source → destination instead of raw JSON/checksum data. Raw audit data remains stored.

**Add date/time to filename (UTC)=False** and a blank prefix preserve source filenames. True intentionally renames new transfers, for example `test_2026-10-28_19-33-46_UTC.txt`. Different file versions arriving in the same second get `_2`, `_3`, etc. without overwriting an existing file. Previously transferred files are not renamed back; pending retries retain their originally journaled target name.

### Daily backups and logs
Set the job's Backup folder to `C:\SftpSync\Backup`. New files go into local-date folders, for example `Backup/2026-10-29/text.txt`. Original filenames are kept; collisions get `_2`, `_3`, etc. Files are verified and never overwritten. Retries reuse the journaled backup path. Each date folder contains one `history.log` shared by all configured jobs using that backup folder, with timestamp, job name, direction, action, local/remote paths, backup verification, transfer results and failures. Each line is a complete JSON record readable in a text editor. The SQLite audit remains available in the app. Existing older backups are retained without moving them.

### Appearance
The management window has a Theme selector: **Follow Windows** (default), **Light**, or **Dark**. Follow Windows tracks the signed-in user’s Windows app color setting while the app is open. The choice is saved per Windows user and does not change service settings. Tables, tabs, controls and configuration forms follow the selected palette. Windows-owned file pickers, message boxes and title bars use the appearance supplied by Windows/Tk.

Light mode preserves the original native Windows controls and spacing. Dark mode uses a separate dark palette with compact controls; switching back to Light restores the untouched Windows theme.

Dark mode uses a GitHub Desktop-inspired charcoal palette, flat table headers, subtle control borders, blue selection highlights and a dark Windows title bar where supported. Light mode retains the original Windows appearance.

Tables use left-aligned headings and values; columns stretch with the window. The main window has a minimum size of 1100 × 720 so action buttons stay visible (minimizing to the taskbar still works). Dark captions are reapplied when the window is mapped; Windows 11 additionally receives explicit dark caption/border and white title text colors.

Configuration popups apply title-bar colors after their own native window is mapped, including a delayed reapply after Tk finishes creating the Windows frame. The Windows GUI smoke check reads the main and popup dark-caption attributes in both Dark and Light modes where supported.

Self-test success/failure notifications use an app-owned themed popup, including its body, OK button and title bar.

Refresh preserves current table column widths. Transfer job forms use checkboxes for subfolders, filename timestamps and scheduled transfers, with direction/action and scan interval/source age arranged side by side. Forms open at their content size and cannot be shrunk to hide fields or Save.


## Clearing History

Use **Clear history** beside **Export history CSV** in the management window. A confirmation dialog defaults to No; export first when a retained copy is required. This clears the visible SQLite history events but intentionally does **not** clear transfer idempotency journals, backup tracking, health status, configuration, or dated per-job audit log files. New events continue to appear normally.
