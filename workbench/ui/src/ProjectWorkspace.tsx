// Derived from Appkin (Apache-2.0). Modified for HarmoFlow on 2026-12-29.
// Pinned sources and changes are listed in workbench/THIRD_PARTY.md.
import {Picker} from "./Picker"
import {Create} from "./Creation"
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Activity, AlertTriangle, FileInput, ArrowLeft, ArrowRight, Blocks, BookOpen, Check, ChevronDown, CircleHelp, Cpu, FileStack, Laptop, Layers, LoaderCircle, Menu, Plus, Radio, Settings2, Sparkles, X } from "lucide-react";
import type { Act, Context, Group, Overview, Project, Tab } from "../shared/contracts";
import { api, ApiError, projectUrl } from "./api";
import { subscribe } from "./events";
import { active, Alert, Copy, Modal, ProjectIcon, StatusBar, tabs, DialogError } from "./common";
import { Home, Build, Design } from "./Workflow";
import { ImportPackage, Imported } from "./ImportPackage";
import { Materials, Review } from "./Release";
import { Profile } from "./Providers";
import { Appearance, DisplayInfo } from "./Preferences";
import { GuideButton, stopGuide } from "./Guide";

type Popup="import"|"create"|"revision"|"model"|"help"|""
type Reply={id?:string;case?:string;reused?:boolean;prepared?:string;canSubmit?:boolean;job?:string;model?:string;saved?:boolean;designHash?:string;stopped?:boolean;briefSaved?:boolean}
const pendingStore='hf.outstanding'
function validReply(verb:string,data:Reply,id:string){
  if(verb==='model')return !!data.model
  if(!data.id||!(/^[a-f0-9]{20}-[0-9]{1,10}$/).test(data.id))return false
  if(verb==='create'||verb==='revision'||verb==='import')return true
  if(data.id!==id)return false
  if(verb==='reviewfile')return /^[a-f0-9]{64}$/.test(data.case||"")&&typeof data.reused==="boolean"
  if(verb==='recheck')return /^[a-f0-9]{64}$/.test(data.case||"")&&/^[a-f0-9]{64}$/.test(data.prepared||"")&&data.canSubmit===false
  if(verb==='save')return data.saved===true
  if(verb==='brief')return data.briefSaved===true
  if(verb==='stop')return data.stopped===true
  if(verb==='confirm')return !!data.designHash
  return !!data.job
}
const stored="harmoflow.selection"
function selection(){
  const q=new URLSearchParams(location.search)
  let id=q.get('project'),tab=q.get('view')
  try{if(!id){const s=JSON.parse(localStorage.getItem(stored)||'{}');id=s.id;tab=s.tab}}catch{}
  return {remembered:!q.get("project")&&!!id,id:id||"",tab:(tab && Object.keys(tabs).includes(tab)?tab:'home') as Tab}
}
function historyReplace(id:string,tab:Tab){
  history.replaceState(null,'','/?project='+encodeURIComponent(id)+'&view='+tab)
  try{localStorage.setItem(stored,JSON.stringify({id,tab}))}catch{}
}
export default function ProjectWorkspace(){
  const initial=useRef(selection())
  const destination=useRef<{id:string;tab:Tab}|null>(null)
  const welcome=useRef(!initial.current.id&&!initial.current.tab?.includes("store"))
  const [project,setProject]=useState<Project|null>(null),[overview,setOverview]=useState<Overview|null>(null)
  const [tab,setTab]=useState<Tab>(initial.current.tab),[error,setError]=useState(""),[loading,setLoading]=useState(true)
  const [posting,setPosting]=useState(false),[online,setOnline]=useState(false),[popup,setPopup]=useState<Popup>("")
  const [note,setNote]=useState(""),[menu,setMenu]=useState(false),[message,setMsg]=useState("")
  const lock=useRef(false),projectId=useRef<string>(initial.current.id),main=useRef<HTMLElement>(null)
  const epoch=useRef(0),edited=useRef(false),cursor=useRef(0),notice=useRef(0)
  const focusAfterLoad=useRef<{id:string;field:string}|null>(null)
  const [stream,setStream]=useState(0)
  const [slow,showSlow]=useState(false)
  useEffect(()=>{
    if(!loading){showSlow(false);return}
    const t=window.setTimeout(()=>showSlow(true),190)
    return ()=>clearTimeout(t)
  },[loading])
  const [pending,setPending]=useState<null|{go:()=>void}>(null)
  const outstanding=useRef("")
  const mark=(key:string)=>{
    outstanding.current=key
    try{if(key)sessionStorage.setItem(pendingStore,key);else sessionStorage.removeItem(pendingStore)}catch{}
  }
  const reconcile=async(key:string)=>{
    const answer=await api<{recorded:boolean;result:Reply|null;cancelled:boolean}>("/api/reconcile",{requestKey:key})
    if((answer.recorded===true&&answer.result)||(answer.recorded===false&&answer.cancelled===true)){
      mark("")
      return answer.result
    }
    throw new Error("上次请求尚未核对。已保留请求号，未重发。")
  }
  const notify=(value:string)=>{setMsg(value);clearTimeout(notice.current);notice.current=window.setTimeout(()=>setMsg(""),3800)}
  const beforeMove=useRef<(()=>Promise<boolean>)|undefined>(undefined)
  const gate=(move:()=>void)=>{
    if(lock.current)return
    if(edited.current&&beforeMove.current){
      lock.current=true
      void beforeMove.current().then(safe=>{if(safe)move()}).catch(()=>setError("暂存未确认，已留在原页。请核对本机连接或暂存版本。")).finally(()=>{lock.current=false})
      return
    }
    if(edited.current){setPending({go:move});return}
    move()
  }
  const dirty=useCallback((v:boolean,flush?:()=>Promise<boolean>)=>{edited.current=v;beforeMove.current=flush},[])
  const refresh=useCallback(async()=>{
    const req=++epoch.current
    const index=await api<Overview>("/api/projects")
    if(req!==epoch.current)return
    cursor.current=index.cursor
    setOverview(index)
    const versions=index.projects.flatMap(g=>g.revisions)
    const first=(index.offlineReview?versions.find(r=>r.bound)?.id:"")||versions[0]?.id
    let id=projectId.current||first
    if(id&&!versions.some(r=>r.id===id)){
      // A remembered selection is local to the previous copy. Never redirect an explicit link or an active edit.
      if(!initial.current.remembered||destination.current||edited.current){
        setProject(null);setLoading(false);setError("这个工作区没有指定的版本。请核对打开的目录，或选择这里已有的应用。")
        return
      }
      try{localStorage.removeItem(stored)}catch{}
      welcome.current=true
      projectId.current=""
      id=first
      if(id){
        destination.current={id,tab:index.offlineReview?"review":"home"}
        notify("上次查看的版本不在这个工作区，已打开本地项目概览。")
      }
    }
    initial.current.remembered=false
    if(!id){setProject(null);setLoading(false);return}
    if(index.offlineReview&&!destination.current&&!projectId.current){destination.current={id,tab:"review"}}
    projectId.current=id
    const value=await api<Project>(projectUrl(id))
    if(req!==epoch.current||projectId.current!==value.id)return
    if(destination.current?.id===value.id){
      const next=value.incoming&&["design","build"].includes(destination.current.tab)?"home":destination.current.tab
      destination.current=null
      setTab(next);historyReplace(value.id,next)
      window.scrollTo({top:0,behavior:"instant"})
    }
    if(index.offlineReview)setTab(t=>{if(t==="store"||t==="review")return t;return "review"})
    if(value.incoming)setTab(t=>["design","build"].includes(t)?"home":t)
    setProject(current=>current?.id===value.id&&current.version>value.version?current:value)
    setLoading(false)
    return value
  },[])
  const openProject=useCallback(async(id:string,next:Tab="home")=>{
    stopGuide()
    projectId.current=id;destination.current={id,tab:next}
    setLoading(true);setError("");setMenu(false)
    try{return await refresh()}catch(e){
      if(projectId.current!==id)return
      setProject(null);setTab(next);setError((e as Error).message);setLoading(false)
    }
  },[refresh])
  useEffect(()=>{
    let timer=0,cancelled=false
    const connect=async()=>{
      try{
        await refresh()
        if(cancelled)return
        if(timer)setError("")
        setStream(1)
        let k=""
        try{k=sessionStorage.getItem(pendingStore)||""}catch{}
        if(k){
          outstanding.current=k
          if(await reconcile(k))notify("已找回上次操作的本机回执")
          else setError("上次请求尚未入队，已在本机取消。请确认后再操作。")
        }
      }catch(e){
        if(cancelled)return
        setError((e as Error).message);setLoading(false)
        timer=window.setTimeout(connect,4500)
      }
    }
    void connect()
    const before=(e:BeforeUnloadEvent)=>{if(edited.current){e.preventDefault();e.returnValue=true}}
    window.addEventListener('beforeunload',before)
    return ()=>{cancelled=true;clearTimeout(timer);window.removeEventListener('beforeunload',before)}
  },[refresh])
  useEffect(()=>{
    if(!stream)return
    let timer=0,probe=0
    const update=()=>{clearTimeout(timer);timer=window.setTimeout(()=>refresh().catch(e=>setError(e.message)),65)}
    const cancel=subscribe(cursor.current,update,ok=>{
      setOnline(ok)
      if(ok){clearInterval(probe);probe=0}
      else if(!probe)probe=window.setInterval(()=>refresh().then(()=>setStream(s=>s+1)).catch(()=>{}),4500)
    })
    return ()=>{clearTimeout(timer);clearInterval(probe);cancel()}
  },[stream,refresh])
  const navigate=(next:Tab)=>{if(loading||next===tab)return;gate(()=>{
    // An encrypted autosave changes its own cursor without advancing the design version.
    if(next==="store"||tab==="store"||next==="review"){void openProject(projectId.current,next);return}
    setTab(next);historyReplace(projectId.current,next);setMenu(false);setError("");window.scrollTo({top:0})
  })}
  const switchTo=(id:string)=>{if(!project||id!==projectId.current)gate(()=>void openProject(id,overview?.offlineReview?"review":project?.id.split("-")[0]===id.split("-")[0]?tab:"home"))}
  const returnToVersion=useRef("")
  const pickVersion=(id:string)=>{
    returnToVersion.current=id
    switchTo(id)
  }
  useLayoutEffect(()=>{
    if(loading||returnToVersion.current!==project?.id)return
    // The React page removes inert before Vue commits the enabled combobox.
    // Only restore if the user hasn't moved elsewhere during that hand-off.
    const id=returnToVersion.current
    const frame=requestAnimationFrame(()=>{
      if(returnToVersion.current!==id||projectId.current!==id)return
      returnToVersion.current=""
      const input=document.getElementById("version-picker")
      if(input&&!input.closest("[inert]")&&!input.matches(":disabled")&&document.activeElement===document.body)
        input.focus({preventScroll:true})
    })
    return ()=>cancelAnimationFrame(frame)
  },[loading,project?.id])
  const act:Act=async(verb,data={},go,onError)=>{
    if(lock.current||loading||!overview)return
    if(!["model","create","import"].includes(verb)&&(!project||project.id!==projectId.current)){setError("版本切换尚未完成，请重新选择。");return}
    lock.current=true;setPosting(true);setError("")
    const id=projectId.current
    try{
      if(outstanding.current){
        const receipt=await reconcile(outstanding.current)
        await refresh()
        const message=receipt?"已找回上次操作的回执。请先查看最新状态。":"上次未入队的请求已撤销，本次未发起新操作。"
        if(onError)onError({message});else setError(message)
        return
      }
      const key=crypto.randomUUID()
      const payload={...data,requestKey:key,...(project&&!["create","model","import"].includes(verb)?{id:project.id,expectedVersion:project.version}:{})}
      let result:Reply
      mark(key)
      try{
        result=await api<Reply>("/api/actions/"+verb,payload)
        if(!validReply(verb,result,id))throw new Error("返回的项目或任务编号不完整")
      }catch(e){
        if(e instanceof ApiError&&e.status<500){mark("");throw e}
        const receipt=await reconcile(key)
        if(!receipt||!validReply(verb,receipt,id))throw new Error("未取得有效回执，未自动重发。请先核对任务与版本。")
        result=receipt
      }
      mark("")
      if(projectId.current!==id)return
      if(verb==="import"){edited.current=false;setPopup("");const opened=await openProject(result.id!,"store")
        if(opened?.id===result.id)notify("已打开对应版本 · 未上传或提交")
        else if(projectId.current===result.id)setError("签名包已在本机登记。打开版本失败，请从应用列表重新打开，无需再次导入。")
      }
      else if(verb==="create"||verb==="revision"){edited.current=false;setPopup("");await openProject(result.id!,go||"design");if(!result.job)notify("本版需求已保存，尚未调用模型")}
      else{
        if(go){edited.current=false;setTab(go);historyReplace(id,go)}
        await refresh()
      }
      if(verb==="reviewfile")notify(result.reused?"已载入过这条意见，保留原记录":"离线意见已核对，官方状态未改变")
      if(verb==="recheck")notify("已保存本机复核结果，未发起提审")
      if(result.saved)notify("已保存到本机")
      if(result.briefSaved)notify("已保存需求，没有启动模型")
      if(result.stopped)notify("已收到停止请求，请查看任务状态")
      if(result.model)notify("已保存新版本默认连接 · 未发起模型请求")
      if(result.job)notify("任务已入队，进度将自动更新")
      if(verb==="confirm")notify("本版设计已冻结")
      return result
    }catch(e){
      if(onError)onError(e as Error)
      else setError((e as Error).message)
      await refresh().catch(()=>undefined)
    }
    finally{lock.current=false;setPosting(false)}
  }
  const p=project
  const group=overview?.projects.find(g=>g.id===p?.project)
  const available=overview?.projects[0]
  const missing=!!overview&&!!projectId.current&&!overview.projects.some(g=>g.revisions.some(r=>r.id===projectId.current))
  const busy=posting||loading||active(p?.jobs[0])
  const revise=(n="")=>gate(()=>{setNote(n);setPopup("revision")})
  const locate=(field:string)=>{if(!p||busy||!overview?.fields.some(f=>f.key===field))return
    focusAfterLoad.current={id:p.id,field}
    navigate("store")
  }
  const consumeField=()=>{const dest=focusAfterLoad.current;focusAfterLoad.current=null;return dest?.id===p?.id?dest?.field||"":""}
  const ctx:Context|undefined=p&&overview?{p,summary:overview,locate,consumeField,selectVersion:switchTo,busy,act,goto:navigate,revise,notify,dirty}:undefined
  const close=()=>{setPopup("");setError("")}
  const errorBox=error&&<div role="alert" className="errorbar"><AlertTriangle size={16}/>{error}<button type="button" aria-label="关闭提示" onClick={()=>setError("")}><X size={15}/></button></div>
  return <div className="shell">
    <aside className={menu?"rail open":"rail"}>
      <div className="brand"><img width={33} height={33} src="/symbol.svg" alt=""/>HarmoFlow<button type="button" className="icon mobile" aria-label="关闭菜单" onClick={()=>setMenu(false)}><X/></button></div>
      {overview?.offlineReview?<div className="sandbox-stamp"><b>合成演练</b><small>仅本机 · 不连接华为</small></div>:<><button type="button" id="new-app" className="primary create-app" disabled={!overview||posting||loading} onClick={()=>gate(()=>setPopup("create"))}><Plus size={17}/>新建应用</button>
      <button type="button" id="import-app" className="secondary create-app" disabled={!overview||posting||loading} onClick={()=>gate(()=>{setError("");setPopup("import")})}><FileInput size={17}/>发布已有应用</button></>}
      <div className="rail-label">我的应用 <span>{overview?.projects.length||0}</span></div>
      <nav className="projects" aria-label="我的应用">{overview?.projects.map(g=>
        <div className="project-entry" key={g.id}><button type="button" aria-describedby={"count-"+g.id} id={"group-"+g.id} className={group?.id===g.id?"selected":""} aria-current={group?.id===g.id?"page":undefined}
          disabled={posting} onClick={()=>{setMenu(false);switchTo(g.revisions[0].id)}}>
          <ProjectIcon group={g}/><span><b>{g.name}</b></span>
          {overview.active.some(t=>g.revisions.some(v=>v.id===t.revision))?<LoaderCircle size={15} className="spin"/>:null}
        </button><small id={"count-"+g.id}>{g.revisions.length} 个版本</small></div>)}</nav>
      <div className="rail-end">
        <GuideButton topic="quick" id="quick-guide">快速导览</GuideButton>
        <button type="button" className="rail-link" onClick={()=>setPopup("help")}><CircleHelp size={17}/>使用说明</button>
        {!overview?.offlineReview&&<div className="project-entry tools"><button type="button" className="rail-link profile" id="settings" aria-describedby="model-hint" onClick={()=>setPopup("model")}><Cpu size={19}/><span><b>模型与工具</b></span><Settings2 size={16}/></button><small id="model-hint">{overview?.provider?.id||(overview?.codexEnabled?"Codex CLI":"模型未启用")}</small></div>}
      </div>
    </aside>
    {menu&&<button type="button" className="scrim" aria-label="收起菜单" onClick={()=>setMenu(false)}/>}
    <main ref={main}>
      <div className="topline"><button type="button" className="icon mobile" aria-label="项目菜单" onClick={()=>setMenu(true)}><Menu/></button>
        <div className="crumbs"><Blocks size={16}/>应用工作台<span>/</span><b>{p?.spec.name||"我的应用"}</b></div>
        <div className={"presence"+(online?"":" offline")}><i/>{online?"本机已连接":"正在连接本机"}</div>
        {!(p?.incoming&&tab==="home")&&<GuideButton topic={tab} id="tutorial"/>}
        <Appearance/>
      </div>
      <div className={"page"+(slow&&loading?" waiting":"")} aria-busy={loading} inert={loading&&!!p}>

      {!popup&&errorBox}
      {ctx&&p&&group&&overview?<>
        <header className="page-head">
          <div className="title-group"><ProjectIcon group={group} size={48}/><div><div className="row"><h1>{p.spec.name}</h1>{!overview.offlineReview&&<StatusBar p={p}/>}</div>
            <Copy value={p.spec.bundle}/></div></div>
          <div className="head-buttons">{!p.latest&&<span className="pill amber">历史版本</span>}<div className="version"><Layers size={16}/><Picker aria-label="切换版本" id="version-picker" value={p.id} disabled={posting||loading} onPick={pickVersion}>{group.revisions.map(v=><option key={v.id} value={v.id}>{v.name} · {v.code}{v.bound?" · 已绑定":""}</option>)}</Picker></div>
            {overview.offlineReview?<span className="pill amber replay-mode">合成演练 · 未提审</span>:p.incoming?<button type="button" className="secondary" disabled={busy} onClick={()=>gate(()=>setPopup("import"))}>导入其他版本</button>:p.latest?<button type="button" id="new-revision" className="secondary" disabled={busy} onClick={()=>revise()}><Plus size={16}/>新建版本</button>:<button type="button" className="secondary" onClick={()=>switchTo(group.revisions[0].id)}>查看最新版<ArrowRight size={15}/></button>}</div>
        </header>
        <nav className="tabs" aria-label="项目功能">{(Object.keys(tabs) as Tab[]).filter(t=>overview.offlineReview?["review","store"].includes(t):!p.incoming||!["design","build"].includes(t)).map(t=><button type="button" key={t} id={"tab-"+t} aria-current={tab===t?"page":undefined} className={tab===t?"selected":""} onClick={()=>navigate(t)}>{tabs[t]}{active(p.jobs[0])&&(p.jobs[0].type==="design"?"design":p.jobs[0].type==="build"?"build":"review")===t&&<span className="dot"/>}</button>)}</nav>
        <section key={p.id+"-"+tab} className="content" data-view={tab} data-revision={p.id}>
          {slow&&loading&&<div className="loading delay-notice" role="status"><LoaderCircle className="spin"/>正在读取本机记录</div>}
          {p.incoming&&!(tab==="store"||tab==="review")?<Imported {...ctx}/>:tab==="home"?<Home {...ctx}/>:tab==="design"?<Design {...ctx}/>:tab==="build"?<Build {...ctx}/>:tab==="store"?<Materials {...ctx}/>:<Review {...ctx}/>}
        </section>
      </>:loading?slow&&<div className="loading" role="status"><LoaderCircle className="spin"/>正在读取本机证据</div>:<div className="empty"><Layers/>
        {missing&&available?<><h2>请选择这个工作区的应用</h2>
          <button type="button" className="secondary" onClick={()=>switchTo(available.revisions[0].id)}>打开{available.name}</button></>:
        overview&&!available?<><h2>还没有应用</h2>{!overview.offlineReview&&<div className="actions">
          <button type="button" className="primary" onClick={()=>gate(()=>setPopup("import"))}>发布已有应用</button>
          <button type="button" className="secondary" onClick={()=>gate(()=>setPopup("create"))}>新建应用</button></div>}</>:
          <><h2>未载入项目</h2><button type="button" className="secondary" onClick={()=>void openProject(projectId.current,tab)}>重试读取</button></>}
      </div>}
      </div>
    </main>
    {message&&<div className="toast" role="status"><Check size={17}/>{message}</div>}
    <DialogError.Provider value={error}>
    {overview&&(popup==="create"||popup==="revision")&&<Create previous={popup==="revision"?p||undefined:undefined} note={popup==="revision"?note:""} overview={overview} close={close} act={act} busy={posting}/>}
    {overview&&popup==="import"&&<ImportPackage overview={overview} close={close} act={act} busy={posting} review={id=>{close();void openProject(id,"review")}}/>}
    {overview&&popup==="model"&&<Profile overview={overview} close={close} act={act} busy={posting}/>}
    {popup==="help"&&<Modal title="使用 HarmoFlow" close={close}>
      <h3>从想法到原生应用</h3><p>右上角「使用教程」说明当前页的关键操作。查看帮助不会启动任务。按 Esc 可回到原页。</p><p>新建应用，描述目标和交互。确认设计后进入构建与验收，启动生成、编译、静态检查和隔离模拟器测试。项目支持单页离线 ArkUI，开发工具需要安装在本机。</p>
      <h3>准备已有应用的发布资料</h3><p>从左侧选择已签名的 .app。相同签名包会打开原版资料。首次导入只建立本机记录，缺少独立验收和平台授权时不能提审。</p>
      <h3>显示与恢复</h3><p>右上角可切换亮暗，选择 80% 至 120% 的界面大小。浏览器会记住偏好。发布资料看到“已暂存”即可切页。联系方式在本版表单中直接显示。在“历史与恢复”中可比较记录，或导出由当前 Windows 账户保护的备份。</p>
      <DisplayInfo/>
      <h3>保留每次结果</h3><p>在版本菜单切换历史版本。已封存的原生画面来自对应模拟器。运行中的任务会持续记录进度，服务中断后请先核对任务日志。</p>
      <h3>发布边界</h3><p>本地版不操作华为账号。正式发布还需在平台核对开发者身份、包与版本、资质和审核状态。演练记录没有官方效力。</p>
      <a href="/licenses.txt" target="_blank" rel="noreferrer">开源组件与许可</a><small>工作台构建 {overview?.build.slice(0,12)}</small>
    </Modal>}
    {pending&&<Modal title="尚有未保存的修改" close={()=>setPending(null)}><p>离开此页会丢弃当前编辑，已保存版本不受影响。</p><div className="actions end"><button type="button" className="secondary" onClick={()=>setPending(null)}>继续编辑</button><button type="button" className="primary" onClick={()=>{edited.current=false;pending.go();setPending(null)}}>放弃本次编辑</button></div></Modal>}
    </DialogError.Provider>
  </div>
}
