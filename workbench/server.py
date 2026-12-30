"""Windows-only loopback web application. A narrow asset/API allow-list, no filesystem gateway."""
import argparse
import hashlib
import hmac
import http.client
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit
import zipfile
from .core import (APP, PY, ROOT, PACKED, Problem, asset, check, check_engines, connection, digest, encode,
                   location, mutex, read, seal, unseal, verify_file, binding)
from . import store, vault, materials, incoming, corrections
from .worker import Worker, HarmonyRunner

STUDIO='HarmoFlow Studio'
BIND='127.0.0.1'
STATIC={'/studio.js':('studio.js','text/javascript; charset=utf-8'),
        '/studio.css':('studio.css','text/css; charset=utf-8'),
        '/symbol.svg':('symbol.svg','image/svg+xml'),
        '/licenses.txt':('licenses.txt','text/plain; charset=utf-8')}

def artifact(row,part):
    check(row['info'],'该版本没有已验证产物',404)
    d=location(row['run'])
    i=json.loads(row['info'])
    key=i['identity']
    check(binding(json.loads(row['doc']))==row['design_hash'] and
          digest((d/'contract.json').read_bytes())==key['spec'],'项目身份发生变化')
    if part=='icon':
        check(i['media'] and i.get('signed'),'没有对应的商店图标',404)
        p=d/'store'/'icon.png'
        verify_file(p,read(d/'store/assets.json')['files']['icon.png'])
        return 'image/png',p.read_bytes(),None
    if part.startswith('screen-'):
        n=int(part[7:])
        check(n<len(i['screenshots']),'没有此画面',404)
        shot=i['screenshots'][n]
        p=d/shot['file']
        check(p.resolve().is_relative_to(d) and p.suffix=='.png','无效截图来源')
        verify_file(p,shot['sha256'])
        return 'image/png',p.read_bytes(),None
    if part=='source':
        verify_file(d/'source.json',key['sourceManifest'])
        result=io.BytesIO()
        with zipfile.ZipFile(result,'w',zipfile.ZIP_DEFLATED) as z:
            for name,sha in read(d/'source.json')['files'].items():
                p=d/'project'/name
                check(p.resolve().is_relative_to(d/'project') and '..' not in Path(name).parts,'源码文件清单异常')
                verify_file(p,sha)
                z.writestr(name,p.read_bytes())
        return 'application/zip',result.getvalue(),'project.zip'
    if part=='logs':
        # Project only safe compiler milestones; never serve model stderr, env or entire raw files.
        b=read(d/'build.json')
        p=d/b['log']/'build.log'
        check(p.resolve().is_relative_to(d/'logs'),'构建日志目录不正确')
        verify_file(p,b['build_log'])
        log=p.read_text(encoding='utf-8').splitlines()
        lines=[x.strip()[:200] for x in log if re.search(r'BUILD SUCCESSFUL|Finished\s+:|UP-TO-DATE\s+:',x,re.I)
              and not re.search(r'[\\/@]|password|secret|token',x,re.I)]
        return 'application/json',encode(dict(sha=b['build_log'],lines=lines[-55:])),None
    files={'hap':('artifacts/entry.hap',key['hapSHA256'],'entry.hap'),
           'unsigned':('artifacts/release-unsigned.app',key['unsignedAppSHA256'],'release-unsigned.app'),
           'signed':('signed/release.app',i.get('signed'),'release.app')}
    check(part in files and files[part][1],'此产物暂不可用',404)
    name,sha,download=files[part]
    p=d/name
    verify_file(p,sha)
    return 'application/octet-stream',p.read_bytes(),download

class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()
    def handle_error(self,request,client_address):
        return
    def service_actions(self):
        super().service_actions()
        self.inbox.expire()

class Handler(BaseHTTPRequestHandler):
    server_version='HarmoFlow'
    sys_version=''
    protocol_version='HTTP/1.1'

    def log_message(self,*args):
        pass

    def head(self,status,mime,length=None,extra=None):
        self.send_response(status)
        for k,v in {'Content-Type':mime,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                    'X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Cross-Origin-Resource-Policy':'same-origin',
                    'Content-Security-Policy':"default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; font-src 'self'",
                    **(extra or {})}.items():
            self.send_header(k,v)
        if length is not None:
            self.send_header('Content-Length',str(length))
        self.end_headers()

    def send(self,obj,status=200,mime='application/json; charset=utf-8',extra=None):
        b=obj if isinstance(obj,bytes) else encode(obj)
        self.head(status,mime,len(b),extra)
        self.wfile.write(b)

    def refuse(self,code,message,field=None):
        self.close_connection=True
        detail={'code':str(code),'message':message}
        if field:detail['field']=field
        self.send({'error':detail},code)

    def guarded(self,write):
        self.connection.settimeout(20)
        try:
            host=self.server.server_address
            authority=f'{host[0]}:{host[1]}'
            check(self.headers.get_all('Host')==[authority] and self.client_address[0]==BIND and
                  not self.headers.get('Transfer-Encoding'),'仅限本机访问',403)
            u=urlsplit(self.path)
            check(not u.scheme and not u.netloc and len(self.path)<=2048,'请求地址不正确',400)
            path=u.path
            if path=='/health' and not write:
                return self.send(dict(name=STUDIO,build=self.server.build,workspace=self.server.workspace))
            if path=='/shutdown' and write:
                check(hmac.compare_digest(self.headers.get('X-Local-Stop',''),self.server.keys['stop']),
                      '仅本机启动器可以停止服务',403)
                with self.server.control,connection(self.server.dbfile) as db:
                    check(not store.summary(db)['active'],'当前仍有活动任务')
                    self.server.stopping=True
                self.send({'stopping':True})
                threading.Thread(target=self.server.shutdown,daemon=True).start()
                return
            if path=='/' and not write:
                html=asset('ui/dist/index.html').replace(b'__HF_CSRF__', self.server.keys['csrf'].encode())
                return self.send(html,mime='text/html; charset=utf-8',
                    extra={'Set-Cookie':self.server.cookie+'='+self.server.keys['cookie']+'; Path=/; HttpOnly; SameSite=Strict'})
            if path in STATIC and not write:
                name,mime=STATIC[path]
                return self.send(asset('ui/dist/'+name),mime=mime)
            cookie=SimpleCookie(self.headers.get('Cookie',''))
            check(self.server.cookie in cookie and hmac.compare_digest(cookie[self.server.cookie].value,self.server.keys['cookie']),
                  '本机会话已失效，请重新打开工作台',403)
            check(self.headers.get('Sec-Fetch-Site','same-origin') in ('same-origin','none') and
                  self.headers.get('Origin','http://'+authority)=='http://'+authority,'来源不匹配',403)
            if write:
                check(not self.server.offline or path in ('/api/materials/check','/api/materials/contacts','/api/buffer','/api/reconcile',
                      '/api/actions/diff','/api/actions/save','/api/actions/recheck'),
                      '当前为离线复核，仅能核对意见和本机资料。',403)
                binary=path=='/api/import/inspect'
                check(self.headers.get('Origin')=='http://'+authority and self.headers.get('X-HarmoFlow')=='studio'
                      and hmac.compare_digest(self.headers.get('X-CSRF',''),self.server.keys['csrf'])
                      and self.headers.get_content_type()==('application/octet-stream' if binary else 'application/json')
                      and len(self.headers.get_all('Content-Length') or [])==1,'请求未通过本地来源校验',403)
                length=int(self.headers.get('Content-Length','-1'))
                if binary:
                    check(0<length<=incoming.LIMIT,'请使用 128 MB 以内的 .app',413)
                    check(self.server.transfer.acquire(False),'已有应用包正在传入，请稍后重试。')
                    try:
                        blob=self.rfile.read(length)
                        check(len(blob)==length,'应用包传输不完整')
                        return self.send(self.server.inbox.inspect(self.server.dbfile,blob))
                    finally:self.server.transfer.release()
                check(0<length<=131072,'请求体大小异常',413)
                data=json.loads(self.rfile.read(length))
                return self.post(path,data)
            return self.get(path,parse_qs(u.query))
        except (BrokenPipeError, ConnectionResetError,ConnectionAbortedError,TimeoutError):
            self.close_connection=True
        except Problem as exc:
            self.refuse(exc.code,str(exc),exc.field)
        except (KeyError,ValueError,TypeError,IndexError):
            self.refuse(400,'输入格式或证据不完整，操作已停止')
        except Exception as exc:
            self.refuse(500,'工作台无法完成本次操作，请核对本地记录 · '+type(exc).__name__)

    def do_GET(self):
        self.guarded(False)
    def do_POST(self):
        self.guarded(True)

    def post(self,path,body):
        if path in ('/api/materials/check','/api/materials/contacts'):
            with connection(self.server.dbfile) as db:
                db.execute('pragma query_only=on')
                state=materials.contacts(db,body) if path.endswith('/contacts') else materials.check_edit(db,body)
            return self.send(state)
        if path=='/api/buffer':
            check(isinstance(body,dict),'暂存格式错误',400)
            with self.server.control,connection(self.server.dbfile,True) as db:
                check(not self.server.stopping,'服务正在退出')
                response=vault.autosave(db,body)
            return self.send(response)
        if path=='/api/reconcile':
            check(isinstance(body,dict),'核对请求格式无效',400)
            with self.server.control,connection(self.server.dbfile,True) as db:
                receipt=store.reconcile(db,body.get('requestKey'))
            return self.send(receipt)
        check(re.fullmatch('/api/actions/[a-z]+',path),'没有这个操作',404)
        verb=path.rsplit('/',1)[-1]
        check(verb in ('model','stop','create','import','revision','diff','save','design','brief','confirm','build','audit','recheck'),
              '本地版未开放此操作，不会连接发布账户。',403)
        with self.server.control:
            check(not self.server.stopping,'服务正在退出，请重新启动')
            with connection(self.server.dbfile,True) as db:
                answer=store.request(db,verb,body,inbox=self.server.inbox)
        self.server.worker.kick()
        self.send(answer)

    def get(self,path,query):
        if path=='/api/options':
            return self.send(vault.OPTIONS)
        backup=re.fullmatch(r'/api/projects/([a-f0-9]{20}-[0-9]{1,10})/backup/([0-9]{1,8})',path)
        if backup:
            with self.server.control,connection(self.server.dbfile) as db:
                file=vault.checkpoint(db,backup[1],int(backup[2]))
            return self.send(file.read_bytes(),mime='application/octet-stream',
                extra={'Content-Disposition':'attachment; filename="HarmoFlow-'+backup[1]+'-'+backup[2]+'.hfd"'})
        if path=='/api/events':
            cursor=int(self.headers.get('Last-Event-ID',query.get('after',['0'])[0]))
            return self.events(cursor)
        with connection(self.server.dbfile) as db:
            if path=='/api/projects':
                return self.send(dict(**store.summary(db),build=self.server.build))
            match=re.fullmatch(r'/api/projects/([a-f0-9]{20}-[0-9]{1,10})(?:/(icon|screen-[0-9]{1,2}|hap|unsigned|signed|source|logs))?',path)
            check(match,'页面不存在',404)
            rev,part=match.groups()
            if not part:
                return self.send(store.detail(db,rev))
            row=store.row_for(db,rev)
            mime,data,name=artifact(row,part)
            headers={'Content-Disposition':'attachment; filename="'+rev+'-'+name+'"'} if name else {}
            return self.send(data,mime=mime,extra=headers)

    def events(self,cursor):
        self.close_connection=True
        self.head(200,'text/event-stream; charset=utf-8',extra={'Connection':'close','X-Accel-Buffering':'no'})
        self.wfile.write(b'retry: 1800\n: connected\n\n')
        self.wfile.flush()
        while not self.server.stopping:
            with self.server.worker.changed:
                with connection(self.server.dbfile) as db:
                    rows=db.execute('select seq,revision,phase from events where seq>? order by seq limit 100',(cursor,)).fetchall()
                if not rows:
                    self.server.worker.changed.wait(12)
            if not rows:
                self.wfile.write(b': heartbeat\n\n')
            for r in rows:
                cursor=r['seq']
                self.wfile.write(b'id: '+str(cursor).encode()+b'\nevent: update\ndata: '+encode(dict(r))+b'\n\n')
            self.wfile.flush()

def workspace(profile):
    return digest((str(ROOT).casefold()+'\n'+profile).encode())[:18]

def main():
    a=argparse.ArgumentParser(description=STUDIO)
    a.add_argument('command',choices=['start','serve','stop','status'],nargs='?',default='start')
    a.add_argument('--port',type=int,default=17890)
    a.add_argument('--profile',default='local')
    a.add_argument('--dry-run',action='store_true')
    args=a.parse_args()
    check(os.name=='nt' and sys.version_info>=(3,11) and 1024<=args.port<=65535 and
          re.fullmatch(r'[a-z0-9-]{1,24}',args.profile),'需要 Windows 11、Python 3.11 或更高版本及有效的端口与配置名')
    key=workspace(args.profile)
    root=Path(os.environ['LOCALAPPDATA'])/'HarmoFlow-Local'/'studio-v1'/key
    dbfile=root/'studio.sqlite'
    keys=root/'session.dpapi'
    build=digest(APP.read_bytes())
    url='http://'+BIND+':'+str(args.port)+'/'
    check_engines()
    if args.dry_run:
        print(json.dumps(dict(url=url,workspace=key,build=build,command=args.command,writes=False)))
        return
    def probe(stop=False):
        conn=http.client.HTTPConnection(BIND,args.port,timeout=2)
        try:
            if stop:
                conn.request('POST','/shutdown',headers={'X-Local-Stop':unseal(keys.read_bytes())['stop']})
            else:
                conn.request('GET','/health')
            res=conn.getresponse()
            data=json.loads(res.read(4096))
            check(res.status==200,'服务拒绝该操作，可能有活动任务')
            return data
        except (OSError,http.client.HTTPException):
            return {}
        finally:
            conn.close()
    if args.command!='serve':
        live=probe()
        check(not live or live.get('name')==STUDIO and live.get('workspace')==key,'端口被另一个工作区使用')
        if args.command=='stop':
            if live:
                check(probe(True).get('stopping'),'未能确认停止')
                for _ in range(40):
                    if not probe():break
                    time.sleep(.15)
                check(not probe(),'未能核实服务退出')
            print(json.dumps(dict(stopped=True)))
            return
        if not live and args.command=='start':
            check(PACKED,'启动器需要已打包的工作台')
            exe=PY.with_name('pythonw.exe')
            root.mkdir(parents=True,exist_ok=True)
            with (root/'service.log').open('ab') as log:
                proc=subprocess.Popen([str(exe if exe.exists() else PY),'-I','-B','-X','utf8',str(APP),
                    'serve','--profile',args.profile,'--port',str(args.port)],cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW,
                    stdin=subprocess.DEVNULL,stdout=log,stderr=log,close_fds=True)
            for _ in range(100):
                time.sleep(.18)
                live=probe()
                if live or proc.poll() is not None:break
            check(live and live.get('workspace')==key,'未能启动，检查已占用端口与用户数据目录中的 service.log')
        check(not live or live.get('build')==build,'本机还有旧版服务，请用同一目录中的停止入口退出后重新启动')
        print(json.dumps(dict(running=bool(live),url=url,build=build,workspace=key)))
        return
    with mutex('hf-studio-workspace-'+key),Server((BIND,args.port),Handler) as server:
        server.offline=args.profile=='demo' or args.profile.startswith('demo-')
        store.init(dbfile,offline=server.offline)
        if not keys.exists():
            with keys.open('xb') as f:
                f.write(seal({k:secrets.token_hex(32) for k in ('cookie','csrf','stop')}))
        server.cookie='HFS'+str(args.port)
        server.keys=unseal(keys.read_bytes())
        server.dbfile=dbfile
        server.build=build
        server.workspace=key
        server.control=threading.Lock()
        server.inbox=incoming.Inbox()
        server.transfer=threading.Lock()
        server.stopping=False
        server.worker=Worker(dbfile,runner=HarmonyRunner(key))
        if not server.offline:server.worker.thread.start()
        try:
            server.serve_forever(poll_interval=.2)
        finally:
            server.stopping=True
            server.worker.stop.set()
            server.worker.kick()
            if not server.offline:server.worker.thread.join(2)
