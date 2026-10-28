# Feature coverage

| Requested capability | Version 0.2.0 behavior |
|---|---|
| New repository | Local Git repository and committed offline runtime assets; private GitHub creation script provided |
| Windows service | Native pywin32 SCM host; delayed auto start and crash restart scripts |
| Friendly UI | Native administrator desktop UI; server/job editing, health/history |
| Multiple SFTP endpoints | Password or private-key auth, independent pinned host identity |
| Source/destination | One-way upload or download per job; separate roots required |
| Copy | Recursive streaming copy with exclusive commit and SHA256 readback |
| Move | Verified copy, optional verified backup, then source file deletion |
| Delete/mirror | One-way destination extras quarantine; empty-source guard, 10-file cap; no permanent purge or empty-folder removal |
| Rename/timestamp | Prefix and UTC timestamp; preserved subdirectories; no arbitrary rename templates |
| Backup | Optional local content-addressed source backup before move deletion |
| Scheduling | Built-in interval scheduler, retry next interval; no cron/calendar schedules |
| Missing folders | Local/remote recursive creation within granted permissions |
| Windows permissions | Default LocalService plus service SID; explicit provisioning script; domain/UNC setup remains administrator work |
| Audit/history | SQLite events and transfer journal, latest 1,000 events in UI/CSV |
| Health | Last scan connection/transfer result, review due warning; no email/SMS or independent watchdog |
| SSH lifecycle | Host pinning, encrypted secrets, key generation helper, controlled manual rotation |
| Automatic renewal | Not generic: provider/CA-specific API integration required |
| Resource use | Serial jobs, 1 MiB buffers; no measured production resource guarantee |
| Deployment | Offline Python installer, 22 hash-locked Windows wheels, folder/single-EXE build, setup/upgrade/uninstall, smoke tests and Windows CI; Windows Server 2022 CI verified; production checks remain |

## Explicit limitations

- Not yet production-certified. Windows Server 2022 CI passed build, compiled self-tests and service installation/start/restart/removal; complete remaining acceptance checks on your server.
- No automatic overwrite/version replacement: changed files at the same destination name conflict. Use timestamped copy or unique producer filenames.
- No two-way conflict resolution, remote-to-remote jobs, remote backup destination, partial byte resume, bandwidth limits, cron, notification integrations or Windows MSI wizard.
- Local/remote metadata permissions and modification times are not preserved. Business payload contents are verified, not filesystem metadata.
- No central multi-user console, application roles, API or unattended provider-specific credential rotation.
- Backups, quarantine, journals and history require disk monitoring and manual lifecycle management.
- Files in reserved `.sftpsync-` paths are excluded. Windows-incompatible remote names fail rather than being silently renamed.
- Idle connection tests happen on scheduled enabled job scans. Disconnected sources cannot be safely treated as an empty listing.
- Entire file inventories are held in memory per job. No full-system resource benchmark or service soak test has been performed.

## Next deployment inputs

Record Windows version, target CPU architecture, domain/UNC requirements, provider, authentication method, trusted host fingerprint, source/destination mappings, file counts/sizes, overwrite expectations, business schedule and retention requirements. These determine whether version 0.1.0 is sufficient or needs provider integration and scheduling/retention extensions before production.
