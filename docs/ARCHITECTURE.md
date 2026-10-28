# Architecture

## Components

| Component | Responsibility |
|---|---|
| `main.py` | Frozen executable dispatch: UI, console diagnosis or Windows SCM |
| `sftpsync/ui.py` | Administrator-only native Tk interface; no listening web port |
| `sftpsync/service.py` | Windows service lifecycle and graceful stop request |
| `sftpsync/core.py` | Scheduler, validation, local paths, journal, transfer and quarantine engine |
| `sftpsync/remote.py` | Paramiko SFTP adapter, configurable Automatic/Pinned host-key policy, remote directory creation |
| `sftpsync/security.py` | DPAPI secrets and fixed ProgramData location |
| `scripts` | Build/deployment, permissions, upgrade and credential provisioning |

The management process writes configuration to SQLite. The worker reloads it on each scheduler cycle. An in-progress job uses its configuration snapshot until it finishes. Disabling or editing a job does not immediately interrupt that job. Stop the service before emergency changes.

The service owns an OS file lock to reject a concurrent console worker. SCM prevents duplicate service instances. SQLite WAL and transactions coordinate UI and worker access. The configuration lives in a singleton row, servers and jobs in JSON; history, per-file state and health use separate tables.

## Transfer algorithm

1. Connect with bounded timeouts and configured credentials. Pinned mode verifies the configured fingerprint; Automatic mode accepts new/changed keys without prompts and does not authenticate server identity. Create remote root components (0700 request) and local root if absent. Missing source roots are also created; a wrong empty source is not treated as permission to empty a mirror.
2. Inventory regular files recursively, omitting symbolic links, Windows junctions and reserved `.sftpsync-` temporary/quarantine names. Paths must remain within the configured root and be Windows-safe.
3. Apply include glob and minimum source age. Hash eligible source bytes, confirm metadata unchanged, and journal a stable destination filename. UTC timestamps are chosen once per source version and reused on retry.
4. Copy through a unique temporary file at the destination. Flush and locally fsync, then compare source and destination SHA256. Rename without overwriting an existing final filename.
5. Confirm the source remains unchanged. If backup is configured, create and verify a local archive at `<backup>/<job>/<source-sha256>/<relative-path>`.
6. Journal committed status. For move, check source metadata/hash again, then delete the source file. Journal done and write a history record.
7. On connection errors or access failure, retain the source and retry on the next interval. A matching committed destination can be reused after restart. A changed destination causes a conflict. A lost destination in a copy job is restored on a subsequent scan.

Mirror is one-way copy plus quarantine of destination files absent from the source. It requires `pattern=*` and unchanged filenames. The full source scan must succeed first. An empty source with extras or more than 10 extras refuses quarantine. Source scan metadata and destination metadata are rechecked. Quarantined files stay at `<destination>/.sftpsync-trash/<UTC_batch>/<original-path>`, with planned and completed audit records. Empty directories are retained. There is no automatic trash purge.

## Failure semantics

- Network loss before commit: unique partial temp is never exposed as final. Cleanup is attempted; if the connection is gone a reserved orphan temp may remain.
- Loss immediately after rename: next attempt verifies final content and continues without duplicate timestamp names.
- Backup failure: source retained; destination may already exist and is reused on retry.
- Crash immediately after move deletion: committed journal row is reconciled against the destination on the next run.
- Conflict: no overwrite; an operator must resolve it. Different contents using the same filename are not silently replaced.
- Permission/host-key failure: fail closed and retain source. Health reports the exception class, not potentially secret-bearing exception text.

This is an at-least-once file processing design, not distributed exactly-once delivery. SQLite, remote filesystem and source deletion cannot participate in one transaction. Audit storage is local and mutable by administrators. Remote durability ultimately depends on server/storage guarantees; SFTP flush/rename is not proof of remote disk persistence.

## Scheduling and scaling

Intervals are seconds measured from completion, not cron/wall-clock schedules. Jobs execute sequentially in configured order. A large job can delay following jobs. Network operations have 30-second connect/auth/banner and 60-second channel timeouts; keepalive is 30 seconds. Failed jobs retry at their configured interval, avoiding tight loops. No exponential backoff or resumable partial byte transfers are implemented. Interrupted files restart from byte zero.

Full SHA256 verification trades extra I/O for confidence. Entire file contents are streamed, but inventory memory is proportional to file count. Tune intervals and settle times for your production volume; maintain UTC clock synchronization on both machines.
