"""Application-scoped encrypted checkpoints, recovery previews and optimistic autosave."""
import base64
import datetime as dt
import json
import os
import re
import time
from pathlib import Path
from .core import check, encode, seal, unseal, hashed, digest, text, Problem, new_id, asset

OPTIONS=json.loads(asset('choices.json'))

def target(db,rev):
    row=db.execute('select * from revisions where id=?',(rev,)).fetchone()
    check(row,'目标版本不存在',404)
    s=json.loads(row['doc'])['spec']
    return dict(revision=rev,bundle=s['bundle'],code=s['versionCode'],version=s['versionName'],name=s['name'])

def backup_root(db,rev):
    pointer=Path(db.execute('pragma database_list').fetchone()['file'])
    key=pointer.parent.name
    check(bool(key) and re.fullmatch('[a-f0-9]{20}-[0-9]{1,10}',rev),'恢复范围无效')
    return Path(os.environ['LOCALAPPDATA'])/'HarmoFlow-Local'/'recovery-v1'/key/rev

def checkpoint(db,rev,n):
    item=db.execute('select * from drafts where revision=? and serial=?',(rev,n)).fetchone()
    check(item,'找不到该份历史资料')
    entry=unseal(item['body'])
    check(entry['serial']==n and entry['revision']==rev,'资料归属异常')
    body=dict(format=1,target=target(db,rev),saved=item['created'],snapshot=entry)
    key=str(n)+'-'+digest(item['body'])[:18]
    folder=backup_root(db,rev)
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/(key+'.hfd')
    if not path.exists():
        tmp=folder/(new_id()+'.part')
        tmp.write_bytes(seal(body))
        check(unseal(tmp.read_bytes())==body,'未能校验加密备份，将保留原资料')
        os.replace(tmp,path)
    check(unseal(path.read_bytes())==body,'备份已损坏，未修改原记录')
    return path

def exports(db,rev):
    root=backup_root(db,rev)
    if not root.is_dir():
        return []
    result=[]
    for p in sorted(root.glob('*.hfd'),key=lambda x:x.stat().st_mtime,reverse=True)[:30]:
        if re.fullmatch('[0-9]+-[a-f0-9]{18}',p.stem) and p.is_file() and not p.is_symlink():
            result.append(dict(id=p.stem,created=p.stat().st_mtime,size=p.stat().st_size))
    return result

def load_record(db,rev,source):
    target_id=target(db,rev)
    if 'history' in source:
        n=source['history']
        check(type(n) is int and n>=1,'无效的历史记录')
        r=db.execute('select * from drafts where revision=? and serial=?',(rev,n)).fetchone()
        check(r,'找不到该版本的保存记录')
        old=unseal(r['body'])
        check(old['serial']==n and old['revision']==rev,'历史资料不属于此版本')
        return old['values']
    if 'backup' in source:
        k=text(source['backup'],'备份编号',6,44,r'[0-9]+-[a-f0-9]{18}')
        f=backup_root(db,rev)/(k+'.hfd')
        check(not f.is_symlink() and f.is_file() and f.stat().st_size<=86016,'未找到可用的加密备份')
        raw=f.read_bytes()
    else:
        try:raw=base64.b64decode(source['importFile'],validate=True)
        except (ValueError,KeyError,TypeError):raise Problem('请选择本工作台导出的 .hfd 文件',400) from None
    try:
        check(0<len(raw)<=86016,'备份文件大小无效',400)
        body=unseal(raw)
        check(body['format']==1 and body['target']==target_id and body['snapshot']['revision']==rev,
              '这份备份属于其他应用或版本，不会覆盖当前资料。')
        return body['snapshot']['values']
    except (ValueError,KeyError,TypeError,AttributeError,OSError):
        raise Problem('备份损坏或不是当前 Windows 账户加密的文件。现有资料未被更改。') from None

def get_buffer(db,rev):
    row=db.execute('select * from buffers where revision=?',(rev,)).fetchone()
    if not row:return {},0,0,None
    item=unseal(row['body'])
    check(item['id']==rev and item['base']==row['base'] and item['serial']==row['serial'],'暂存资料归属不符')
    return item['changes'],row['base'],row['serial'],row['updated']

def buffer_view(db,rev,private):
    values,base,serial,updated=get_buffer(db,rev)
    return dict(base=base,serial=serial,updated=updated,changes={k:v for k,v in values.items() if k not in private},
                protected=[k for k in private if k in values and values[k]],cleared=[k for k in private if k in values and not values[k]])

def clean(values,fields):
    check(isinstance(values,dict) and values.keys()<=fields.keys(),'资料包含未知字段',400)
    for key,v in values.items():
        label,limit=fields[key]
        check(isinstance(v,str) and len(v)<=limit and not re.search(r'[\x00-\x08\x0b-\x1f\x7f]',v),label+' 内容无效',400)
        check(not re.search(r'-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|access_token)\s*[=:]\s*\S+',v,re.I),
              '疑似包含凭据，已阻止保存。请勿输入密钥和密码。',400)
    return values

def autosave(db,body):
    from .materials import read_latest,FIELDS,PRIVATE
    rev=text(body.get('id'),'版本',5,50,r'[a-f0-9]+-[0-9]+')
    target(db,rev)
    check(not db.execute("select 1 from jobs where revision=? and kind in ('preview','submit') and state in ('queued','running')",(rev,)).fetchone(),
          '正在核对或发送正式申请。编辑保留在此页，请在任务结束后重新暂存。')
    old,base,_,_=read_latest(db,rev)
    check(base==body.get('serial'),'有更新的资料记录，请先核对。')
    values,_,token,_=get_buffer(db,rev)
    check(token==body.get('buffer',0),'另一窗口已更新暂存，请保留当前内容并重新核对。')
    updates={} if body.get('clear') is True else clean(body.get('changes'),FIELDS)
    if not body.get('clear'):
        updates={**{k:v for k,v in values.items() if k in PRIVATE},**updates}
    updates={k:v for k,v in updates.items() if old.get(k,'')!=v}
    stamp=time.time()
    token+=1
    db.execute("delete from previews where revision=? and kind='submit'",(rev,))
    db.execute('insert or replace into buffers values(?,?,?,?,?)',(rev,base,token,seal(dict(id=rev,base=base,serial=token,changes=updates)),stamp))
    return dict(id=rev,buffer=token,updated=stamp,count=len(updates))

def restore_values(db,rev,old,body):
    from .materials import FIELDS,PRIVATE
    values,base,token,_=get_buffer(db,rev)
    check(token==body.get('buffer',0),'暂存内容已变化，请核对最新资料。')
    supplied=body.get('restore')
    if supplied:
        check(not values,'请先保存或撤销未完成的编辑。')
        check(isinstance(supplied,dict),'恢复范围无效')
        data=clean(load_record(db,rev,supplied),FIELDS)
        return {k:data.get(k,'') for k in FIELDS},True
    updates=clean(body.get('changes'),FIELDS)
    return {**{k:v for k,v in values.items() if k in PRIVATE},**updates},False
