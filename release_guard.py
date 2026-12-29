"""Check a local candidate and report missing release facts. This module cannot submit an app."""
from pathlib import Path
from agent import require,read,sha,save
from native import check,filehash
from verify_ui import audit
from quality import audit_quality
import struct
def dimensions(p):
    buf=p.read_bytes()
    require(buf.startswith(b'\x89PNG\r\n\x1a\n') and buf[12:16]==b'IHDR','not a PNG')
    return struct.unpack('>II',buf[16:24])


from review import canon
import json,re,time,os

def verify_seals(d,b):
    root=d.parent.parent
    selected=[]
    for f in (root/'evidence').glob('*.seal.json'):
        record=read(f)
        if record['run']!=d.name:continue
        require((record['app'],record['hap'],record['commit'])==(b['app'],b['hap'],b['commit']),'wrong acceptance candidate')
        for rel,digest in record['files'].items():
            p=(root/rel).resolve()
            require(p.is_relative_to(root.resolve()) and filehash(p)==digest,'sealed evidence changed: '+rel)
        receipt=root/'evidence'/record['case']/'receipt.json'
        obj=read(receipt)
        require(obj['status']=='ACCEPTED' and obj['can_claim_complete'] is True
                and obj['artifact_sha256']==b['hap'] and obj['records'][0]['trial']==record['trial'],'no independent G2–G5 receipt')
        selected.append({'case':record['case'],'seal':filehash(f),'receipt':filehash(receipt),'trial':record['trial']})
    return selected

def assets(d,b):
    p=d/'store'
    if not (p/'assets.json').exists():return None
    obj=read(p/'assets.json')
    require(obj['source']==b['source'] and obj['app']==b['app'] and obj['hap']==b['hap']
        and obj['sdk_build_hash']==read(d/'artifacts/module.json')['module']['buildHash'],'asset provenance mismatch')
    require(obj['origin']=='EMULATOR_SCREEN_CAPTURE','unsupported screenshot source')
    files=obj['files']
    require('icon.png' in files and len(obj['recipe']['photos'])==len(files)-1,'incomplete media list')
    seen=set()
    for name,h in files.items():
        require(re.fullmatch(r'(?:icon|\d{2})\.png',name),'unexpected media filename')
        picture=p/name
        require(filehash(picture)==h,'store asset changed')
        if name=='icon.png':
            require(dimensions(picture) in [(216,216),(1024,1024)] and picture.stat().st_size<=3145728,'icon spec')
        else:
            require(dimensions(picture)==(1080,1920) and picture.stat().st_size<=5242880,'invalid phone screenshot')
            seen.add(h)
    require(3<=len(seen)==len(files)-1<=10,'invalid or duplicate screenshots')
    return {'manifest':filehash(p/'assets.json'),'screenshots':len(seen),'icon':files['icon.png'],'size':'1080x1920'}

def local(d):
    t=read(d/'contract.json')
    from flow import contract
    contract(t['spec'],t['checks'])
    b=check(d,t)
    q=audit_quality(d)
    ui=audit(d,t,b)
    seals=verify_seals(d,b)
    identity={'bundleName':t['spec']['bundle'],'versionCode':t['spec']['versionCode'],'versionName':t['spec']['versionName'],
              'sourceCommit':b['commit'],'sourceManifest':b['source'],'spec':b['contract'],
              'unsignedAppSHA256':b['app'],'hapSHA256':b['hap'],'sdkBuildHash':read(d/'artifacts/module.json')['module']['buildHash'],
              'lintSHA256':filehash(d/'quality.json'),'verificationSHA256':filehash(d/'verification.json')}
    return {'identity':identity,'static':q,'ui':ui,'independent':seals,'local_digest':sha(canon(identity))}
