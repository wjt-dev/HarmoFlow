"""Durable project and revision ownership. All UI writes use optimistic checks and idempotency keys."""
import json
from contextlib import closing
import sqlite3
import time
import uuid
from .core import (Problem, binding, check, connection, digest, encode, hashed,
    location, model, no_credentials, new_id, now, pid, rid, seal, spec_for, text, unseal, validate_design)
from . import materials,providers,corrections

SCHEMA = """
pragma journal_mode=WAL;
pragma foreign_keys=on;
create table if not exists projects(
 id text primary key, name text not null, bundle text not null unique, created real not null);
create table if not exists revisions(
 id text primary key, project text not null references projects, code integer not null,
 version integer not null, run text not null unique, parent text references revisions,
 doc text not null, state text not null, design_hash text, approved text, info text, remote text,
 gate text, created real not null, unique(project,code));
create table if not exists jobs(
 id text primary key, revision text not null references revisions, kind text not null, state text not null,
 created text not null, updated text not null, phase text not null, message text not null,
 design_hash text, payload blob, outcome text, cost text, duration real, error text);
create unique index if not exists active_per_revision on jobs(revision) where state in ('queued','running');
create unique index if not exists one_operator on jobs((1)) where state='running';
create table if not exists events(
 seq integer primary key autoincrement, revision text, job text references jobs, phase text not null,
 message text not null, created text not null);
create table if not exists drafts(
 revision text not null references revisions,serial integer not null,body blob not null,created real not null,
 origin text not null,primary key(revision,serial));
create table if not exists previews(
 nonce text primary key,revision text not null references revisions,kind text not null,payload blob not null,expires real not null);
create table if not exists requests(
 key text primary key, args blob not null, response text not null,created real not null);
create table if not exists cancelled(key text primary key,created real not null);
create table if not exists settings(id text primary key,value text not null);
create table if not exists stops(job text primary key references jobs,requested text not null);
create table if not exists briefs(revision text primary key references revisions,body blob not null,updated real not null);
create table if not exists prior_runs(revision text references revisions,run text primary key,recorded real not null);
create table if not exists buffers(revision text primary key references revisions,base integer not null,
    serial integer not null,body blob not null,updated real not null);
create table if not exists snapshots(
 revision text not null references revisions, stamp real not null, event text not null, value text not null,
 primary key(revision,stamp,event));
"""+corrections.SCHEMA

def one(db,sql,*args):
    return db.execute(sql,args).fetchone()

def event(db,rev,phase,message,job=None):
    stamp=now()
    db.execute('insert into events(revision,job,phase,message,created) values (?,?,?,?,?)',
               (rev,job,phase,message,stamp))
    if job:
        db.execute('update jobs set phase=?,message=?,updated=? where id=?',(phase,message,stamp,job))
    if rev:
        db.execute('update revisions set version=version+1 where id=?',(rev,))

def setting(db,k,default):
    x=one(db,'select value from settings where id=?',k)
    return x[0] if x else default

def row_for(db,rev):
    current=one(db,'select * from revisions where id=?',rev)
    check(current,'找不到这个项目版本',404)
    return current

def latest(db,project):
    return one(db,'select * from revisions where project=? order by code desc limit 1', project)

def init(dbfile,*,offline=False):
    dbfile.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(dbfile)) as db:
        db.executescript(SCHEMA)
    with connection(dbfile,True) as db:
        if offline and not one(db,'select 1 from projects'):
            db.execute("insert or ignore into settings values('review-workspace','offline')")
        check(corrections.offline(db)==offline,'演练和日常资料必须使用独立工作区，请指定新的演练配置名。')
        for saved in db.execute('select * from projects'):
            check(saved['id']==pid(saved['bundle']) and saved['bundle']==saved['bundle'].strip(),
                  '检测到旧库包名冲突，已暂停加载')
        for saved in db.execute('select * from revisions'):
            s=json.loads(saved['doc'])['spec']
            check(saved['project']==pid(s['bundle']) and saved['id']==rid(s['bundle'],s['versionCode'])
                  and (not saved['parent'] or row_for(db,saved['parent'])['project']==saved['project']),
                  '版本归属不一致，禁止跨项目继承')
        check(not one(db,"select 1 from revisions where remote is not null or gate is not null"),
              '本地版不接收外部审核或提审记录。')
        if offline:
            corrections.seed(db)
        for job in db.execute("select * from jobs where state in ('running','queued')").fetchall():
            # Losing a response must never lead to replaying an external operation.
            msg='服务重启，任务结果待核对。原记录已保留，没有自动重发。'
            db.execute("update jobs set state='interrupted',error=? where id=?",(msg,job['id']))
            event(db,job['revision'],'interrupted',msg,job['id'])
        db.execute('delete from previews')
        from .vault import checkpoint
        for row in db.execute("select revision,max(serial) as serial from drafts where origin in ('USER','RESTORED') group by revision"):
            try:
                checkpoint(db,row['revision'],row['serial'])
            except (ValueError,Problem,OSError):
                # The main database stays usable if a separate copy is damaged or the backup volume is read-only.
                pass

def summary(db):
    groups=[]
    for row in db.execute('select * from projects order by created desc'):
        versions=[]
        for r in db.execute('select * from revisions where project=? order by code desc',(row['id'],)):
            doc=json.loads(r['doc'])
            versions.append(dict(id=r['id'],name=doc['spec']['versionName'],code=r['code'],state=r['state'],
                                 bound=bool(r['remote'])))
        groups.append(dict(id=row['id'],name=row['name'],bundle=row['bundle'],revisions=versions))
    groups.sort(key=lambda p:not any(v['bound'] for v in p['revisions']))
    return dict(projects=groups,creationRules=CREATION_RULES,offlineReview=corrections.offline(db),**providers.choices(db),model=setting(db,'model','default'),fields=materials.rows(),
                cursor=one(db,'select coalesce(max(seq),0) from events')[0],
                active=[dict(row) for row in db.execute("select revision,id,kind,state from jobs where state in ('running','queued')")])

def public_job(db,row):
    stopping=bool(one(db,'select 1 from stops where job=?',row['id']))
    active=row['state'] in ('queued','running')
    error=row['error']
    return dict(id=row['id'],projectId=row['revision'],type=row['kind'],status=row['state'],
        createdAt=row['created'],updatedAt=row['updated'],phase=row['phase'],message=row['message'],
        designHash=row['design_hash'],elapsed=row['duration'],error=error,
        canStop=active and not stopping and row['kind'] in ('design','build') and row['phase'] not in ('device','verify','audit'),
        stopping=active and stopping,
        usage=json.loads(row['cost']) if row['cost'] else [],
        result=json.loads(row['outcome']) if row['outcome'] else None)

def detail(db,rev):
    row=row_for(db,rev)
    doc=json.loads(row['doc'])
    jobs=[public_job(db,x) for x in db.execute('select * from jobs where revision=? order by rowid desc limit 60',(rev,))]
    brief=one(db,'select body,updated from briefs where revision=?',rev)
    history=[dict(x) for x in db.execute('select * from events where revision=? order by seq desc limit 500',(rev,))][::-1]
    snapshots=[json.loads(x[0]) for x in db.execute('select value from snapshots where revision=? order by stamp desc limit 30',(rev,))]
    return dict(id=row['id'],version=row['version'],project=row['project'],parent=row['parent'],
        state=row['state'],spec=doc['spec'],model=providers.display_name(doc),provider=providers.present(doc),incoming=doc.get('incoming'),checks=doc.get('checks'),designHash=row['design_hash'],
        comparison=None,
        approved=bool(row['approved'] and row['approved']==row['design_hash']),info=json.loads(row['info']) if row['info'] else None,
        remote=json.loads(row['remote']) if row['remote'] else None,correction=corrections.project(db,row),
        gate=json.loads(row['gate']) if row['gate'] else None, jobs=jobs,events=history,snapshots=snapshots,
        recovery=None,pending=unseal(brief['body']) if brief else None, materials=materials.view(db,rev),
        latest=latest(db,row['project'])['id']==rev)

def stop_task(db,rev,job):
    item=one(db,'select * from jobs where id=? and revision=?',job,rev)
    check(item and item['kind'] in ('design','build'),'仅支持停止指定版本的本地设计或构建任务')
    if item['state']=='cancelled':
        return dict(id=rev,stopped=True)
    check(item['state'] in ('queued','running'),'本次任务已结束，请查看最新结果。')
    check(item['phase'] not in ('device','verify','audit'),'正在安装或核验设备，不能安全中断。请等本次结果。')
    if not one(db,'select 1 from stops where job=?',job):
        db.execute('insert into stops values(?,?)',(job,now()))
        if item['state']=='queued':
            db.execute("update jobs set state='cancelled',duration=0 where id=?",(job,))
            event(db,rev,'cancelled','已从队列取消，未调用模型或设备。',job)
        else:
            event(db,rev,'stopping','正在安全停止本机任务，请等待退出确认。',job)
    return dict(id=rev,stopped=True)

def queue(db,row,kind,values=None):
    check(not corrections.offline(db),'离线复核不能启动任务。')
    current=one(db,"select id from jobs where revision=? and state in ('running','queued')",row['id'])
    check(not current,'该版本已有活动任务')
    if kind=='build':
        check(row['state']=='CONFIRMED' and row['approved'] and row['approved']==row['design_hash']
              ==binding(json.loads(row['doc'])),'本版设计尚未冻结，不能启动构建')
    if kind=='design':
        check(row['state'] in ('IDEA','DESIGNED'),'已冻结的设计不可改写，请创建新版本')
    check(kind in ('design','build','audit'),'未开放该任务。')
    job=new_id()
    stamp=now()
    db.execute('insert into jobs values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (job,row['id'],kind,'queued',stamp,stamp,'queued','等待工作线程',row['design_hash'],
         seal(values or {}),None,None,None,None))
    event(db,row['id'],'queued','任务已入队',job)
    return dict(id=row['id'],job=job)

# These limits are the subset shared by the project generator and the UI.
# Existing sealed versions and imported package identities must never be rewritten.
CREATION_RULES = {
    'name': dict(min=1, max=30, pattern=r'[^\\/:*?"<>|]+',
                 message='应用名称用 1–30 个字，请去掉斜杠、冒号、星号、问号、引号和尖括号等符号。'),
    'request': dict(min=6, max=4000, message='请用 6–4000 个字写清楚要做什么。'),
    'versionName': dict(min=5, max=28, pattern=r'[0-9]+\.[0-9]+\.[0-9]+',
                        message='版本名称用三段数字，例如 1.0.0，最多 28 个字符。'),
    'code': dict(min=1, max=2147483647, message='内部版本码请填 1 到 2147483647 之间的整数。'),
    'bundle': dict(min=7, max=90, pattern=r'[a-z](?:[a-z0-9_]*[a-z0-9])?(?:\.[a-z](?:[a-z0-9_]*[a-z0-9])?){2,}',
                   message='包名请用 7–90 个字符，至少三段，如 com.studio.notes。每段用小写字母开头，只能含小写字母、数字和下划线，结尾不能用下划线。'),
    'model': dict(min=2, max=70, pattern=r'[a-zA-Z0-9][a-zA-Z0-9.-]*',
                  message='模型名用 2–70 个英文或数字字符，可含点和短横线，首位用字母或数字。')
}

def creation_value(key, raw):
    rule = CREATION_RULES[key]
    try:
        value = text(raw, key, rule['min'], rule['max'], rule.get('pattern'))
    except Problem:
        raise Problem(rule['message'], 400, field=key) from None
    if key in ('name', 'request', 'model'):
        try:
            no_credentials(value)
        except Problem as exc:
            raise Problem(str(exc), exc.code, field=key) from None
    return value

def create(db,body,parent=None):
    if parent:
        old=json.loads(parent['doc'])['spec']
        check(parent['id']==latest(db,parent['project'])['id'],'请先切换至最新版本')
        name,bundle=old['name'],old['bundle']
        for key in ('bundle','name'):
            if key in body and body[key]!=old[key]:
                raise Problem('新版本沿用原应用的名称和包名。请重新打开当前项目。',409)
        code=body.get('code',old['versionCode']+1)
    else:
        name=creation_value('name',body.get('name'))
        raw=body.get('bundle','')
        bundle=creation_value('bundle',raw) if not isinstance(raw,str) or raw.strip() else 'com.harmoflow.app'+digest(name.encode())[:10]
        code=body.get('code',1000001)
    bounds=CREATION_RULES['code']
    if type(code) is not int or not bounds['min']<=code<=bounds['max']:
        raise Problem(bounds['message'],400,field='code')
    if parent and code<=old['versionCode']:
        raise Problem('内部版本码必须大于 '+str(old['versionCode'])+'。',409,field='code')
    request=creation_value('request',body.get('request'))
    version=creation_value('versionName',body.get('versionName','1.0.0'))
    if body.get('provider','codex')=='codex' and body.get('model'):
        creation_value('model',body['model'])
    try:
        spec=spec_for(name,bundle,code,version,request)
    except Problem as exc:
        if '包名' in str(exc) and not parent:
            raise Problem(str(exc),exc.code,field='bundle') from None
        raise
    name,bundle=spec['name'],spec['bundle']
    p=pid(bundle)
    if parent:
        check(p==parent['project'] and parent['id']==rid(bundle,parent['code']),'父项目与规范包名不符')
    r=rid(bundle,code)
    if not parent:
        if one(db,'select id from projects where name=?',name):
            raise Problem('本机已有同名应用。请换一个名称，或在原项目中新建版本。',409,field='name')
        if one(db,'select id from projects where bundle=?',bundle):
            raise Problem('本机已有这个包名。请换一个包名，或在原项目中新建版本。',409,field='bundle')
        db.execute('insert into projects values(?,?,?,?)',(p,name,bundle,time.time()))
    doc={'spec':spec}
    providers.attach(db,body,doc,setting(db,'model','default'))
    check(not body.get('plan'),'请先保存版本，再独立确认本次模型调用。')
    folder='studio-'+new_id()[:16]
    db.execute('insert into revisions values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (r,p,code,1,folder,parent['id'] if parent else None,encode(doc),'IDEA',None,None,None,None,None,time.time()))
    if parent:
        materials.inherit(db,parent['id'],r)
    event(db,r,'create','已保存需求与版本，未改变旧包')
    row=row_for(db,r)
    return dict(id=r)

def preview(db,rev,kind,payload,seconds=900):
    key=new_id()
    db.execute('delete from previews where expires<? or (revision=? and kind=?)',(time.time(),rev,kind))
    db.execute('insert into previews values(?,?,?,?,?)',(key,rev,kind,seal(payload),time.time()+seconds))
    return key

def reconcile(db,key):
    """Serialize receipt lookup with request creation. A late unknown request must stay cancelled."""
    key=text(key,'请求号',32,36,r'[a-f0-9-]{32,36}')
    item=one(db,'select response from requests where key=?',key)
    if item:
        return dict(recorded=True,result=json.loads(item[0]),cancelled=False)
    db.execute('insert or ignore into cancelled values(?,?)',(key,time.time()))
    return dict(recorded=False,result=None,cancelled=True)

def request(db,verb,body,inbox=None):
    check(not corrections.offline(db) or verb in ('recheck','diff','save'),'离线工作区只能复核意见和修改本机资料。')
    check(isinstance(body,dict),'请求格式无效',400)
    key=text(body.get('requestKey'),'请求号',32,36,r'[a-f0-9-]{32,36}')
    check(not one(db,'select 1 from cancelled where key=?',key),'该请求已在本机取消，请核对实际状态')
    # Store only the protected fingerprint, never a form or contact in the request log.
    finger=hashed([verb,body])
    cached=one(db,'select * from requests where key=?',key)
    if cached:
        check(unseal(cached['args'])==finger,'重复请求号对应不同输入')
        return json.loads(cached['response'])
    if verb=='stop':
        result=stop_task(db,text(body.get('id'),'版本',5,50),text(body.get('job'),'任务号',32,32,r'[a-f0-9]{32}'))
    elif verb=='create':
        result=create(db,body)
    elif verb=='import':
        check(inbox is not None,'请从工作台重新选择已有应用。')
        result=inbox.accept(db,body)
    elif verb=='model':
        check(body.get('previous')==setting(db,'model','default'),'模型配置已变化，请刷新')
        result=providers.save_default(db,body)
        event(db,None,'settings','新版本默认设置已更新。未启动任何模型。')
    else:
        rev=text(body.get('id'),'项目版本',5,50,r'[a-f0-9]+-[0-9]+')
        row=row_for(db,rev)
        check(verb in ('diff','save') or body.get('expectedVersion')==row['version'],'该版本已有更新，请核对最新内容后再操作')
        busy=one(db,"select 1 from jobs where revision=? and state in ('running','queued')",rev)
        check(not busy or (verb in ('diff','save') and not one(db,"select 1 from jobs where revision=? and state in ('running','queued') and kind in ('submit','preview')",rev)),'此版本正在执行任务，请等待当前任务结束')
        result=dispatch(db,row,verb,body)
    if verb!='diff':
        db.execute('insert into requests values(?,?,?,?)',(key,seal(finger),encode(result),time.time()))
    return result

def dispatch(db,row,verb,body):
    r=row['id']
    doc=json.loads(row['doc'])
    if row['state']=='IMPORTED':
        check(verb in ('diff','save'),'仅导入了本机签名包。缺少源码和可复核的验收、授权与官方关联，不能执行此操作。')
    if verb=='recheck':
        return corrections.prepare(db,row,body)
    if verb=='revision':
        check(not one(db,"select 1 from jobs where revision in (select id from revisions where project=?) and state in ('running','queued') and kind in ('submit','repair','build')",row['project']),
              '请等待当前项目的构建、整改或提交任务结束')
        return create(db,body,row)
    if verb in ('diff','save'):
        result,payload=materials.changes(db,r,body,verb=='save')
        if verb=='diff':
            if result['delta'] and not result['errors']:
                result['preview']=preview(db,r,'draft',payload)
            return result
        db.execute("delete from previews where revision=? and kind='submit'",(r,))
        db.execute('update revisions set gate=null where id=?',(r,))
        event(db,r,'materials','本地资料已加密保存，未写入华为')
        return dict(id=r,saved=True)
    if verb in ('design','brief'):
        check(row['state'] in ('IDEA','DESIGNED'),'已经冻结，请新建版本')
        doc['spec'].pop('interface',None)
        doc['spec']['request']=text(body['request'],'应用需求',6,4000)
        doc['spec']=spec_for(doc['spec']['name'],doc['spec']['bundle'],row['code'],
                                  doc['spec']['versionName'],doc['spec']['request'])
        doc.pop('checks',None)
        check(body.get('model',providers.display_name(doc))==providers.display_name(doc),'此版本已固定生成模型。切换连接请在新版本中选择。')
        for extra in ('preserve','increment'):
            doc['spec'].pop(extra,None)
        if row['state']=='IDEA':
            db.execute('update revisions set doc=? where id=?',(encode(doc),r))
            db.execute('delete from briefs where revision=?',(r,))
        else:
            base=json.loads(row['doc'])
            if doc['spec']['request']==base['spec']['request'] and doc['model']==base['model']:
                db.execute('delete from briefs where revision=?',(r,))
            else:
                db.execute('insert or replace into briefs values(?,?,?)',(r,seal(doc),time.time()))
        if verb=='brief':
            event(db,r,'brief','需求已保存在本机，未启动模型。')
            return dict(id=r,briefSaved=True)
        return queue(db,row_for(db,r),'design',dict(proposed=doc,**providers.authorize(db,doc,body,'design')))
    if verb=='confirm':
        check(not one(db,'select 1 from briefs where revision=?',r),'需求已更新，请先重新设计或还原需求')
        check(row['state']=='DESIGNED' and row['design_hash']==body.get('designHash')==binding(doc),
              '设计已变化，请先查看本版设计')
        explanation=no_credentials(text(body.get('interface'),'设计说明',5,10000))
        if doc['spec'].get('preserve'):
            check(explanation==doc['spec']['interface'],'继承系统能力的设计请从需求修改并重新生成。')
        doc['spec']['interface']=explanation
        validate_design(doc)
        h=binding(doc)
        db.execute("update revisions set doc=?,design_hash=?,approved=?,state='CONFIRMED' where id=?",(encode(doc),h,h,r))
        event(db,r,'confirm','已冻结需求、设计和验收步骤 · '+h[:12])
        return dict(id=r,designHash=h)
    if verb=='build':
        check(body.get('designHash')==row['approved'] and latest(db,row['project'])['id']==r,'构建需选最新确认的版本')
        from .recovery import prepare_retry
        grant=providers.authorize(db,doc,body,'code')
        return queue(db,prepare_retry(db,row),'build',grant)
    if verb=='audit':
        check(row['info'],'尚无原生验收证据')
        return queue(db,row,'audit')
    raise Problem('本地版未开放该操作。',403)
