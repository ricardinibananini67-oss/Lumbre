import ctypes as c,threading,time
from ctypes import wintypes as w
lib=c.WinDLL('kernel32',use_last_error=True)
def get(name,restype,*args):
    f=getattr(lib,name)
    f.restype=restype; f.argtypes=args
    return f
create=get('CreateJobObjectW',w.HANDLE,c.c_void_p,w.LPCWSTR)
config=get('SetInformationJobObject',w.BOOL,w.HANDLE,c.c_int,c.c_void_p,w.DWORD)
query=get('QueryInformationJobObject',w.BOOL,w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.c_void_p)
assign=get('AssignProcessToJobObject',w.BOOL,w.HANDLE,w.HANDLE)
close=get('CloseHandle',w.BOOL,w.HANDLE)
terminate=get('TerminateJobObject',w.BOOL,w.HANDLE,w.UINT)
class Basic(c.Structure):
    _fields_=[('times',c.c_longlong*2),('flags',w.DWORD),('min',c.c_size_t),('max',c.c_size_t),('active',w.DWORD),('aff',c.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
class Ext(c.Structure):
    _fields_=[('limits',Basic),('io',c.c_ulonglong*6),('sizes',c.c_size_t*4)]
class Total(c.Structure):
    _fields_=[('times',c.c_longlong*4),('faults',w.DWORD),('count',w.DWORD),('active',w.DWORD),('end',w.DWORD)]
class Group:
    def __init__(self):
        self.h=create(None,None)
        lim=Ext()
        lim.limits.flags=0x2008
        lim.limits.active=22
        if not self.h or not config(self.h,9,c.byref(lim),c.sizeof(lim)):raise c.WinError(c.get_last_error())
        self.stop=threading.Event()
        self.job=None
    def add(self,proc):
        if not assign(self.h,int(proc._handle)):
            proc.terminate()
            raise c.WinError(c.get_last_error())
        self.job=threading.Thread(target=self.watch,daemon=True)
        self.job.start()
    def watch(self):
        start=time.monotonic()
        while not self.stop.wait(.15):
            t=Total()
            if not query(self.h,1,c.byref(t),c.sizeof(t),None) or t.active>19 or t.count>55 or time.monotonic()-start>195:
                print('Límite de prueba',t.active,t.count,flush=True)
                terminate(self.h,3)
                break
    def close(self):
        self.stop.set()
        if self.job:self.job.join(.5)
        close(self.h)
