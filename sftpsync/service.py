import threading
import servicemanager
import win32event
import win32service
import win32serviceutil
from .core import Engine, Store
from .remote import Remote
from .security import data_root, unprotect


class SyncService(win32serviceutil.ServiceFramework):
    _svc_name_ = 'SftpSync'
    _svc_display_name_ = 'SFTP Sync Service'
    _svc_description_ = 'Verified SFTP transfers with durable recovery and local audit history.'
    def __init__(self,args):
        super().__init__(args)
        self.stop = threading.Event()
    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING,waitHint=90000)
        self.stop.set()
    def SvcDoRun(self):
        servicemanager.LogInfoMsg('SftpSync starting')
        engine = Engine(Store(data_root()),lambda s,r:Remote(s,r,unprotect),self.stop)
        engine.serve()
