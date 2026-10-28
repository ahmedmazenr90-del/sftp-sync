"""Native Python import/version preflight, avoiding cmd/PowerShell -c quoting differences."""
import struct
import sys


def check(mode):
    assert sys.version_info[:3]==(3,13,12), f'Expected Python 3.13.12, got {sys.version}'
    assert struct.calcsize('P')==8, '64-bit Python required'
    import tkinter, sqlite3, ssl
    if mode=='build':
        import paramiko, win32crypt, servicemanager, win32service, win32serviceutil, win32timezone, PyInstaller
    print('Offline '+mode+' runtime OK: '+sys.version)


if __name__=='__main__': check(sys.argv[1])
