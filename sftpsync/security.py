"""DPAPI machine protection. ProgramData ACL is part of the security boundary."""
import base64
import os
from pathlib import Path


def data_root():
    return Path(os.environ.get('PROGRAMDATA',str(Path.home()))) / 'SftpSync'


def protect(text):
    import win32crypt
    return base64.b64encode(win32crypt.CryptProtectData(text.encode(), 'SftpSync', None,None,None,4)).decode()


def unprotect(text):
    import win32crypt
    return win32crypt.CryptUnprotectData(base64.b64decode(text),None,None,None,0)[1].decode()
