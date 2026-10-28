# Changes

## 0.3.0 — one setup wizard

- Build one offline Inno Setup Setup.exe, using the same installer approach as Advanced MC.
- Automatically install runtime, service, permissions, working folders, shortcuts and uninstaller.
- Add a windowed desktop application and in-app self-test.
- Support repair/upgrade with retained configuration and service account.
- Bundle the installer compiler; remove setup/test/manage/diagnose batch files from the user flow.
- Validate the actual Setup.exe through Windows CI installation, GUI start, repair and uninstall.

## 0.2.0 — offline packaging correction

- Bundle the official Python 3.13.12 x64 full installer and 22 Windows dependency wheels, including all transitive runtime/build/test dependencies.
- Replace the Python-launcher/online-pip build with a hash-checked, local-only build. No system Python or internet is required for the bundled snapshot.
- Build a service/application EXE with a companion runtime folder and a one-file EXE with embedded runtime.
- Require source tests and compiled smoke tests before assembling the deployment ZIP.
- Add diagnostic and self-test batch files, transcript logs and persistent batch error windows.
- Clarify that setup installs compiled files and registers the service; it never compiles source.
- Add UAC elevation and a friendly interactive EXE launch path.
- Make setup verify the runtime bundle, smoke-test it before registration, and remove a partially registered service if installation fails.
- Add target-Windows dependency closure, asset corruption and deployment-layout tests. Preserve upstream wheel license texts in deployment output.
- Update Windows CI to build from committed offline assets and exercise packaged service installation/restart/removal.

Windows compilation and Windows service execution remain pending; the development environment is Linux.
