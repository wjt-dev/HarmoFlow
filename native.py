"""DevEco build in a clean short Windows path. Only copy back the closed source tree and artifacts."""
from pathlib import Path
import json,subprocess,os,time,shutil,zipfile,re,io,sys
from agent import save,read,require,sha
from phone import ensure

ROOT=Path(sys.argv[0]).resolve().parent if str(sys.argv[0]).lower().endswith('.pyz') else Path(__file__).resolve().parent
def filehash(p):
    return sha(Path(p).read_bytes())

def tree(p):
    ignored={'.git','.hvigor','oh_modules','.idea','build','node_modules','.cxx','.preview','.test'}
    return {x.relative_to(p).as_posix():filehash(x) for x in sorted(p.rglob('*')) if x.is_file()
            and not ignored.intersection(x.relative_to(p).parts) and x.name not in ('local.properties','oh-package-lock.json5')}

def launch(args,cwd,env,log,timeout=180):
    start=time.monotonic()
    p=subprocess.run([str(x) for x in args],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                     creationflags=subprocess.CREATE_NO_WINDOW,timeout=timeout)
    log.parent.mkdir(parents=True,exist_ok=True)
    txt=re.sub(r'\x1b\[[\d;]*m','',p.stdout.decode('utf-8',errors='replace'))
    log.write_text(txt,encoding='utf-8')
    save(log.with_suffix('.meta.json'),{'time':time.time(),'elapsed_s':round(time.monotonic()-start,3),'exit':p.returncode,'sha256':filehash(log)})
    require(p.returncode==0,log.name+' failed: '+txt[-1200:])
    return txt

def setup(a):
    ide=Path(a.studio).resolve()
    cli=Path(os.getenv('HARMOFLOW_CLI',ROOT/'node_modules/@deveco/deveco-cli/dist/cli.js')).resolve()
    require(cli.is_file() and read(cli.parents[1]/'package.json')['version']=='1.3.1-stable','set HARMOFLOW_CLI, @deveco/deveco-cli 1.3.1-stable required')
    require(filehash(cli)=='32b912b695ce96c38bdeae443f2dc363e224fe4f3cb261bee71a0581eacdf9b4','DevEco CLI entry changed')
    env={k:v for k,v in os.environ.items() if not re.search(r'AGC|PASSWORD|AUTH_TOKEN|PRIVATE_KEY|SECRET|API_KEY',k,re.I)}
    env.update(JAVA_HOME=str(ide/'jbr'),OHPM_HOME=str(ide/'tools/ohpm'),DEVECO_SDK_HOME=str(ide/'sdk'),
               DEVECO_STUDIO_HOME=str(ide),HDC_HOME=str(ide/'sdk/default/openharmony/toolchains'))
    env['PATH']=os.pathsep.join([str(ide/x) for x in ['tools/ohpm/bin','tools/hvigor/bin','jbr/bin','sdk/default/openharmony/toolchains']]+[env['PATH']])
    return [shutil.which('node.exe'),str(cli)],env

def edit(path,fn):
    obj=json.loads(re.sub(r',\s*([}\]])',r'\1',path.read_text(encoding='utf-8-sig')))
    fn(obj)
    path.write_bytes((json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode())
    require(read(path)==obj,'metadata mismatch')

def scaffold(d,s,w,cli,env,logs):
    if not w.exists():
        launch([*cli,'create','--project-path',w,'--app-name','FlowApp','--bundle-name',s['bundle'],'--api-level','26'],w.parent,env,logs/'create.log')
    require(read(w/'AppScope/app.json5')['app']['bundleName']==s['bundle'],'wrong scaffold')
    edit(w/'AppScope/app.json5',lambda o:o['app'].update(versionCode=s['versionCode'],versionName=s['versionName'],vendor='HarmoFlow',icon='$media:flowmark'))
    m=w/'entry/src/main'
    for base in (w/'AppScope',m):
        edit(base/'resources/base/element/string.json',lambda o:[x.update(value=s['name']) for x in o['string']])
    def conf(o):
        require('requestPermissions' not in o['module'],'permissions require review')
        o['module'].pop('extensionAbilities',None)
        o['module']['generateBuildHash']=True
        o['module']['abilities'][0].update(icon='$media:flowmark',startWindowIcon='$media:flowmark')
    edit(m/'module.json5',conf)
    edit(w/'oh-package.json5',lambda o:o.update(description=s['name'],devDependencies={}))
    edit(w/'entry/oh-package.json5',lambda o:o.update(description=s['name'],version=s['versionName']))
    edit(w/'build-profile.json5',lambda o:o['app']['products'][0].pop('signingConfig',None))
    target=m/'ets/pages/Index.ets'
    shutil.copyfile(d/'Index.ets',target)
    from workbench.core import asset
    (w/'AppScope/resources/base/media/flowmark.svg').write_bytes(asset('ui/dist/symbol.svg'))
    require(filehash(target)==read(d/'generation.json')['source'],'wrong entry source')
    repo=d/'project'
    shutil.copytree(w,repo)
    def git(*args):
        return subprocess.check_output(['git','-c','core.autocrlf=false','-c','user.name=HarmoFlow','-c','user.email=local@harmoflow.invalid',
                '-c','commit.gpgsign=false',*args],cwd=repo,env=env,stderr=subprocess.STDOUT).decode().strip()
    git('init','-b','main'); git('add','-A'); git('commit','-m','Freeze generated ArkTS project')
    save(d/'source.json',dict(commit=git('rev-parse','HEAD'),files=tree(repo),contract=filehash(d/'contract.json')))
    require(tree(repo)==tree(w),'source snapshot mismatch')

def inspect_app(app,s):
    with zipfile.ZipFile(app) as f:
        require(f.testzip() is None and len(f.namelist())==len(set(f.namelist())),'corrupt or duplicate entries')
        names=[x for x in f.namelist() if x.endswith('.hap')]
        require(len(names)==1,'single HAP required')
        hap=f.read(names[0])
    with zipfile.ZipFile(io.BytesIO(hap)) as z:
        mod=json.loads(z.read('module.json'))
        require('ets/modules.abc' in z.namelist() and len(z.read('ets/modules.abc'))>500,'missing Ark bytecode')
        require(not mod['module'].get('requestPermissions') and mod['module']['name']=='entry','unexpected permissions or module')
        for k,v in {'bundleName':s['bundle'],'versionCode':s['versionCode'],'versionName':s['versionName']}.items():
            require(mod['app'][k]==v,'embedded '+k+' mismatch')
        require(not mod['app'].get('debug',False),'debug artifact')
        return hap,mod

def build(d,task,a):
    s=task['spec']
    cli,env=setup(a)
    w=Path(a.work).resolve()/filehash(d/'contract.json')[:14]
    w.parent.mkdir(parents=True,exist_ok=True)
    logs=d/'logs'/str(time.time_ns())
    logs.mkdir(parents=True)
    if not (d/'source.json').exists():
        require(not w.exists(),'staging path already exists')
        scaffold(d,s,w,cli,env,logs)
    manifest=read(d/'source.json')
    require(manifest['files']==tree(d/'project')==tree(w),'source differs from snapshot')
    ide=Path(a.studio).resolve()
    # The pinned CLI adds a daemon sync and parallel workers even for a dependency-free project.
    args=[ide/'tools/node/node.exe',ide/'tools/hvigor/bin/hvigorw.js','--mode','project',
          '-p','product=default','-p','buildMode=release','assembleApp','--no-daemon']
    save(logs/'command.json',dict(args=list(map(str,args)),source=filehash(d/'source.json')))
    txt=launch(args,w,env,logs/'build.log',600)
    files=list((w/'build/outputs').rglob('*.app'))
    require(len(files)==1 and 'BUILD SUCCESSFUL' in txt.upper(),'no unique release APP or no build completion')
    hap,meta=inspect_app(files[0],s)
    require(tree(w)==manifest['files'],'source changed during build')
    out=d/'artifacts';out.mkdir(exist_ok=True)
    app=out/'release-unsigned.app'
    shutil.copyfile(files[0],app)
    (out/'entry.hap').write_bytes(hap)
    save(out/'module.json',meta)
    result=dict(app=filehash(app),hap=sha(hap),commit=manifest['commit'],source=filehash(d/'source.json'),contract=filehash(d/'contract.json'),
                mode='release',signing='UNSIGNED',log=str(logs.relative_to(d)),build_log=filehash(logs/'build.log'),time=time.time())
    save(d/'build.json',result)
    return result

def check(d,task):
    b=read(d/'build.json')
    require(b['contract']==filehash(d/'contract.json') and b['source']==filehash(d/'source.json'),'inputs changed')
    src=read(d/'source.json')
    require(src['files']==tree(d/'project') and src['commit']==b['commit'] and src['contract']==b['contract'],'project changed')
    app=d/'artifacts/release-unsigned.app'
    require(filehash(app)==b['app'],'wrong APP / HAP')
    contents,meta=inspect_app(app,task['spec'])
    require(sha(contents)==b['hap']==filehash(d/'artifacts/entry.hap') and meta==read(d/'artifacts/module.json'),'wrong APP / HAP')
    require(meta['app']['buildMode']=='release' and meta['app']['debug'] is False and b['mode']=='release','not release mode')
    require(read(d/'generation.json')==dict(contract=b['contract'],source=filehash(d/'Index.ets'))
            and src['files']['entry/src/main/ets/pages/Index.ets']==filehash(d/'Index.ets'),'generated source differs')
    require(re.fullmatch(r'logs[\\/]\d+',b['log']),'invalid build log path')
    require(filehash(d/b['log']/'build.log')==b['build_log'],'build log changed')
    meta=read(d/b['log']/'build.meta.json')
    require(meta.get('exit')==0 and meta['sha256']==b['build_log'],'incomplete build receipt')
    return b

def execute(d,task,a):
    b=check(d,task) if (d/'build.json').exists() else build(d,task,a)
    if a.stage=='build': return b
    if a.stage in ('run','lint'):
        from quality import lint
        result=lint(d,a)
        if a.stage=='lint': return result
    from verify_ui import verify
    from flow import mutex
    if (d/'verification.json').exists():
        state=verify(d,task,a,b)
    else:
        with mutex('FlowPhone'):
            state=verify(d,task,a,b)
    if a.stage=='verify':
        return dict(state,stage='DEVICE_ONLY')
    return dict(state,quality=result,record_source='archived' if a.archived else 'new')
