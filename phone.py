"""A dedicated, non-interactive phone. Never select an attached physical device."""
import subprocess, argparse, os, time, re, json
from pathlib import Path
from agent import require

NAME='FlowPhone'
def ensure(studio,home,device,log,name=NAME):
    require(name in ('FlowPhone','FlowStore'),'unknown isolated device')
    root=Path(studio)
    emulator=root/'tools/emulator/Emulator.exe'
    hdc=root/'sdk/default/openharmony/toolchains/hdc.exe'
    require(re.fullmatch(r'127\.0\.0\.1:1[0-5]\d{3}',device),'Only dedicated loopback simulator')
    home=Path(home).resolve()
    log=Path(log); log.mkdir(exist_ok=True,parents=True)
    def run(*args):
        p=subprocess.run([str(x) for x in args],capture_output=True,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW)
        txt=(p.stdout+p.stderr).decode('utf-8',errors='replace').strip()
        require(p.returncode==0,txt[-600:])
        return txt
    instance=['-instancePath',home]
    if not (home/name/'config.ini').is_file():
        home.mkdir(parents=True,exist_ok=True)
        screen=['-screen','1080 1920 400 5.5'] if name=='FlowStore' else []
        message=run(emulator,'-create',name,'-deviceType','phone','-osVersion','HarmonyOS 7.0.0(26.0.0)',*instance,
                    '-imageRoot',Path(os.environ['LOCALAPPDATA'])/'Huawei/Sdk','-memory','3','-hotBoot','false',*screen)
        require('success' in message.lower(),'emulator provision failed '+message)
    def details():
        rows=json.loads(run(emulator,'-list','-details',*instance))
        return next(r for r in rows if r['name']==name and Path(r['instancePath']).resolve()==home/name)
    def online():
        return device in run(hdc,'list','targets').split()
    row=details()
    if name=='FlowStore':
        require((int(row['hw.lcd.single.width']),int(row['hw.lcd.single.height']))==(1080,1920),'store resolution unavailable')
    require(row['deviceType']=='phone' and row['hw.cpu.arch']=='x86_64','not an x86 phone emulator')
    if str(row['isRunning']).lower()!='true':
        require(not online(),'dedicated HDC address already occupied')
        with (log/'boot.log').open('ab') as f:
            proc=subprocess.Popen([str(emulator),'-start',name,*instance,'-noWindow','-hdcPort',device.split(':')[1],'-bootMode','coldboot'],
                     creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP,
                     stdout=f,stderr=f,stdin=subprocess.DEVNULL)
    port=device.split(':')[1]
    for tick in range(60):
        if tick % 5 == 2 and not online():
            run(hdc,'tconn',device)
        if online():
            row=details()
            lines=[l.split() for l in run('netstat.exe','-ano','-p','TCP').splitlines()]
            pids={l[-1] for l in lines if len(l)==5 and l[1]==device and l[2]=='0.0.0.0:0'}
            require(len(pids)==1 and str(row['isRunning']).lower()=='true','No unique emulator listener')
            pid=pids.pop()
            require(pid.isdigit(),'invalid PID')
            cmd="Get-CimInstance Win32_Process -Filter 'ProcessId="+pid+"' | Select-Object ExecutablePath,CommandLine | ConvertTo-Json -Compress"
            proc=json.loads(run('powershell.exe','-NoProfile','-NonInteractive','-Command',cmd))
            line=proc['CommandLine'].replace('"','').lower()
            require(Path(proc['ExecutablePath']).resolve()==emulator.resolve() and
                    all(' '+flag.lower()+' ' in ' '+line+' ' for flag in
                        ['-start '+name,'-instancePath '+str(home),'-hdcPort '+port,'-noWindow']),'listener belongs to another device')
            if (run(hdc,'-t',device,'shell','param','get','const.product.model')=='emulator'
                and run(hdc,'-t',device,'shell','param','get','ohos.boot.time.bootanimation.finished').isdigit()
                and run(hdc,'-t',device,'shell','param','get','bootevent.boot.completed')=='true'
                and run(hdc,'-t',device,'shell','pidof','com.ohos.sceneboard').isdigit()):
                out={k:row[k] for k in ['name','deviceType','productModel','os.osVersion','os.softwareVersion','hw.cpu.arch','hw.hdc.port','isRunning']}
                out.update(listener_pid=pid,device=device,headless=True,boot_completed=True,
                           width=int(row['hw.lcd.single.width']),height=int(row['hw.lcd.single.height']))
                return out
        time.sleep(2)
    raise RuntimeError('Emulator not ready. Check boot.log')
