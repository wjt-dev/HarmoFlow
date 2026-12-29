"""Transport exclusively via DevEco HDC / UiTest, each call tied to one emulator."""
from pathlib import Path
import re,time,subprocess,json
from agent import require,read,save,sha

class Device:
    def __init__(self,a,folder):
        self.exe=Path(a.studio)/'sdk/default/openharmony/toolchains/hdc.exe'
        self.serial=a.device
        self.out=folder
        self.trace=folder/'trace.jsonl'
        self.n=0
    def call(self,*args):
        t=time.time()
        r=subprocess.run([str(x) for x in [self.exe,'-t',self.serial,*args]],capture_output=True,
                         creationflags=subprocess.CREATE_NO_WINDOW,timeout=40)
        raw=(r.stdout+r.stderr).replace(b'\r',b'').decode('utf-8',errors='replace').strip()
        with self.trace.open('a',encoding='utf-8') as f:
            print(json.dumps(dict(start=t,elapsed_s=round(time.time()-t,3),device=self.serial,
                        args=list(map(str,args)),exit=r.returncode,output=raw[:460]),ensure_ascii=False),file=f)
        require(r.returncode==0 and '[Fail]' not in raw,'HDC error '+raw[:340])
        return raw
    def shell(self,*args):
        return self.call('shell',*args)
    def pull(self,remote,local):
        require(not local.exists(),'duplicate device receipt')
        self.call('file','recv',remote,local)
        require(local.is_file() and local.stat().st_size,'no device evidence')
    def dump(self,tag,bundle=None):
        self.n+=1
        remote='/data/local/tmp/hf-'+str(time.time_ns())+'.json'
        out=self.out/(tag+'.json')
        msg=self.shell('uitest','dumpLayout','-p',remote,*(['-b',bundle] if bundle else []))
        require('saved to' in msg.lower(),'layout unavailable: '+msg)
        self.pull(remote,out)
        return read(out)
    def photo(self,tag):
        path='/data/local/tmp/hf-'+str(time.time_ns())+'.png'
        require('saved' in self.shell('uitest','screenCap','-p',path).lower(),'no screenshot')
        self.pull(path,self.out/(tag+'.png'))
    def tap(self,attrs):
        xy=re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]',attrs['bounds'])
        require(xy and attrs.get('visible','true')!='false','not a visible target')
        l,t,r,b=map(int,xy.groups())
        require(l<r and t<b,'empty bounds')
        ret=self.shell('uitest','uiInput','click',str((l+r)//2),str((t+b)//2))
        require('No Error' in ret,'click failed: '+ret)
        time.sleep(.33)
def nodes(t):
    yield t.get('attributes',{})
    for c in t.get('children',[]): yield from nodes(c)
def pick(t,key):
    found=[x for x in nodes(t) if key in (x.get('id'),x.get('key')) and x.get('visible')!='false']
    require(len(found)==1,'expected a unique visible node: '+key+' got '+str(len(found)))
    return found[0]
