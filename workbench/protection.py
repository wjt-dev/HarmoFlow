"""Current-user DPAPI for local material records. No service credentials."""
import ctypes as c
from ctypes import wintypes as w
from agent import require

def protect(data,encrypt=True):
    class Blob(c.Structure):
        _fields_=[('size',w.DWORD),('buf',c.c_void_p)]
    f=c.windll.crypt32.CryptProtectData if encrypt else c.windll.crypt32.CryptUnprotectData
    block=c.create_string_buffer(data);src=Blob(len(data),c.addressof(block));dst=Blob()
    require(f(c.byref(src),None,None,None,None,1,c.byref(dst)),'Windows user protection failed')
    try:return c.string_at(dst.buf,dst.size)
    finally:c.windll.kernel32.LocalFree(c.c_void_p(dst.buf))
