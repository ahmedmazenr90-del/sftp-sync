# Verified Windows build — 28 October 2026

Code commit: `5604a97b523001f3db6739b44d20020254fa7ba8`.

[Successful Windows workflow](https://github.com/ahmedmazenr90-del/sftp-sync/actions/runs/40683133187)

[Compiled offline deployment artifact](https://github.com/ahmedmazenr90-del/sftp-sync/actions/runs/40683133187/artifacts/12814046216)

GitHub sign-in and repository access are required. Actions artifacts expire under repository retention settings; preserve the downloaded release for deployment.

## Observed results on Windows Server 2022 x64

- Reassembled the bundled Python installer from all three local, hashed parts.
- Installed project-local Python 3.13.12 and all 22 pinned dependency wheels using `--no-index --require-hashes`.
- Validated Windows dependency imports and pip dependency consistency.
- Passed **39 application, SSH/SFTP, transfer recovery and packaging tests**.
- Built the service EXE with companion runtime folder and the single-file portable EXE.
- Both compiled EXEs passed offline self-tests, including Windows service DLL imports and machine DPAPI encryption/decryption.
- Built the deployment ZIP and successfully installed it through `setup.bat`.
- Verified the installed Windows service Running status, restart, installed-application self-test and service removal.
- Uploaded compiled deployment ZIP and build logs as workflow artifacts.

## Corrections made during validation

1. Added Git attributes to keep the hashed lock/seed files LF on Windows. Previously Git's CRLF checkout conversion caused checksum verification to fail.
2. Restricted pytest discovery to this application's `tests/` directory. Previously pytest collected the bundled Python installation's IDLE tests.

## Still required before production

The runner had network access; package installation was constrained to local wheels, but a physically disconnected clean-machine build/install has not been independently tested. The actual cloud provider, production service identity/UNC share, GUI interaction, performance, reboot behavior, prolonged workload and the remaining acceptance checklist still require validation on your server. This CI result does not certify the whole production environment.

## Use the compiled artifact

Download the artifact ZIP and extract it. It contains `SftpSync-Offline-Deploy.zip`; extract that ZIP too. Keep the full extracted folder together.

1. Run `setup.bat`, accept Administrator elevation.
2. Run `test.bat`; expect PASS.
3. Run `manage.bat` to configure the server and jobs.

You do not need to run `build.bat` when using the compiled deployment artifact.
