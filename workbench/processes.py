"""Windows Job Objects for model and local compiler subprocess trees. Device and AGC processes never join."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
import json
import subprocess
import time
from .core import APP, PY, Problem, encode, check, save

class Stopped(Problem):
    pass

class Limits(c.Structure):
    _fields_=[('perProcess',c.c_longlong),('perJob',c.c_longlong),('flags',w.DWORD),
              ('minWorking',c.c_size_t),('maxWorking',c.c_size_t),('active',w.DWORD),
              ('affinity',c.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
class Extended(c.Structure):
    _fields_=[('limits',Limits),('io',c.c_ulonglong*6),('memory',c.c_size_t*4)]
class Accounting(c.Structure):
    _fields_=[('times',c.c_longlong*4),('faults',w.DWORD),('total',w.DWORD),('active',w.DWORD),('terminated',w.DWORD)]
kernel=c.WinDLL('kernel32',use_last_error=True)
def bind(name,result,*args):
    f=getattr(kernel,name)
    f.argtypes=args
    f.restype=result
    return f
create=bind('CreateJobObjectW',w.HANDLE,c.c_void_p,w.LPCWSTR)
configure=bind('SetInformationJobObject',w.BOOL,w.HANDLE,c.c_int,c.c_void_p,w.DWORD)
assign=bind('AssignProcessToJobObject',w.BOOL,w.HANDLE,w.HANDLE)
terminate=bind('TerminateJobObject',w.BOOL,w.HANDLE,w.UINT)
query=bind('QueryInformationJobObject',w.BOOL,w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.POINTER(w.DWORD))
close=bind('CloseHandle',w.BOOL,w.HANDLE)
def win(result):
    if not result:
        raise c.WinError(c.get_last_error())
    return result
def counts(handle):
    a=Accounting()
    win(query(handle,1,c.byref(a),c.sizeof(a),None))
    return a.total,a.active

@contextmanager
def group():
    handle=win(create(None,None))
    try:
        limits=Extended()
        limits.limits.flags=0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win(configure(handle,9,c.byref(limits),c.sizeof(limits)))
        yield handle
    finally:
        close(handle)

@contextmanager
def engine_process(command,cwd,local_build):
    options=dict(cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    if not local_build:
        with subprocess.Popen(command,stdin=subprocess.DEVNULL,**options) as proc:
            yield proc,None
        return
    # The launcher is inert until the service assigns it to a dedicated Windows Job.
    # Only build and lint are eligible. The native run, device and AGC keep their own lifecycle.
    entry="import sys,subprocess; ok=sys.stdin.buffer.read(1)==b'1'; sys.exit(subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW) if ok else 125)"
    with group() as handle:
        with subprocess.Popen([str(PY),'-I','-B','-c',entry,*command],stdin=subprocess.PIPE,**options) as proc:
            try:
                win(assign(handle,int(proc._handle)))
                proc.stdin.write(b'1')
                proc.stdin.close()
                proc.stdin=None
                yield proc,handle
            finally:
                if counts(handle)[1]:win(terminate(handle,1223))
                if proc.poll() is None:
                    if proc.stdin and not proc.stdin.closed:proc.stdin.close()
                    proc.wait(timeout=10)

def isolated(ctx,action,work,timeout=445):
    """Send no input until this invocation is inside its non-inheritable Windows job."""
    ctx.check_stop()
    begin=time.monotonic()
    record={'job':ctx.job['id'],'revision':ctx.row['id'],'action':action,'started':time.time()}
    packet=encode(dict(action=action,**work))
    with group() as handle:
        p=subprocess.Popen([str(PY),'-I','-B','-X','utf8',str(APP),'_local_worker'],
                            cwd=ctx.folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                            close_fds=True,creationflags=subprocess.CREATE_NO_WINDOW)
        record['pid']=p.pid
        try:
            try:
                win(assign(handle,int(p._handle)))
            except Exception:
                p.kill()
                p.wait(5)
                raise Problem('本机无法隔离模型进程，任务未启动。请检查 Windows 作业权限。') from None
            ctx.check_stop()
            sent=False
            launched=False
            while True:
                try:
                    stream,_=p.communicate(input=None if sent else packet,timeout=.24)
                    break
                except subprocess.TimeoutExpired:
                    sent=True
                    total,active=counts(handle)
                    if active>1 and not launched and not (action=='code' and work['document']['spec'].get('increment',{}).get('mode')=='reuse'):
                        launched=True
                        ctx.emit('plan' if action=='design' else 'generate',
                                 '模型已启动，正在生成设计与验收步骤' if action=='design' else '模型已启动，正在生成 ArkTS 源码')
                    ctx.check_stop()
                    if time.monotonic()-begin>timeout:
                        raise Problem('模型超过等待时限，已停止本机进程。需求与上次设计已保留，检查登录或更换模型后再试。')
            ctx.check_stop()
            try:
                response=json.loads(stream)
            except ValueError:
                raise Problem('模型进程没有返回完整结果。请先检查本版的连接和用量。') from None
            if p.returncode or response.get('error'):
                raise Problem(response.get('error') or '本机模型执行失败，已保留原设计。')
            return response
        except Stopped:
            record['cancelled']=True
            raise
        finally:
            record['total'],record['beforeClose']=counts(handle)
            if record['beforeClose']:
                win(terminate(handle,1223))
            p.wait(timeout=8)
            until=time.monotonic()+8
            while counts(handle)[1] and time.monotonic()<until:
                time.sleep(.04)
            record['activeAfter']=counts(handle)[1]
            record['elapsed']=round(time.monotonic()-begin,3)
            record['finished']=time.time()
            save(ctx.folder/('process-'+action+'.json'),record)
            check(not record['activeAfter'],'无法确认本次隔离进程已退出，请先核对任务日志')
