# Offline Setup.exe build and installation

The normal user flow is **Setup.exe → wizard → SFTP Sync desktop shortcut**. Testing is built into the installation and the app's **Run self-test** button. Only developers use `build.bat`.

## Included build tools

- Official Python 3.13.12 x64 installer, distributed as three hashed parts and reassembled locally.
- All 22 Windows runtime/compiler/test wheels, pinned with SHA256 hashes and installed with `--no-index --require-hashes`.
- Official Inno Setup 6.7.3 installer, initialized into `runtime\inno` for local compilation.

Every binary is included in the repository and covered by `runtime\manifest.json`. No tool or dependency download occurs during the build. Inno Setup follows the same installer technology used by Advanced MC.

## Legacy Windows compatibility gate

Installer minimum OS: Windows Server 2012 R2 (NT 6.3). The build invokes `tools/check_legacy_windows.py` to reject compiled EXE, DLL, or PYD files whose PE headers declare an OS/subsystem minimum above 6.3. The check cannot detect missing Windows APIs or unsupported native library behavior. CI on Windows Server 2022 does not prove legacy runtime compatibility; acceptance-test on a disposable Server 2012 R2 VM before installation on a production server.

## Build stages

1. Verify/reassemble assets and initialize local Python.
2. Validate runtime, Windows and crypto imports.
3. Run application/SSH/packaging tests in a private `logs\build-work-<id>` directory.
4. Compile the windowed desktop app and console Windows service with one shared runtime folder.
5. Self-test the compiled runtime.
6. Stage binaries, internal service hooks, documentation and licenses.
7. Run bundled Inno Setup to create `release\Setup.exe` and `Setup.sha256`.

The user's installer contains no development Python installer, compiler or wheelhouse. The application runtime travels inside Setup.exe and is installed under Program Files. Internal PowerShell hooks are installer implementation details, not steps users need to run.

## Troubleshooting

| Problem | Action |
|---|---|
| Build checksum failure | Use a complete, unmodified checkout/download. Keep `.gitattributes` and all runtime parts. |
| Test WinError 5 under `pytest-of-...` | Update the repository. The current build uses private TEMP/TMP and explicit pytest base paths. No profile ACL change is needed. |
| Python initialization fails | Read `logs\python-install.log`; extract to a writable local folder and honor any requested restart. |
| Inno compiler initialization fails | Read `logs\inno-bootstrap.log`. The bundled installer must be present and match its manifest hash. |
| Setup cannot stop/configure the service | Close the UI, read the setup log and `%TEMP%\SftpSync-install-error.log`, then rerun Setup.exe to repair. |
| Custom transfer folder access denied | Grant the service identity rights to that folder; default ProgramData transfer folders are already provisioned. UNC requires domain/share permissions. |
| No internet on the target | Installation and local self-test are offline; a remote cloud connection test needs network access to that server. |

Do not send private keys, passwords or state.db when sharing logs. Preserve upstream licenses when redistributing the build tools or application.
