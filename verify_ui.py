"""Acceptance runs on the packaged HAP through the OS launcher and the official UiTest CLI."""
import json, re, time, subprocess
from pathlib import Path
from agent import save,read,require,sha
from native import filehash
from phone import ensure
from device import Device,nodes,pick

def parse_package(text):
    return json.loads(text[text.index('{'):])

def identity(bm,s,build_hash):
    require((bm['name'],bm['versionCode'],bm['versionName'])==(s['bundle'],s['versionCode'],s['versionName']),'wrong installed application/version')
    require(len(bm['hapModuleInfos'])==1 and bm['hapModuleInfos'][0]['moduleName']=='entry','unexpected module')
    require(build_hash and bm['hapModuleInfos'][0]['buildHash']==build_hash,'SDK build hash mismatch')

def deploy(dev,d,b,s):
    pkg=s['bundle']
    f=dev.out
    previous=dev.shell('bm','dump','-n',pkg)
    replace=False
    if previous.startswith(pkg+':'):
        old=parse_package(previous)
        if (d/'installed.json').is_file() and read(d/'installed.json')['hap']==b['hap']:
            identity(old,s,read(d/'artifacts/module.json')['module']['buildHash'])
        else:
            require((d/'parent.json').is_file(),'conflicting installed bundle, refusing to overwrite')
            meta=read(d/'parent.json')
            parent=d.parent/meta['run']
            require(parent.resolve().parent==d.parent and filehash(parent/'contract.json')==meta['contract'],'wrong parent')
            record=read(parent/'installed.json')
            seen=[parse_package(x.read_text(encoding='utf-8')) for x in (parent/'trials').glob('*/bundle.txt')]
            require(record['device']==dev.serial and record['hap']==filehash(parent/'artifacts/entry.hap')
                    and old['name']==pkg and old['versionCode']<s['versionCode']
                    and any(all(prev[k]==old[k] for k in ['name','uid','versionCode','versionName','installTime','updateTime']) for prev in seen),
                    'previous package not the one we installed')
            replace=True
    else:
        require('failed to get information' in previous.lower(),'unknown bundle presence')
    if replace or not previous.startswith(pkg+':'):
        remote='/data/local/tmp/flow'+b['hap'][:16]+'.hap'
        dev.call('file','send',d/'artifacts/entry.hap',remote)
        hashed=dev.shell('sha256sum',remote)
        require(hashed.split()[0]==b['hap'],'transferred HAP mismatch')
        install=dev.shell('bm','install',*(['-r'] if replace else []),'-p',remote)
        require('success' in install.lower() and 'fail' not in install.lower(),'bm install: '+install)
        save(d/'installed.json',dict(hap=b['hap'],device=dev.serial,sha256sum=hashed,receipt=install))
    text=dev.shell('bm','dump','-n',pkg)
    (f/'bundle.txt').write_text(text,encoding='utf-8')
    identity(parse_package(text),s,read(d/'artifacts/module.json')['module']['buildHash'])
    return text

def probe(dev,s,b,raw,trial,d):
    pkg=s['bundle']
    pid=dev.shell('pidof',pkg)
    require(pid.isdigit(),'package not running')
    first=parse_package(raw)
    current=parse_package(dev.shell('bm','dump','-n',pkg))
    save(dev.out/'running-package.json',current)
    require(first['updateTime']==current['updateTime'] and first['uid']==current['uid'],'install changed')
    # SHA-256 of the BM input and the SDK build hash are different domains.
    line=dev.shell('sha256sum','/data/local/tmp/flow'+b['hap'][:16]+'.hap')
    require(line.split()[0]==b['hap'],'BM input hash mismatch')
    from native import inspect_app
    expected=inspect_app(d/'artifacts/release-unsigned.app',s)[1]['module']['buildHash']
    identity(current,s,expected)
    save(dev.out/'runtime.json',dict(trial=trial,pid=int(pid),running=pid.isdigit(),identity=current['name'],
         installed_sdk_build_hash=current['hapModuleInfos'][0]['buildHash'],device=dev.serial,
         installer_sha256sum=line,installer_sha256=line.split()[0],installed_file_sha256=None,
         link='BM install input on device → embedded SDK buildHash → running package / UID / updateTime',
         bm_sha=filehash(dev.out/'running-package.json')))

def step_values(t,step):
    return {k:pick(t,k)['text'] for k in step['see']}

def icon_for(tree,title,owner='',parent=None):
    a=tree['attributes']
    owner=a.get('bundleName') or owner
    if owner=='com.ohos.sceneboard' and a.get('text')==title and parent and parent.get('clickable')=='true':
        yield parent
    for sub in tree['children']:
        yield from icon_for(sub,title,owner,a)

def launch_home(dev,s,folder):
    pkg=s['bundle']
    info=read(folder/'device.json')
    require(info.get('boot_completed') is True,'device still booting')
    width=info['width'];height=info['height']
    dev.shell('power-shell','wakeup')
    time.sleep(.7)
    dev.shell('uitest','uiInput','swipe',width//2,int(.95*height),width//2,int(.21*height),'1800')
    time.sleep(2)
    dev.shell('uitest','uiInput','keyEvent','Home')
    time.sleep(.8)
    t=dev.dump('home')
    for j in range(3):
        icon=list(icon_for(t,s['name']))
        if icon or j==2: break
        dev.shell('uitest','uiInput','swipe',int(.87*width),height//2,int(.13*width),height//2,'1500')
        time.sleep(1)
        t=dev.dump('desk'+str(j))
    if len(icon)==1:
        dev.tap(icon[0])
        method='launcher'
    else:
        result=dev.shell('aa','start','-a','EntryAbility','-b',pkg)
        require('success' in result.lower(),'launch: '+result)
        method='aa-start'
    save(folder/'launch.json',dict(entry='EntryAbility',method=method,package=pkg))
    time.sleep(3)
    return method

def verify(d,task,a,b):
    s=task['spec']; case=task['checks']
    if (d/'verification.json').exists():
        return audit(d,task,b)
    trial='ui-'+str(time.time_ns())
    folder=d/'trials'/trial
    folder.mkdir(parents=True)
    info=ensure(a.studio,a.emulator_home,a.device,d/'phone')
    save(folder/'device.json',info)
    dev=Device(a,folder)
    package=deploy(dev,d,b,s)
    pkg=s['bundle']
    launch_home(dev,s,folder)
    outcomes=[]
    for i,step in enumerate(case['steps']):
        key=step['id']
        if step.get('tap'):
            for n in range(step.get('times',1)):
                dev.tap(pick(t,step['tap']))
                if n+1<step.get('times',1): t=dev.dump(key+'-repeat-'+str(n),pkg)
        t=dev.dump(key,pkg)
        require(any(n.get('bundleName')==pkg for n in nodes(t)),'wrong window')
        if i in (0,2): dev.photo(key)
        vals=step_values(t,step)
        require(vals==step['see'],'UI mismatch '+key+' '+str(vals))
        outcomes.append(dict(id=key,seen=vals))
        if i==2:
            dev.dump('independent',pkg)
    dev.dump('end-window',pkg)
    probe(dev,s,b,package,trial,d)
    save(folder/'outcomes.json',outcomes)
    index={p.name:filehash(p) for p in folder.iterdir() if p.is_file()}
    save(d/'verification.json',dict(trial=trial,files=index,artifact=b['hap'],build=filehash(d/'build.json'),tested=time.time()))
    return audit(d,task,b)

def audit(d,task,b):
    v=read(d/'verification.json')
    require(re.fullmatch(r'ui-\d+',v['trial']),'invalid trial key')
    f=d/'trials'/v['trial']
    require(v['artifact']==b['hap'] and v['build']==filehash(d/'build.json'),'version mismatch')
    require(v['files']=={p.name:filehash(p) for p in f.iterdir() if p.is_file()},'device evidence changed')
    runtime=read(f/'runtime.json')
    require(runtime['running'] and runtime['identity']==task['spec']['bundle'] and runtime['installer_sha256']==b['hap'],'installed HAP mismatch')
    identity(read(f/'running-package.json'),task['spec'],read(d/'artifacts/module.json')['module']['buildHash'])
    require(runtime['trial']==v['trial'] and runtime['bm_sha']==filehash(f/'running-package.json'),'stale runtime receipt')
    require(read(f/'launch.json')['package']==task['spec']['bundle'],'wrong launched package')
    events=[json.loads(l) for l in (f/'trace.jsonl').read_text(encoding='utf-8').splitlines()]
    require(events and all(e['device']==runtime['device'] and e['exit']==0 for e in events),'trace device or exit mismatch')
    moves=[e for e in events if e['args'][:4]==['shell','uitest','uiInput','click'] and 'No Error' in e['output']]
    require(len(moves)==sum(s.get('times',1) for s in task['checks']['steps'] if s.get('tap'))+
            int(read(f/'launch.json')['method']=='launcher'),'missing or unexpected click')
    for step in task['checks']['steps']:
        t=read(f/(step['id']+'.json'))
        require(any(n.get('bundleName')==task['spec']['bundle'] for n in nodes(t)),'wrong window')
        require(step_values(t,step)==step['see'],'UI evidence failed')
    require(len(task['checks']['steps'])>=3,'too few states')
    independent=task['checks']['steps'][2]
    require(step_values(read(f/'independent.json'),independent)==independent['see'],'independent dump mismatch')
    view=read(f/'device.json')
    require(view['device']==runtime['device'] and view['headless'] and view['hw.cpu.arch']=='x86_64','wrong emulator')
    return dict(stage='LOCAL_VERIFIED',trial=v['trial'],states=len(task['checks']['steps']),hap=b['hap'],app=b['app'],production='BLOCKED')
