"""Read signed, single-entry HarmonyOS releases without invoking generation or signing."""
from contextlib import contextmanager
from pathlib import Path
import io,json,os,re,subprocess,tempfile,threading,time,zipfile
from .core import (Problem,check,digest,encode,location,new_id,pid,read,rid,seal,text,unseal,
                   verify_file,projection,binding)

LIMIT=128*1024*1024
SCOPE='当前只接收普通应用的单 entry HAP、无额外权限的 Release 发行包。'
MISSING='尚缺此包的独立功能验收、静态检查覆盖、开发者授权及华为正式草稿绑定。'

def safe_members(z):
    entries=z.infolist()
    check(0<len(entries)<=4096 and sum(i.file_size for i in entries)<=2*LIMIT,'包内文件数量或展开大小超出限制')
    keys=set()
    for item in entries:
        name=item.filename
        key=name.rstrip('/').casefold()
        check(key and key not in keys and not name.startswith('/') and '\\' not in name and ':' not in name
              and '..' not in name.split('/') and not item.flag_bits&1 and item.compress_type in (0,8)
              and (item.external_attr>>16)&0o170000!=0o120000,'应用包包含重复、加密或不安全的文件名')
        keys.add(key)

def parse(path):
    from native import inspect_app
    try:
        with zipfile.ZipFile(path) as z:
            safe_members(z)
            names=[i for i in z.namelist() if i.lower().endswith('.hap')]
            check(len(names)==1 and 'pack.info' in z.namelist() and 'pac.json' in z.namelist()
                  and z.getinfo('pack.info').file_size<=2**20,SCOPE)
            obj=json.loads(z.read('pack.info'))['summary']
            a=obj['app'];m=obj['modules']
            check(a['bundleType']=='app' and len(m)==1 and m[0]['distro']['moduleType']=='entry'
                  and m[0]['distro']['moduleName']=='entry',SCOPE)
            bundle=text(a['bundleName'],'包名',3,127,r'[A-Za-z][a-zA-Z0-9_]*(?:\.[a-zA-Z0-9_]+)+')
            check(bundle==a['bundleName'] and not
                  bundle.casefold().startswith(('com.huawei.','com.ohos.')),'此包名受保护，不可导入')
            version=text(a['version']['name'],'版本名',1,64,r'[a-zA-Z0-9._+-]+')
            code=a['version']['code']
            check(type(code) is int and 0<code<2**31 and version==a['version']['name'],'应用版本无效')
            with zipfile.ZipFile(io.BytesIO(z.read(names[0]))) as h:
                safe_members(h)
                check(h.getinfo('module.json').file_size<=2**20 and h.testzip() is None,'HAP 内容无效')
                meta=json.loads(h.read('module.json'))
                check(meta['module']['type']=='entry' and meta['app'].get('buildMode')=='release'
                      and not meta['module'].get('requestPermissions') and type(meta['app']['versionCode']) is int,SCOPE)
        spec=dict(bundle=bundle,versionName=version,versionCode=code)
        hap,_=inspect_app(path,spec)
        return dict(**spec,hap=digest(hap))
    except Problem:raise
    except Exception:
        raise Problem('无法核对 .app 内外包名、版本及 Ark 字节码。请检查文件是否完整。'+SCOPE,400) from None

def inspect_signed(path,expected):
    """Reuse packaged release checks. The embedded public key never proves developer ownership."""
    from .verify_import import SIGNER,JBR,cert_checks,verify_profile_fields
    from native import filehash
    info=parse(path)
    ide=Path(os.environ.get('DEVECO_STUDIO_HOME',''))
    java=ide/'jbr/bin/java.exe';jar=ide/'sdk/default/openharmony/toolchains/lib/hap-sign-tool.jar'
    check(ide.is_absolute() and not str(ide).startswith('\\\\') and all(f.is_file() and filehash(f)==sha
          for f,sha in ((java,JBR),(jar,SIGNER))),'未找到匹配的验签工具。请设置 DEVECO_STUDIO_HOME 指向已安装的 DevEco Studio，核对工具版本后重启。')
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
    except ImportError:raise Problem('本机缺少读取证书所需的 cryptography，未接受此包。') from None
    sdk=[]
    with tempfile.TemporaryDirectory(prefix='hf-local-verify-') as temp:
        tmp=Path(temp);chain=tmp/'chain.cer';profile=tmp/'p.p7b';proof=tmp/'p.json'
        env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','TEMP','TMP','WINDIR','USERPROFILE','SYSTEMDRIVE')}
        for op,args in [('verify-app',['-inFile',path,'-outCertChain',chain,'-outProfile',profile]),
                        ('verify-profile',['-inFile',profile,'-outFile',proof])]:
            try:
                x=subprocess.run([java,'-jar',jar,op,*args],cwd=tmp,capture_output=True,timeout=60,env=env,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except (OSError,subprocess.TimeoutExpired):raise Problem('本机 SDK 验签未完成，请核对工具后重试。') from None
            check(x.returncode==0,'SDK 无法验证应用签名，请选择已签名的正式 .app。' if op=='verify-app' else 'SDK 无法核验发布 Profile。')
            sdk.append(dict(operation=op,exit=x.returncode,stdout=digest(x.stdout),stderr=digest(x.stderr)))
        try:
            data=read(proof);b=data['content']['bundle-info']
            app=text(b['app-identifier'],'App ID',2,40,r'[1-9][0-9]+')
            leaf=x509.load_pem_x509_certificate(b['distribution-certificate'].encode())
            spki=digest(leaf.public_key().public_bytes(Encoding.DER,PublicFormat.SubjectPublicKeyInfo))
            cert=cert_checks(chain,{'public_key_sha256':spki})
            verified=verify_profile_fields(data,dict(appId=app,bundleName=info['bundle']),cert)
        except Exception:raise Problem('证书链、有效期、正式发布用途或 Profile 与应用不匹配。'+SCOPE) from None
        check(filehash(path)==expected,'验签期间文件发生变化，请重新选择文件')
        return dict(**info,appId=app,signed=expected,cert=cert['certificate_sha256'],profile=filehash(profile),
                    validUntil=verified['valid_until'],tool=SIGNER,java=JBR,sdk=sdk,checked=time.time())

def existing(db,receipt):
    rev=rid(receipt['bundle'],receipt['versionCode'])
    row=db.execute('select * from revisions where id=?',(rev,)).fetchone()
    if not row:return None
    doc=json.loads(row['doc']);s=doc['spec']
    check(all(s[k]==receipt[k] for k in ('bundle','versionCode','versionName')),'同一版本码已有其他包名或版本名，未覆盖原记录')
    err='此版本已存在，签名包或证据不一致。请确认版本码，原资料没有改变。'
    if row['state']=='IMPORTED':
        check(all(doc['incoming'][k]==receipt[k] for k in ('signed','appId','hap','cert','profile')),err)
        verify_file(imported_path(db,receipt['signed']),receipt['signed'])
    else:
        raise Problem('这个版本属于研发项目，请保留其独立证据。可在另一工作区导入。')
    return dict(id=rev,name=s['name'],proof=bool(row['info'] and json.loads(row['info'])['independent']),
                linked=bool(row['remote']))

def imported_path(db,sha):
    root=Path(db.execute('pragma database_list').fetchone()['file']).parent
    folder=root/'imported'
    check(folder.resolve()==folder and re.fullmatch('[0-9a-f]{64}',sha),'不能使用该工作区的文件位置')
    return folder/(sha+'.app')

class Inbox:
    """Short-lived, bounded, per-service previews. Only an explicit import persists a new local .app."""
    def __init__(self):
        self.mutex=threading.Lock()
        self.items={}
    def expire(self):
        if self.items and self.mutex.acquire(False):
            try:
                self.items={k:v for k,v in self.items.items() if v[0]>time.monotonic()}
            finally:self.mutex.release()
    @contextmanager
    def locked(self):
        check(self.mutex.acquire(False),'另一个包正在核对，请稍后重试。')
        try:
            self.items={k:v for k,v in self.items.items() if v[0]>time.monotonic()}
            yield
        finally:self.mutex.release()
    def inspect(self,dbfile,data):
        from .core import connection
        check(0<len(data)<=LIMIT,'请使用 128 MB 以内的 .app',413)
        with self.locked():
            with tempfile.TemporaryDirectory(prefix='hf-incoming-') as tmp:
                path=Path(tmp)/'release.app';path.write_bytes(data)
                x=inspect_signed(path,digest(data))
            with connection(dbfile) as db:known=existing(db,x)
            key=new_id()
            if known:data=b''
            while len(self.items)>=6 or sum(len(v[2]) for v in self.items.values())+len(data)>LIMIT:
                self.items.pop(next(iter(self.items)))
            self.items[key]=(time.monotonic()+600,x,data,known)
            return dict(preview=key,package=x,existing=known)
    def accept(self,db,body):
        from .store import event
        key=text(body.get('preview'),'核对编号',32,32,'[0-9a-f]{32}')
        with self.locked():
            check(key in self.items,'本次预览已失效，请重新选择 .app 验签。')
            _,x,data,known=self.items[key]
            check(body.get('signed')==x['signed'] and time.time()<x['validUntil'] and body.get('localOnly') is True,
                  '包摘要或本机操作范围不一致，请重新核对。')
            rev=rid(x['bundle'],x['versionCode'])
            current=existing(db,x)
            if current:return dict(id=rev,reused=True)
            check(not known and data and digest(data)==x['signed'],'记录发生变化，请重新选择文件。')
            name=text(body.get('name'),'工作台显示名称',1,30)
            check(not re.search(r'[\\/:*?"<>|]',name),'请使用有效的工作台显示名称')
            project=pid(x['bundle'])
            prev=db.execute('select * from projects where id=?',(project,)).fetchone()
            check(not prev or (prev['name']==name and prev['bundle']==x['bundle']),'此包名已有项目，请使用原显示名称')
            check(not db.execute('select id from projects where id<>? and name=?',(project,name)).fetchone(),'此名称已关联另一包名，请更换工作台显示名称')
            if prev:
                for old in db.execute('select state,doc from revisions where project=?',(project,)):
                    check(old['state']=='IMPORTED','此包名已有研发项目。为保留原版本链，请选择其已封存的同版签名包。')
                    check(json.loads(old['doc'])['incoming']['appId']==x['appId'],'与早期版本的 App ID 不一致')
            path=imported_path(db,x['signed'])
            path.parent.mkdir(parents=True,exist_ok=True)
            if not path.exists():
                with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,suffix='.part') as f:
                    f.write(data);stage=Path(f.name)
                try:
                    verify_file(stage,x['signed'])
                    stage.rename(path)
                finally:stage.unlink(missing_ok=True)
            verify_file(path,x['signed'])
            stamp=time.time()
            if not prev:db.execute('insert into projects values (?,?,?,?)',(project,name,x['bundle'],stamp))
            doc=dict(spec=dict(name=name,bundle=x['bundle'],versionName=x['versionName'],versionCode=x['versionCode'],request=''),
                     model='',incoming=x)
            db.execute('insert into revisions values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (rev,project,x['versionCode'],1,'import-'+new_id(),None,encode(doc),'IMPORTED',None,None,None,None,None,stamp))
            event(db,rev,'import','已核对本机签名包 · '+x['signed'][:12]+'。'+MISSING)
            self.items.pop(key)
            return dict(id=rev,reused=False)
