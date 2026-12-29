"""Local follow-up on a verified opinion. An offline record never changes the official event or issues a grant."""
import json,re,time
from .core import check,Problem,digest,hashed,encode,seal,unseal,location,verify_file,rid,no_credentials
from . import materials
from .core import asset,pid
from review import route,unsafe_text

SCHEMA="""
create table if not exists corrections(
 revision text not null references revisions, event text not null, scope text not null,
 identity text not null, opened real not null, record blob not null, preparation blob,
 primary key(revision,event,scope));
"""
# Whitelist local form anchors. Neither an opinion nor an import supplies a URL, action or selector.
FIELDS=(('shortDescription',r'一句话|简介|简短介绍|简短描述|副标题'),
        ('description',r'应用介绍|详细介绍|应用描述|详情|description'),
        ('reviewerGuide',r'操作说明|审核说明|体验说明|测试步骤'),
        ('support',r'客服|support contact'),('category',r'分类'),('tag',r'主标签'))
PROOF=(('备案',r'备案|icp'),('主体实名认证',r'实名|主体|账号|登录'),
       ('证书、资质或授权原件',r'证书|资质|许可证|授权|权属|证明|版权|商标|侵权|知识产权|证件'),
       ('隐私政策与数据行为',r'隐私|收集|个人信息|权限|privacy|consent'),
       ('真实声明与问卷',r'声明|儿童|年龄|分级|生成合成'))

def offline(db):
    return bool(db.execute("select 1 from settings where id='review-workspace' and value='offline'").fetchone())

def advice(note):
    code=route(note)
    if unsafe_text(note):return dict(kind='SAFETY',fields=[],needs=['含疑似操作指令，仅在华为控制台核对原文'])
    if code=='CHECK_MATERIALS':
        fields=[k for k,pattern in FIELDS if re.search(pattern,note,re.I)]
        assets=[x for x,s in [('应用截图','截图|screenshot'),('应用图标','图标'),('应用名称','应用名称')] if re.search(s,note,re.I)]
        if not fields and not assets:fields=['description']
        return dict(kind='MATERIAL',fields=fields,needs=assets)
    if code=='REPRODUCE_FIRST':return dict(kind='TECHNICAL',fields=[],needs=['复现步骤与独立回归','新版签名与官方绑定'])
    needs=[k for k,pattern in PROOF if re.search(pattern,note or '',re.I)]
    fields=[k for k,pattern in [('filing','备案|icp'),('publisher','实名|主体'),('rights','权属|知识产权|版权|商标|授权原件'),
        ('privacyPolicy','隐私政策'),('privacyFacts','收集|个人信息|权限'),('ageRating','年龄|分级'),('aiDeclaration','生成合成')]
        if needs and re.search(pattern,note or '',re.I)]
    return dict(kind='PROOF' if needs else 'MANUAL',fields=fields,needs=needs or ['在华为控制台核实完整原因'])

def target(row,note):
    doc=json.loads(row['doc'])
    s=doc['spec']
    check(row['state']=='EXAMPLE' and not any(row[k] for k in ('remote','info','gate','approved'))
          and row['id']==rid(s['bundle'],s['versionCode']) and row['code']==s['versionCode']
          and row['project']==pid(s['bundle']),'演练身份不一致，已停止。')
    value=dict(revision=row['id'],document=hashed(doc),versionName=s['versionName'],
               versionCode=s['versionCode'],opinion_sha256=digest(note.encode()),origin='SIMULATED')
    return dict(**value,event=hashed(value))

def seed(db):
    """Seed text-only examples once, without importing an account, package or success flag."""
    from .store import event
    sample=json.loads(asset('example.json'))
    check(sample['origin']=='SIMULATED' and sample['bundle'].startswith('org.example.'),'演练文件无效。')
    if db.execute('select 1 from projects').fetchone():return
    p=pid(sample['bundle'])
    db.execute('insert into projects values (?,?,?,?)',(p,sample['name'],sample['bundle'],time.time()))
    prev=None
    for item in sample['versions']:
        spec=dict(name=sample['name'],bundle=sample['bundle'],request=sample['request'],
                  versionCode=item['code'],versionName=item['name'])
        r=rid(spec['bundle'],spec['versionCode'])
        doc=dict(spec=spec,model='',example=True)
        db.execute('insert into revisions values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (r,p,item['code'],1,'sample-'+r,prev,encode(doc),'EXAMPLE',None,None,None,None,None,time.time()))
        prev=r
        values=item['materials']
        errors,_=materials.validate(values)
        check(not errors and not set(values).difference(materials.FIELDS) and not set(values).intersection(materials.PRIVATE),
              '请核对演练字段。')
        materials.put(db,r,values,'SAMPLE')
        note=item.get('note')
        if not note:continue
        no_credentials(note)
        check(not unsafe_text(note),'意见中含可疑指令。')
        row=db.execute('select * from revisions where id=?',(r,)).fetchone()
        t=target(row,note)
        data=dict(target=t,baseline=hashed(values),serial=1,advice=advice(note),text=note)
        db.execute('insert into corrections values(?,?,?,?,?,?,null)',
                   (r,t['event'],'SIMULATED',hashed(t),time.time(),seal(data)))
        event(db,r,'feedback','已载入合成意见。仅供演练，未连接发布平台。')

def active(db,row):
    if not offline(db):return None
    record=db.execute("select * from corrections where revision=? and scope='SIMULATED'",(row['id'],)).fetchone()
    if not record:return None
    data=unseal(record['record'])
    t=target(row,data['text'])
    check(record['event']==t['event'] and record['identity']==hashed(t) and data['target']==t,
          '演练意见或版本已变更，不能继续。')
    return record,data

def project(db,row):
    pair=active(db,row)
    if not pair:return None
    record,data=pair;rev=row['id'];t=data['target']
    serial=data['serial']
    old={}
    if serial:
        raw=db.execute('select body from drafts where revision=? and serial=?',(rev,serial)).fetchone()
        check(raw,'原始本机资料记录缺失，不能比较。')
        snapshot=unseal(raw['body'])
        check(snapshot['revision']==rev and snapshot['serial']==serial,'本机资料来源已变化。')
        old=snapshot['values']
    check(hashed(old)==data['baseline'],'本机资料基准已变化。')
    now,n,_,_=materials.read_latest(db,rev)
    fields=data['advice']['fields'];errors,missing=materials.validate(now)
    changed=[f for f in fields if old.get(f)!=now.get(f) and f not in missing and f not in errors and now.get(f)]
    delta=[dict(key=k,old=old.get(k,''),new=now.get(k,'')) for k in changed if k not in materials.PRIVATE]
    from .vault import get_buffer
    pending=bool(get_buffer(db,rev)[0])
    relevant=bool(fields) and set(changed)==set(fields) and n>serial and not pending
    proof=unseal(record['preparation']) if record['preparation'] else None
    fresh=bool(proof and proof['target']==t and proof['serial']==n and proof['materials']==hashed(now) and relevant)
    return dict(origin=record['scope'],event=t['event'],opinion=t['opinion_sha256'],binding=record['identity'],
       round=1,baseline=serial,serial=n,action=data['advice'],delta=delta,pending=pending,
       changed=relevant,stale=bool(proof and not fresh),snapshot=hashed(proof) if fresh else None,
       currentMaterials=hashed(now),beforeMaterials=data['baseline'],missing=missing,
       text=data.get('text') if offline(db) else None,canSubmit=False)

def prepare(db,row,body):
    from .store import event
    from .vault import get_buffer
    c=project(db,row)
    check(c and c['event']==body.get('event') and c['binding']==body.get('binding') and c['serial']==body.get('serial'),
          '意见或已保存的资料已变化，请重新核对。')
    check(c['action']['kind']=='MATERIAL' and c['changed'] and not get_buffer(db,row['id'])[0],
          '请先修改并保存意见涉及的资料。尚未确认的暂存不能用于复核。')
    record,data=active(db,row)
    check(offline(db) and record['scope']=='SIMULATED','只允许演练记录。')
    v=dict(target=data['target'],origin=record['scope'],serial=c['serial'],materials=c['currentMaterials'],
           previous=c['beforeMaterials'],changed=[d['key'] for d in c['delta']],missing=c['missing'],
           outstanding=c['action']['needs'],canSubmit=False)
    if not c['snapshot']:
        db.execute('update corrections set preparation=? where revision=? and event=? and scope=?',
                   (seal(v),row['id'],c['event'],record['scope']))
        event(db,row['id'],'followup','演练资料已核对。未向发布平台发送任何内容。')
    return dict(id=row['id'],case=c['event'],prepared=hashed(v),canSubmit=False)
