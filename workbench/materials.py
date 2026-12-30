"""Local facts are drafts. They never confer remote authorization or mint owner proofs."""
import json
import re
import time
from urllib.parse import urlsplit
from .core import check, seal, unseal, text, hashed
from . import vault

FIELDS = {
    'shortDescription': ('一句话介绍', 80),
    'description': ('应用介绍', 8000),
    'reviewerGuide': ('审核操作说明', 3000),
    'privacyFacts': ('实际数据行为', 3000),
    'publisher': ('发布主体', 120),
    'support': ('公开客服邮箱、电话或网址', 250),
    'regions': ('发布地区', 650),
    'overseasNotice': ('境外分发核对备忘', 650),
    'category': ('应用分类', 120),
    'tag': ('主标签', 100),
    'ageRating': ('官方分级问卷结果', 3000),
    'filing': ('适用备案类型', 240),
    'aiDeclaration': ('AI 生成内容声明', 500),
    'aiTypes': ('AI 生成类型', 70),
    'privacyPolicy': ('已托管的隐私政策网址', 500),
    'privacyLabels': ('隐私标签', 1000),
    'rights': ('权属材料说明', 500),
    'reviewerPhone': ('应用负责人手机号码', 30),
    'reviewerEmail': ('应用负责人邮箱', 160),
    'reviewerName': ('应用负责人姓名', 80),
}
# Excluded from project summaries, correction evidence and replayable responses.
CONTACTS = ('reviewerPhone','reviewerEmail','reviewerName')
PRIVATE = frozenset(CONTACTS)
REUSABLE = {'publisher','support','regions','shortDescription','description','reviewerGuide','privacyFacts',
            'privacyPolicy','reviewerName','reviewerEmail','reviewerPhone'}
def rows():
    return [dict(key=k,label=v[0],limit=v[1],private=k in PRIVATE,reusable=k in REUSABLE) for k,v in FIELDS.items()]

def valid_url(value):
    try:
        u=urlsplit(value)
        return u.scheme=='https' and u.hostname and '.' in u.hostname and not u.username and not u.password and not u.fragment and not re.search(r'\s',value)
    except ValueError:
        return False

def valid_email(v):
    return bool(re.fullmatch(r'[^@\s<>]+@[^@.\s<>]+(?:\.[^@.\s<>]+)+',v))

def valid_phone(v):
    return bool(re.fullmatch(r'\+?[0-9][0-9 ()-]{5,28}',v) and 7<=len(re.sub(r'\D','',v))<=15)

def validate(data):
    errors={}
    for key,v in data.items():
        if not v:
            continue
        if key=='reviewerPhone' and not valid_phone(v):
            errors[key]='请填写真实号码，含 7 至 15 位数字'
        if key=='reviewerEmail' and not valid_email(v):
            errors[key]='邮箱格式不正确'
        if key=='regions' and (any(x not in vault.OPTIONS['regions'] for x in v.split(',')) or len(set(v.split(',')))!=len(v.split(','))):
            errors[key]='请从支持的地区列表中选择，不能重复。'
        if key=='overseasNotice' and (v!=data.get('regions') or v=='CN'):
            errors[key]='分发范围已变化，请重新核对境外分发说明。'
        if key=='category' and v not in vault.OPTIONS['groups']:
            errors[key]='请从本机分类中选择，最终分类以实际平台为准。'
        if key=='tag' and v not in vault.OPTIONS['groups'].get(data.get('category'),{}).get('tags',{}):
            errors[key]='请在所选分类下选择匹配的主标签。'
        if key=='filing' and v not in ('0','1','2'):
            errors[key]='请按实际情况选择备案类型。'
        if key=='aiDeclaration' and v not in ('0','1'):
            errors[key]='请确认是否在应用内提供生成式 AI 功能。'
        if key=='aiTypes' and (data.get('aiDeclaration')!='1' or any(x not in ('-1','1','2','3','4','5') for x in v.split(','))):
            errors[key]='请核对 AI 声明及类型。'
        if key=='ageRating':
            try:
                rating=json.loads(v)
                if not isinstance(rating,(dict,list)) or not rating:raise ValueError()
            except (ValueError,TypeError):
                errors[key]='请粘贴官方 contentRate 分级结果的完整 JSON，未取得时留空。'
        if key=='privacyPolicy' and not valid_url(v):
            errors[key]='请填写能公开访问的 HTTPS 链接'
        if key=='support' and not (valid_email(v) or valid_phone(v) or valid_url(v)):
            errors[key]='请填写对外公开的邮箱、电话或 HTTPS 网址'
        if key=='description' and v==data.get('shortDescription'):
            errors[key]='应用介绍与一句话介绍需有区别'
        if re.search(r'-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|access_token)\s*[=:]\s*\S+',v,re.I):
            errors[key]='检测到疑似凭据，请移除'
    missing=[k for k in FIELDS if k!='overseasNotice' and (k in errors or not data.get(k)) and (k!='rights' or 'CN' in data.get('regions','').split(','))
             and (k!='aiTypes' or data.get('aiDeclaration')=='1')]
    return errors,missing

def read_latest(db,revision):
    r=db.execute('select * from drafts where revision=? order by serial desc limit 1',(revision,)).fetchone()
    if not r:
        return {},0,None,None
    document=unseal(r['body'])
    check(document['revision']==revision and document['serial']==r['serial'], '资料与版本未绑定')
    return document['values'],r['serial'],r['created'],r['origin']

def put(db,rev,data,origin,serial=1):
    record={'revision':rev,'serial':serial,'values':data}
    db.execute('insert into drafts values(?,?,?,?,?)',(rev,serial,seal(record),time.time(),origin))

def inherit(db,old,new):
    data,_,_,_=read_latest(db,old)
    selected={k:v for k,v in data.items() if k in REUSABLE}
    if selected:
        put(db,new,selected,'PREVIOUS_VERSION')

def _evaluate(old,updates):
    """The same normalization and validation for live hints, preview and save."""
    data=dict(old)
    for k,v in updates.items():
        label,limit=FIELDS[k]
        value=text(v,label,0,limit)
        if value:
            data[k]=value
        else:
            data.pop(k,None)
    # A local reading note belongs to one exact draft scope. It is never
    # inherited or used as a declaration, authorization or official evidence.
    if 'regions' in updates and data.get('regions')!=old.get('regions') and 'overseasNotice' not in updates:
        data.pop('overseasNotice',None)
    errors,missing=validate(data)
    return data,dict(errors=errors,missing=missing)

def check_edit(db,body):
    """Read-only UI feedback. Never return data, diff values or a preview ticket."""
    check(isinstance(body,dict) and set(body)=={'id','serial','buffer','changes'},'资料检查请求无效',400)
    rev=text(body['id'],'应用版本',5,50,r'[a-f0-9]{20}-[0-9]{1,10}')
    vault.target(db,rev)
    old,n,_,_=read_latest(db,rev)
    check(body['serial']==n,'有更新的资料记录，请先核对。')
    updates,_=vault.restore_values(db,rev,old,body)
    _,summary=_evaluate(old,updates)
    return dict(id=rev,serial=n,buffer=body['buffer'],**summary)

def view(db,rev):
    data,n,ts,origin=read_latest(db,rev)
    errors,missing=validate(data)
    values,base,token,_=vault.get_buffer(db,rev)
    _,current=_evaluate(data,values if base==n else {})
    return dict(serial=n,savedAt=ts,origin=origin,values={k:v for k,v in data.items() if k not in PRIVATE},
                current=current,buffer=vault.buffer_view(db,rev,PRIVATE),backups=vault.exports(db,rev),
                protected=[k for k in PRIVATE if data.get(k)],errors=errors,missing=missing,
                proofDigest=hashed(data) if not missing and not errors else None,
                history=[dict(row) for row in db.execute('select serial,origin,created from drafts where revision=? order by serial desc limit 12',(rev,))])

def contacts(db,body):
    """The current editor only. A cleared temporary value overrides the saved one."""
    check(isinstance(body,dict) and set(body)=={'id','serial','buffer'} and
          all(type(body[k]) is int and body[k]>=0 for k in ('serial','buffer')),'联系方式读取请求无效',400)
    rev=text(body['id'],'应用版本',5,50,r'[a-f0-9]{20}-[0-9]{1,10}')
    vault.target(db,rev)
    data,n,_,_=read_latest(db,rev)
    updates,base,token,_=vault.get_buffer(db,rev)
    check(n==body['serial'] and token==body['buffer'] and (not token or base==n),
          '这份资料已更新，请重新打开本版发布资料。')
    values={k:updates.get(k,data.get(k,'')) for k in CONTACTS}
    return dict(id=rev,serial=n,buffer=token,values=vault.clean(values,FIELDS))

def changes(db,rev,body,save=False):
    old,n,_,_=read_latest(db,rev)
    check(body.get('serial')==n,'其他窗口已更新资料，请刷新后核对')
    updates,restored=vault.restore_values(db,rev,old,body)
    check(isinstance(updates,dict) and updates.keys()<=FIELDS.keys(),'未知资料字段',400)
    data,summary=_evaluate(old,updates)
    errors,missing=summary['errors'],summary['missing']
    delta=[dict(key=k,old=old.get(k,''),new=data.get(k,'')) if k not in PRIVATE
           else dict(key=k,old='已填写' if k in old else '',new='将更新' if k in data else '将清除')
           for k in FIELDS if data.get(k)!=old.get(k)]
    binding=dict(serial=n,dataDigest=hashed(data))
    if save:
        check(not errors and delta,'请先修正格式，或核对是否有实际更改')
        # Use the digest of the complete normalized document, never a second copy of the contact.
        preview=body.get('preview')
        item=db.execute('select * from previews where nonce=? and revision=? and kind=?',(preview,rev,'draft')).fetchone()
        check(item and item['expires']>=time.time() and unseal(item['payload']) in (binding,{'serial':n,'data':data}),
              '预览已失效或输入已变，请重新预览')
        db.execute('delete from previews where nonce=?',(preview,))
        put(db,rev,data,'RESTORED' if restored else 'USER',n+1)
        db.execute('delete from buffers where revision=?',(rev,))
        vault.checkpoint(db,rev,n+1)
    return dict(errors=errors,missing=missing,delta=delta,
                snapshot={k:v for k,v in data.items() if k not in PRIVATE} if restored else None),binding
