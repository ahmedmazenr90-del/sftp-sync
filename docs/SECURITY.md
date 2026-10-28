# Security and credential lifecycle

## Trust model

Only local Administrators configure the application. The management executable requires elevation and reads protected ProgramData. There is no browser/API endpoint and no application user/password database. Standard Windows account management controls who can administer the server.

Password and private-key passphrase values are encrypted with machine-scoped Windows DPAPI. Machine scope permits a service identity different from the configuring administrator; it also makes ProgramData ACL protection essential. A local administrator or process with the encrypted blob and machine access may recover secrets. This does not protect against a compromised Windows administrator. Private-key files themselves must have restrictive ACLs and preferably a passphrase. The executable directory is read-only to the service.

Server verification is configurable. New profiles default to `automatic`, which accepts any presented SSH host key, including changed keys, without prompts or a persistent host-key cache. Encryption remains active, but server identity is not authenticated and an impersonating server may receive credentials/files. Existing profiles without a mode keep legacy `pinned` verification.

In `pinned` mode, the exact `SHA256:...` server fingerprint is mandatory. Obtain it from the provider or server administrator through a trusted channel. `ssh-keyscan` on its own discovers a presented key but does not authenticate it. Pinned mode does not silently trust a first connection or replace a changed key. A server key change requires independently verifying the new fingerprint, updating configuration and testing.

Only password and explicit private-key authentication are enabled. Agent and ambient key discovery are disabled. OpenSSH-format keys are preferred. Convert PuTTY `.ppk` keys using PuTTYgen before use. Avoid legacy DSA/SHA1-only servers. The offline build uses a hash-pinned transitive Windows wheel snapshot committed with the repository. Online developer requirements remain direct pins. An SBOM, dependency scanning and executable signing still belong in your controlled release pipeline before broad distribution.

## Key generation and rotation

`Generate-Key.ps1` uses Windows OpenSSH `ssh-keygen` to generate a new Ed25519 key without replacing an old one. It prompts interactively for the passphrase and restricts private-key access to SYSTEM, Administrators and the service SID. Upload **only the public `.pub` file** to the provider account or authorized_keys using its supported administration process.

Rotation procedure:

1. Generate a new key to a new filename; retain the existing working key.
2. Add the new public key remotely while keeping the old public key authorized.
3. Save the new private-key path and encrypted passphrase in the UI. Test the server connection and a copy job.
4. Confirm all jobs using that server succeed, then revoke the old public key remotely.
5. Archive or securely retire the old private key under your policy and set the next review date.

Generic SFTP does **not** provide a universal authorized-key rotation API. This application does not rewrite arbitrary `authorized_keys`, execute remote shell commands or hold a cloud provider's administration token. Provider-specific unattended key rotation requires a separate integration with staged verification and rollback.

SSH user certificates are different from TLS certificates. OpenSSH user certificates may be used by Paramiko when a compatible key/certificate pair is supplied, but this release has no certificate enrollment/renewal service and no certificate-expiry parser. It has not been tested with a certificate authority. SFTP server host keys generally have no embedded expiry to renew; they are verified and rotated under server administration. Do not describe review-date alerts as automatic certificate renewal.

## Filesystem boundaries

Paths are validated, traversal/Windows reserved names rejected, and links/junctions skipped or refused. Workers must own dedicated roots. An administrator or concurrently malicious writer can race filesystem checks; path checks are not a security sandbox. Producers should write outside watched folders and atomically publish completed, immutable files into them. Age checks and repeated hashes cannot eliminate a mutation in the final instant before source deletion. Do not enable move for actively edited files or untrusted concurrent writers.

No application-wide bidirectional merge is provided. Local roots cannot overlap across jobs; separate upload/download folders prevent common feedback loops. Administrators must also avoid aliases, UNC mappings or overlapping remote roots that refer to the same underlying storage. Remote naming/case differences can cause conflicts on Windows.

Audit records are operational evidence, not tamper-proof compliance logs. Administrators can edit the database. Forward events to controlled central storage in a future integration if immutable audit is required. Network-level egress controls should limit the worker to intended SFTP hosts.
