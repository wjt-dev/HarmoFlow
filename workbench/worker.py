"""A single local executor. Persistent queue + actual engine receipts, no synthetic stages."""
import json
from pathlib import Path
import re
import subprocess
import threading
import time
from .core import (ROOT, NATIVE, Problem, PY, binding, check, check_engines, connection, design,
                   digest, encode, location, model, mutex, now, projection, read, save, seal, validate_design)
from . import recovery
import os
from .core import unseal
from .processes import Stopped, isolated, engine_process, win, terminate
from .store import event, one, row_for

class CodexPlanner:
    name='version-pinned'
    def plan(self,ctx):
        return isolated(ctx,'design',dict(document=ctx.doc))['doc']

class HarmonyRunner:
    name='harmoflow-arkui'
    def __init__(self,isolated_key=None):
        self.target=[]
        if isolated_key:
            check(re.fullmatch('[a-f0-9]{18}',isolated_key),'隔离工作区标识异常')
            # Each non-default workspace has a separate emulator disk. The engine checks
            # that the listening process owns that exact directory before installation.
            self.target=['--device',recovery.target_for(isolated_key),
                         '--emulator-home',str(Path(os.environ['LOCALAPPDATA'])/'HarmoFlow-Local'/'workspaces'/isolated_key/'devices')]
    def build(self,ctx):
        row=ctx.row
        spec=ctx.doc['spec']
        check(binding(ctx.doc)==ctx.job['design_hash']==row['approved']==row['design_hash'],
              '任务与确认的设计不匹配')
        validate_design(ctx.doc)
        d=ctx.run
        ctx.emit('prepare','核对设计、版本、父包与执行环境')
        d.mkdir(exist_ok=True,parents=True)
        def fixed(name,data):
            p=d/name
            if not p.exists():
                save(p,data)
            check(read(p)==data,'已有输入与本次冻结版本不同')
        fixed('spec.json',spec)
        fixed('checks.json',ctx.doc['checks'])
        with ctx.db() as db:
            parent=row['parent']
            while parent:
                prev=row_for(db,parent)
                if prev['info']:
                    old=location(prev['run'])
                    previous=json.loads(prev['doc'])
                    check(previous['spec']['bundle']==spec['bundle'] and prev['code']<spec['versionCode'],
                          '父版本与当前包不符')
                    before=projection(old,previous)
                    check(before['localDigest']==json.loads(prev['info'])['localDigest'],'父版本源码已变化')
                    fixed('parent.json',dict(run=old.name,source=digest((old/'Index.ets').read_bytes()),
                          contract=digest((old/'contract.json').read_bytes()),reason='confirmed design revision'))
                    break
                parent=prev['parent']
        if (d/'contract.json').is_file():
            check(binding(read(d/'contract.json'))==row['approved'],'已有工程来自其他设计')
        if not recovery.valid_generation(d,row['approved']):
            ctx.check_stop()
            with ctx.db() as db:
                source=recovery.reusable(db,row)
            if source is None:
                keep=spec.get('increment',{}).get('mode')=='reuse'
                ctx.emit('generate','核对上版源码与受保护的系统能力' if keep else '准备生成原生 ArkTS')
                source=isolated(ctx,'code',dict(document=ctx.doc))['source']
            ctx.check_stop()
            with mutex(str(d.resolve())):
                if not (d/'contract.json').exists():
                    save(d/'contract.json',dict(ctx.doc,created=time.time()))
                check(not (d/'Index.ets').exists(),'已有源码尚未核对，请保留本次记录。')
                (d/'Index.ets').write_bytes(source.encode())
                save(d/'generation.json',dict(contract=digest((d/'contract.json').read_bytes()),source=digest((d/'Index.ets').read_bytes())))
            ctx.emit('source','ArkTS 源码已就绪，正在检查工程输入')
        else:
            ctx.emit('source','复用已核对的本版源码，未再次调用编码模型')
        args=['--run',str(d),'--spec',str(d/'spec.json'),'--checks',str(d/'checks.json')]
        check(recovery.valid_generation(d,row['approved']),'生成文件与已确认的设计不符。')
        if not (d/'build.json').exists():
            ctx.emit('compile','DevEco 正在创建工程并构建 Release，停止将等本阶段完成')
            ctx.invoke(NATIVE,['build',*args],timeout=960,progress=True)
        if not (d/'quality.json').exists():
            ctx.emit('lint','正在执行 DevEco 静态检查，停止将等本阶段完成')
            ctx.invoke(NATIVE,['lint',*args],timeout=360)
        ctx.emit('device','正在核对安装与运行，进入设备阶段后不能强行中断')
        result=ctx.invoke(NATIVE,['run',*args,*self.target],progress=True,timeout=1200)
        check(result['state']=='LOCAL_VERIFIED','原生构建或模拟器验收未通过')
        ctx.emit('audit','独立核对实际安装包、运行界面和静态检查记录')
        info=projection(d,ctx.doc)
        check(info['localDigest']==result['local_digest'] and result['hap']==info['identity']['hapSHA256'],
              '引擎结果与工程文件不一致')
        return '原生运行与验收通过，尚未获得独立发布封存',dict(info=info,origin=result['provenance'])

class Context:
    def __init__(self,worker,row,job):
        self.worker=worker
        self.row=row
        self.job=job
        self.run=location(row['run'])
        self.doc=json.loads(row['doc'])
        self.folder=worker.dbfile.parent/'jobs'/job['id']
        self.folder.mkdir(parents=True,exist_ok=False)
        self.seen=set()
        self.baseline_trials={p.name for p in (self.run/'trials').glob('ui-*')}
        for f in ('generation.json','source.json','build.json','quality.json','installed.json'):
            if (self.run/f).exists():self.seen.add(f)
        self.began=time.time()

    def db(self,write=False):
        return connection(self.worker.dbfile,write)

    def check_stop(self):
        with self.db() as db:
            if one(db,'select 1 from stops where job=?',self.job['id']):
                raise Stopped('本机任务已停止。原需求、上次有效设计及已完成阶段均已保留。')

    def emit(self,phase,message):
        with self.db(True) as db:
            if one(db,'select 1 from stops where job=?',self.job['id']):
                raise Stopped('本机任务已停止。原需求、上次有效设计及已完成阶段均已保留。')
            event(db,self.row['id'],phase,message,self.job['id'])
        self.worker.notify()

    def progress(self):
        stages=[('source.json','compile','工程源码已冻结，Hvigor 正在构建 Release'),
                ('installed.json','verify','已核对安装输入，正在验收原生界面')]
        for file,phase,message in stages:
            if file not in self.seen and (self.run/file).exists():
                self.seen.add(file)
                self.emit(phase,message)
        trials=self.run/'trials'
        if trials.is_dir():
            folder=max((p for p in trials.glob('ui-*') if p.name not in self.baseline_trials),key=lambda p:p.name,default=None)
            if folder:
                steps=self.doc['checks']['steps']
                for i,s in enumerate(steps):
                    f=folder/(s['id']+'.json')
                    if f not in self.seen and f.is_file():
                        self.seen.add(f)
                        self.emit('verify',f'收到控件树 {i+1}/{len(steps)} · '+s['id'])

    def invoke(self,engine,args,*,timeout=900,progress=False):
        check_engines()
        command=[str(PY),'-I','-B','-X','utf8',str(engine),'native',*args]
        start=time.monotonic()
        if engine==NATIVE:self.check_stop()
        local_build=engine==NATIVE and args[0] in ('build','lint')
        with engine_process(command,ROOT,local_build) as (p,group):
            while True:
                try:
                    out,err=p.communicate(timeout=.6)
                    break
                except subprocess.TimeoutExpired:
                    if progress:
                        try:self.progress()
                        except Stopped:progress=False
                    if time.monotonic()-start>timeout:
                        if group:win(terminate(group,1460))
                        else:p.kill()
                        p.communicate()
                        raise Problem('引擎等待超时，已停止调度。请核对原始记录，禁止直接重发。')
            if progress:
                self.progress()
            try:
                response=json.loads(out)
            except (ValueError,UnicodeError):
                response={}
            record=dict(engine=engine.name,engineSHA256=digest(engine.read_bytes()),pid=p.pid,isolatedLauncher=local_build,exit=p.returncode,
                        response=response,stdoutSHA256=digest(out),stderrSHA256=digest(err),
                        elapsed=round(time.monotonic()-start,3),revision=self.row['id'],job=self.job['id'])
            target='engine-'+args[0]+'.dpapi' if engine==NATIVE and args[0] in ('build','lint') else 'engine.dpapi'
            (self.folder/target).write_bytes(seal(record))
            if engine==NATIVE:self.check_stop()
            if p.returncode or not response:
                reason=str(response.get('error') or response.get('reason') or response.get('stage') or 'ENGINE_FAILED')
                if self.job['kind']=='submit':
                    raise Problem('提交未获确定回执，禁止重发。请先只读回查。')
                if reason.startswith('UI mismatch'):
                    raise Problem('模拟器控件文字与独立预期不符。保留控件树和旧版记录，请检查设计与实现。')
                if reason.startswith('build.log failed'):
                    raise Problem('Hvigor 构建失败。已保留构建日志，请检查 ArkTS 编译错误。')
                if reason.startswith('Codex failed'):
                    raise Problem('编码模型调用失败。请检查本机 Codex 登录、配额与模型可用性。')
                generic=reason if re.fullmatch(r'[A-Za-z0-9 ._()/-]{1,104}',reason) else 'ENGINE_FAILED'
                raise Problem('执行引擎已阻止该操作 · '+generic)
            return response

    def run_job(self):
        kind=self.job['kind']
        if kind=='design':
            self.emit('plan','正在分析自然语言需求，设计 ArkUI 控件和独立验收步骤')
            self.doc=unseal(self.job['payload']).get('proposed',self.doc)
            self.doc=self.worker.planner.plan(self)
            self.emit('contract','已收到模型输出，正在核对控件与状态变化')
            validate_design(self.doc)
            return '已生成 '+str(len(self.doc['checks']['steps']))+' 步验收设计，等待确认',dict(design=self.doc)
        if kind=='build':
            return self.worker.runner.build(self)
        if kind=='audit':
            self.emit('archive','只读核对已有签名、源码和运行证据，不启动模拟器')
            info=projection(self.run,self.doc,self.row['state']=='ARCHIVED')
            check(info['localDigest']==json.loads(self.row['info'])['localDigest'],'封存候选与当前文件不符')
            return '已有本地验收链一致 · '+str(info['states'])+' 个实测状态',dict(localDigest=info['localDigest'])
        raise Problem('此任务不在本地版开放范围内。')

    def costs(self):
        items=[]
        for role,path in [('planner',self.folder/'planner'),('writer',self.folder/'writer')]:
            p=path/'usage.json'
            if not p.is_file() or p.stat().st_mtime<self.began-0.1:
                continue
            try:
                raw=read(p)
                items.append(dict(role=role,model=raw['requested_model'],provider=raw.get('provider','codex'),
                                  actualModel=raw.get('actual_model'),source=raw.get('source','cli'),binding=raw.get('binding_sha256'),duration=raw['elapsed_s'],exit=raw['exit'],
                                  usage=raw.get('usage'),cost=raw.get('cost'),toolCalls=len(raw['tool_calls'])))
            except (KeyError,ValueError,OSError):
                continue
        return items

class Worker:
    def __init__(self,dbfile,planner=None,runner=None):
        self.dbfile=dbfile
        self.planner=planner or CodexPlanner()
        self.runner=runner or HarmonyRunner()
        self.wakeup=threading.Event()
        self.changed=threading.Condition()
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.loop,daemon=True,name='hf-dispatch')

    def notify(self):
        with self.changed:
            self.changed.notify_all()

    def kick(self):
        self.wakeup.set()
        self.notify()

    def claim(self):
        with connection(self.dbfile,True) as db:
            job=one(db,"select * from jobs where state='queued' order by rowid limit 1")
            if not job:
                return None
            db.execute("update jobs set state='running' where id=?",(job['id'],))
            event(db,job['revision'],'started','工作线程已接收任务',job['id'])
            return row_for(db,job['revision']),job

    def execute(self,row,job):
        begin=time.monotonic()
        ctx=None
        result={}
        failure=None
        try:
            ctx=Context(self,row,job)
            with mutex('HarmoFlow-Studio-'+row['run']):
                message,result=ctx.run_job()
            error=None
        except Exception as exc:
            failure=exc
            if isinstance(exc,Problem):
                error=str(exc)
            elif job['kind']=='design':
                error='生成设计失败，已保留模型调用记录。请检查模型、登录状态或需求是否限于单页离线应用。'
            else:
                error='未通过独立校验 · '+type(exc).__name__+'。已保留记录，未宣告成功。'
            message=error
            if ctx:
                try:
                    (ctx.folder/'failure.dpapi').write_bytes(seal(dict(error=str(exc)[:2400],kind=type(exc).__name__)))
                except OSError:
                    pass
        elapsed=round(time.monotonic()-begin,3)
        with connection(self.dbfile,True) as db:
            if one(db,'select 1 from stops where job=?',job['id']) and (failure is None or isinstance(failure,Stopped)):
                state='cancelled'
                message='已停止本机任务。需求和已有结果已保留，可继续编辑或重试。'
                db.execute("update jobs set state='cancelled',duration=?,cost=?,error=null where id=?",
                           (elapsed,encode(ctx.costs() if ctx else []),job['id']))
                event(db,row['id'],state,message,job['id'])
                return
            if failure is None:
                if 'design' in result:
                    doc=result.pop('design')
                    h=binding(doc)
                    db.execute('delete from briefs where revision=?',(row['id'],))
                    db.execute("update revisions set doc=?,design_hash=?,state='DESIGNED' where id=?",(encode(doc),h,row['id']))
                    db.execute('update jobs set design_hash=? where id=?',(h,job['id']))
                    result['designHash']=h
                if 'info' in result:
                    info=result.pop('info')
                    db.execute("update revisions set info=?,state='VERIFIED' where id=?",(encode(info),row['id']))
                    result.update(localDigest=info['localDigest'],hap=info['identity']['hapSHA256'])
            state='failed' if error else 'succeeded'
            db.execute('update jobs set state=?,outcome=?,cost=?,duration=?,error=? where id=?',
                       (state,encode(result),encode(ctx.costs() if ctx else []),elapsed,error,job['id']))
            event(db,row['id'],state,message,job['id'])
        self.notify()

    def loop(self):
        while not self.stop.is_set():
            self.wakeup.clear()
            selected=self.claim()
            if not selected:
                self.wakeup.wait(15)
                continue
            self.notify()
            try:
                self.execute(*selected)
                self.notify()
            except Exception as exc:
                row,job=selected
                error='结果保存异常，禁止自动重发。请复核本机回执。'
                with connection(self.dbfile,True) as db:
                    db.execute("update jobs set state='interrupted',error=? where id=?",(error,job['id']))
                    event(db,row['id'],'interrupted',error+' '+type(exc).__name__,job['id'])
                self.notify()
