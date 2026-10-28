import sys


def main():
    if '--ui' in sys.argv:
        import ctypes
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise SystemExit('Run management as Administrator (protected configuration).')
        from sftpsync.ui import UI
        UI()
    elif '--console' in sys.argv:
        from sftpsync.core import Store, Engine
        from sftpsync.remote import Remote
        from sftpsync.security import data_root, unprotect
        Engine(Store(data_root()),lambda s,r:Remote(s,r,unprotect)).serve()
    else:
        import servicemanager
        import win32serviceutil
        from sftpsync.service import SyncService
        if len(sys.argv)==1:
            servicemanager.Initialize()
            servicemanager.PrepareToHostSingle(SyncService)
            servicemanager.StartServiceCtrlDispatcher()
        else:
            win32serviceutil.HandleCommandLine(SyncService)


if __name__=='__main__':
    main()
