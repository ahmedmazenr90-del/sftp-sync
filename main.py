import sys


def start_ui():
    import ctypes
    import os
    from pathlib import Path
    if not ctypes.windll.shell32.IsUserAnAdmin():
        import subprocess
        args=sys.argv[1:] if getattr(sys,'frozen',False) else [str(Path(__file__).resolve()),*sys.argv[1:]]
        code=ctypes.windll.shell32.ShellExecuteW(None,'runas',sys.executable,subprocess.list2cmdline(args),None,1)
        if code<=32:
            raise SystemExit('Administrator elevation cancelled. Right-click manage.bat and Run as administrator.')
        return
    # Only the installer provisions the service identity and secure data ACLs.
    from sftpsync.security import data_root
    if not (data_root()/'installed.json').is_file():
        ctypes.windll.user32.MessageBoxW(None,'Run setup.bat first to install the service and protect its configuration.\nUse test.bat to check the runtime without installing.','SFTP Sync - Installation required',0x40)
        return
    from sftpsync.ui import UI
    UI()


def main():
    if '--self-test' in sys.argv:
        from sftpsync.selftest import run
        run()
    elif '--ui' in sys.argv:
        start_ui()
    elif '--console' in sys.argv:
        from sftpsync.core import Store, Engine
        from sftpsync.remote import Remote
        from sftpsync.security import data_root, unprotect
        Engine(Store(data_root()),lambda s,r:Remote(s,r,unprotect)).serve()
    else:
        import servicemanager
        import win32serviceutil
        import pywintypes
        from sftpsync.service import SyncService
        if len(sys.argv)==1:
            servicemanager.Initialize()
            servicemanager.PrepareToHostSingle(SyncService)
            try:
                servicemanager.StartServiceCtrlDispatcher()
            except pywintypes.error as error:
                if error.winerror==1063:  # Launched by a person, not Service Control Manager.
                    start_ui()
                else:
                    raise
        else:
            win32serviceutil.HandleCommandLine(SyncService)


if __name__=='__main__':
    main()
