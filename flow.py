"""HarmoFlow | Windows 11 • offline ArkUI phone apps."""
from agent import generate, design, read, save, sha, require
from pathlib import Path
import argparse, json, time, re, sys, os, shutil,contextlib,tempfile

BASE=Path(__file__).resolve().parent
@contextlib.contextmanager
def mutex(name):
    import msvcrt
    f=Path(tempfile.gettempdir())/('harmoflow-'+sha(name.lower().encode())[:20]+'.lck')
    with f.open('a+b') as h:
        if not h.tell():h.write(b'0');h.flush()
        h.seek(0)
        try: msvcrt.locking(h.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as ex: raise ValueError('resource busy; no duplicate operation started') from ex
        try: yield
        finally:
            h.seek(0);msvcrt.locking(h.fileno(),msvcrt.LK_UNLCK,1)

def digest(path):
    return sha(Path(path).read_bytes())

def contract(spec,checks):
    require(re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,}',spec['bundle']) and len(spec['bundle'])<=90,'invalid bundle')
    require(0<len(spec['name'])<=30 and len(spec['request'].strip())>5,'missing title or requirement')
    require(0<spec['versionCode']<2**31 and re.fullmatch(r'\d+\.\d+\.\d+',spec['versionName']),'invalid version')
    steps=checks['steps']
    require(3<=len(steps)<=24 and not steps[0].get('tap') and checks['title']==spec['name'],'invalid acceptance case')
    reserved={'independent','home','launch','runtime','device','outcomes','desk0','desk1','bundle','trace','end_window','con','nul','aux','prn'}
    require(len(set(s['id'].lower() for s in steps))==len(steps),'duplicate step ids')
    for i,s in enumerate(steps):
        require(s['id'].lower() not in reserved and not re.fullmatch(r'(?i)(com|lpt)[0-9]',s['id']),'reserved evidence name')
        require(re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,30}',s['id']) and (i==0 or s['tap']) and s['see'] and 1<=s.get('times',1)<=20,'invalid step')
        require(all(isinstance(v,str) and v for v in s['see'].values()),'empty expected text')
    require(any(l['see'][k]!=r['see'][k] for l,r in zip(steps,steps[1:]) for k in l['see'].keys() & r['see'].keys()),'no observed state change on the same node')

def intake(a,d):
    d.mkdir(parents=True,exist_ok=True)
    if (d/'contract.json').is_file():
        old=read(d/'contract.json')
        if a.spec:
            require(read(a.spec)==old['spec'] and read(a.checks)==old['checks'],'spec changed, use a new run')
        elif a.name or a.request:
            require((a.name,a.request)==(old['spec']['name'],old['spec']['request']),'requirements changed')
        if a.bundle: require(old['spec']['bundle']==a.bundle,'bundle changed')
        if a.derive:
            require(old['spec']['versionCode']==a.version_code and read(d/'parent.json')['contract']==digest(Path(a.derive)/'contract.json'),'different parent')
        return old
    if a.derive:
        src=Path(a.derive).resolve()
        require(src.parent==d.parent and src!=d,'parent must be a sibling candidate')
        parent=read(src/'contract.json')
        spec=dict(parent['spec']); checks=parent['checks']
        require(a.version_code and a.version_code>spec['versionCode'],'increment version code')
        spec['versionCode']=a.version_code
    elif a.spec:
        spec=read(a.spec); checks=read(a.checks)
    else:
        require(a.name and a.request,'--name and --request or --spec and --checks required')
        ui,checks=design(a.name,a.request,d/'planner',a.model)
        spec=dict(name=a.name,request=a.request,interface=ui,bundle=a.bundle or 'com.harmoflow.app'+sha(a.name.encode())[:10],
                  versionCode=1000001,versionName='1.0.0')
    contract(spec,checks)
    obj=dict(spec=spec,checks=checks,created=time.time(),model=a.model)
    save(d/'contract.json',obj)
    if a.derive:
        old=read(src/'generation.json')
        require(old['contract']==digest(src/'contract.json') and old['source']==digest(src/'Index.ets'),'parent changed')
        shutil.copyfile(src/'Index.ets',d/'Index.ets')
        save(d/'generation.json',dict(contract=digest(d/'contract.json'),source=digest(d/'Index.ets')))
        save(d/'parent.json',dict(run=src.name,source=old['source'],contract=old['contract'],reason='repackage unchanged ArkTS with new version'))
    return obj

def run(a):
    d=Path(a.run).resolve()
    a.archived=(d/'verification.json').is_file()
    if a.dry_run:
        if a.spec: contract(read(a.spec),read(a.checks))
        return {'dry_run':True,'run':str(d),'stage':a.stage,'writes':False}
    if a.stage in ('verify','lint'):require((d/'build.json').exists(),'build receipt required before a scoped check')
    task=intake(a,d)
    contract(task['spec'],task['checks'])
    if not (d/'Index.ets').exists():
        require(not (d/'writer'/'usage.json').exists(),'inspect previous generation before starting another candidate')
        require(task['model']!='default','set --model to a model you can access')
        code=generate(task['spec'],d/'writer',task['model'])
        (d/'Index.ets').write_bytes(code.encode())
        save(d/'generation.json',dict(contract=digest(d/'contract.json'),source=digest(d/'Index.ets')))
    lock=read(d/'generation.json')
    require(lock==dict(contract=digest(d/'contract.json'),source=digest(d/'Index.ets')),'candidate changed')
    if a.stage=='generate':
        return {'stage':'GENERATED',**lock}
    from native import execute
    result=execute(d,task,a)
    if a.stage=='run':
        from release_guard import local
        merged=local(d)
        return dict(result,state=result['stage'],reviewed_states=result['states'],
               independent_receipts=merged['independent'],local_digest=merged['local_digest'],
               provenance='REUSED_VERIFIED_DEVICE_EVIDENCE' if a.archived else 'NEW_DEVICE_RUN',
               can_submit=False)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['generate','build','lint','verify','run'])
    p.add_argument('--run')
    p.add_argument('--spec');p.add_argument('--checks')
    p.add_argument('--derive');p.add_argument('--version-code',type=int)
    p.add_argument('--name');p.add_argument('--request');p.add_argument('--bundle')
    p.add_argument('--model',default=os.getenv('HARMOFLOW_MODEL','default'))
    p.add_argument('--dry-run',action='store_true')
    p.add_argument('--device',default='127.0.0.1:15561')
    data=Path(os.environ['LOCALAPPDATA'])/'HarmoFlow-Local'
    p.add_argument('--studio',default=os.getenv('DEVECO_STUDIO_HOME',''))
    p.add_argument('--emulator-home',default=str(data/'devices'))
    p.add_argument('--work',default=str(data/'staging'))
    try:
        args=p.parse_args()
        if not args.run and args.name and args.request:
            args.run=str(Path('runs')/('idea-'+sha((args.name+'\n'+args.request).encode())[:12]))
        require(args.run,'specify --run or supply --name and --request')
        if args.dry_run:
            result=run(args)
        else:
            with mutex(str(Path(args.run).resolve())):
                result=run(args)
        print(json.dumps(result,ensure_ascii=False))
    except Exception as e:
        detail=dict(status='BLOCKED',error=str(e) if isinstance(e,ValueError) else type(e).__name__,kind=type(e).__name__,can_submit=False)
        if 'args' in locals() and args.run and not args.dry_run and Path(args.run).is_dir():
            save(Path(args.run)/'failures'/f'{time.time_ns()}.json',detail)
        print(json.dumps(detail,ensure_ascii=False))
        sys.exit(1)
if __name__=='__main__':
    main()
