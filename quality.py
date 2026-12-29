"""DevEco CodeLinter, isolated SDK logs. A clean issue list alone is never a pass."""
import json,os,re,time,subprocess,shutil
from pathlib import Path
from agent import save,read,require,sha
from native import tree,filehash,launch,setup

POLICY=['plugin:@performance/recommended','plugin:@typescript-eslint/recommended','plugin:@security/all']
ENTRY='entry/src/main/ets/pages/Index.ets'
def parsed(folder,files):
    engine=(folder/'sdk/codelinter.log').read_text(encoding='utf-8-sig')
    check=(folder/'sdk/arkPerfCheck.log').read_text(encoding='utf-8-sig')
    audit=(folder/'sdk/hpauditor.log').read_text(encoding='utf-8-sig')
    counts=re.findall(r'\[CheckEntry\] File count: (\d+)',check)
    require(len(counts)==1 and int(counts[0])==len(files)>0,'CodeLinter coverage count mismatch: '+str(counts))
    require('skipping ESLint engine' not in engine and 'lint code finished!' in engine,'ESLint did not complete')
    require('[Main] Checking completed.' in check and 'hpauditor completed, exitCode:0' in audit,'missing SDK completion')
    require(all('[ERROR]' not in x for x in (engine,check,audit)),'SDK engine reported errors, see isolated logs')
    require(read(folder/'issues.json')==[],'CodeLinter diagnostics require review')
    require(read(folder/'codelinter.meta.json')['exit']==0,'nonzero CodeLinter exit')
    return {'es_lint_finished':True,'actual_ets_files':int(counts[0]),'issues':0}

def inspect(d):
    src=read(d/'source.json')['files']
    files={k:v for k,v in src.items() if k.startswith('entry/src/main/ets/') and k.endswith('.ets')}
    require(ENTRY in files and files[ENTRY]==filehash(d/'Index.ets'),'entry mismatch')
    return files

def audit_quality(d):
    receipt=read(d/'quality.json')
    require(re.fullmatch(r'q-[0-9]+',receipt['id']),'invalid static attempt')
    dest=d/'quality'/receipt['id']
    require(filehash(d/'source.json')==receipt['source'],'source changed after lint')
    files=inspect(d)
    require(files==receipt['files'] and tree(dest)==receipt['evidence'],'altered lint evidence')
    require(read(dest/'code-linter.json')['ruleSet']==POLICY,'outdated policy')
    cmd=read(dest/'command.json')
    require(cmd['files']==files and cmd['manifest']==receipt['source'],'different lint input manifest')
    stage=Path(cmd['argv'][2]).parents[3]
    report=(dest/'sdk/arkPerfCheck.log').read_text(encoding='utf-8-sig')
    require(stage.name==filehash(d/'contract.json')[:14] and
            json.dumps(str(stage),ensure_ascii=False) in report,'SDK analyzed a different project')
    require(read(dest/'codelinter.meta.json')['sha256']==filehash(dest/'codelinter.log'),'lint output changed')
    require(parsed(dest,files)==receipt['summary'],'not an independent completion record')
    return receipt['summary']

def lint(d,a):
    if (d/'quality.json').is_file(): return audit_quality(d)
    _,env=setup(a)
    w=Path(a.work).resolve()/filehash(d/'contract.json')[:14]
    files=inspect(d)
    src=read(d/'source.json')['files']
    if not w.exists():
        shutil.copytree(d/'project',w,ignore=shutil.ignore_patterns('.git','build','.hvigor','.idea','oh_modules','local.properties'))
    require(tree(w)==src,'staging/project differs before analysis')
    require({x.relative_to(w).as_posix():filehash(x) for x in (w/'entry/src/main/ets').rglob('*.ets')}==files,'unexpected ArkTS inputs')
    ide=Path(a.studio).resolve()
    attempt='q-'+str(time.time_ns())
    dest=d/'quality'/attempt
    sdk=dest/'sdk'; sdk.mkdir(parents=True)
    plugin=ide/'plugins/codelinter'
    # Studio 26 skips the default ESLint config. The SDK group retains all template severities.
    node=ide/'tools/node/node.exe'
    source=read(w/'code-linter.json5')
    require(set(source['ruleSet']).issubset(POLICY),'template rules not fully represented')
    mapped=json.loads(subprocess.check_output([node,'-e',
        "process.stdout.write(JSON.stringify(require(process.argv[1]).configs.all.rules))",
        plugin/'eslintAgent/security_plugin/index.js'],env=env,creationflags=subprocess.CREATE_NO_WINDOW,timeout=20))
    require(source['rules'] and all(mapped.get(k)==v for k,v in source['rules'].items()),'security ruleset changed')
    save(dest/'security-map.json',mapped)
    config=dict(files=['**/*.ets'],ignore=source['ignore'],ruleSet=POLICY,rules={})
    save(dest/'code-linter.json',config)
    args=[node,plugin/'run/index.js',w/'entry/src/main/ets','-c',dest/'code-linter.json',
          '-f','json','-o',dest/'issues.json','-e','error']
    env['logPath']=str(sdk/'codelinter.log')
    env.pop('NODE_OPTIONS',None)
    save(dest/'command.json',dict(argv=list(map(str,args)),manifest=filehash(d/'source.json'),
            files=files,studio_version=read(ide/'sdk/default/sdk-pkg.json')['data']['version'],
            linter_sha256=filehash(plugin/'run/index.js')))
    launch(args,w,env,dest/'codelinter.log',240)
    require(tree(w)==src,'inputs changed while checking')
    summary=parsed(dest,files)
    save(d/'quality.json',dict(id=attempt,files=files,summary=summary,source=filehash(d/'source.json'),
                              evidence=tree(dest),time=time.time()))
    return audit_quality(d)
