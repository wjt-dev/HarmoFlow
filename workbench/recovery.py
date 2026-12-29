"""Keep incomplete attempt directories. Never reinstall when the previous installation outcome is unknown."""
import json
import time
from pathlib import Path
from .core import ROOT, Problem, binding, check, digest, location, new_id, read, mutex
from .store import one, row_for
from native import check as verify_build

def valid_generation(d,approved):
    if not (d/'generation.json').is_file():
        return False
    g=read(d/'generation.json')
    check(g==dict(contract=digest((d/'contract.json').read_bytes()),source=digest((d/'Index.ets').read_bytes()))
          and binding(read(d/'contract.json'))==approved,'源码或设计与上次生成结果不同，请新建版本。')
    return True

def target_for(key):
    return '127.0.0.1:'+str(15000+int(key[:8],16)%500)

def inspect_install(d,hap,device):
    marker=d/'installed.json'
    if marker.exists():
        try:
            result=read(marker)
            check(result['device']==device and result['hap']==hap and
                  result['sha256sum'].split()==[hap,'/data/local/tmp/flow'+hap[:16]+'.hap'] and
                  'install bundle successfully' in result['receipt'].lower(),
                  '已有安装回执与构建或设备不符，已禁止重装。')
        except (ValueError,OSError,KeyError,TypeError,AttributeError):
            raise Problem('上次安装回执不完整，请先核对设备。') from None
        return
    if not (d/'trials').is_dir():return
    # Without the exact install marker even a truncated log cannot prove absence of side effects.
    for trial in (d/'trials').glob('ui-*'):
        try:
            calls=[json.loads(line)['args'] for line in (trial/'trace.jsonl').read_text(encoding='utf8').splitlines()]
            check(calls and all(isinstance(a,list) and a for a in calls) and
                  not any(a[:3]==['shell','bm','install'] or a[:2]==['file','send'] for a in calls),
                  '无法确认上次设备操作结果，请先核对安装来源。')
        except (OSError,KeyError,TypeError,ValueError):
            raise Problem('设备轨迹缺失或损坏，请先核对设备安装状态。') from None

def prepare_retry(db,row):
    folder=location(row['run'])
    try:
        with mutex('HarmoFlow-Studio-'+row['run']),mutex(str(folder.resolve())):
            return _prepare(db,row)
    except ValueError as e:
        if 'resource busy' in str(e):raise Problem('原任务仍持有工程锁，请等待其退出后再试。') from None
        raise Problem('已有工程记录不完整，请先核对原始证据。') from None

def _prepare(db,row):
    rev=row['id']
    check(row['state']=='CONFIRMED','设计尚未确认')
    d=location(row['run'])
    if not d.is_dir():
        return row
    if (d/'contract.json').exists():
        check(binding(read(d/'contract.json'))==row['approved'],'版本输入已变化，请新建版本')
    valid=valid_generation(d,row['approved'])
    if (d/'build.json').exists():
        build=verify_build(d,read(d/'contract.json'))
        key=Path(db.execute('pragma database_list').fetchone()['file']).parent.name
        if (d/'trials').exists() or (d/'installed.json').exists():
            inspect_install(d,build['hap'],target_for(key))
        return row
    check(not (d/'installed.json').exists() and not (d/'trials').exists(),'缺少安装来源，禁止覆盖设备')
    if not any((d/f).exists() for f in ('logs','source.json','project','artifacts','writer')) and (valid or not (d/'Index.ets').exists()):
        return row
    db.execute('insert into prior_runs values(?,?,?)',(rev,d.name,time.time()))
    db.execute('update revisions set run=? where id=?',('studio-'+new_id()[:16],rev))
    return row_for(db,rev)

def reusable(db,row):
    for last in db.execute('select run from prior_runs where revision=? order by recorded desc',(row['id'],)):
        d=location(last['run'])
        if valid_generation(d,row['approved']):
            return (d/'Index.ets').read_text(encoding='utf8')
    return None
