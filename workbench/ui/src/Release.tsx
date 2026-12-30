import {RepairDemo} from "./RepairDemo"
import {CorrectionPanel} from "./Correction"
import { GuideButton } from "./Guide"
import {useEffect,useLayoutEffect,useState,useRef} from "react"
import {Download} from "lucide-react"
import { FieldEditor, Recommendation, human, correction, needed, contactKeys, useContactFields, type Choices, type Values } from "./PublishingFields"
import { AlertCircle, ArrowRight, BadgeCheck, Check, ChevronRight, CircleDashed, ClipboardCheck, Cloud, CloudOff, FileCheck2, FileDiff, FileText, History, LockKeyhole, PackageCheck, Radio, RefreshCw, Save, Shield, ShieldAlert, ShieldCheck, UserRound } from "lucide-react"
import { api,projectUrl } from "./api"
import type { CheckSummary, Context, Diff, Field, Official, Project } from "../shared/contracts"
import { active, Alert, Copy, Live, Modal, Pill, remoteLabel, stamp } from "./common"

const origins:Record<string,string>={SAMPLE:'合成演练资料',ARCHIVE:'来自本版已存文案',PREVIOUS_VERSION:'从同应用上版沿用，请核实',USER:'本机已保存',RESTORED:'已恢复为新记录'}

function Gate({p,summary}:Context){
  return <article className="sheet block gate">
    <div className="section-head"><h2><ShieldCheck size={18}/>发布状态</h2><Pill tone="amber">{summary.offlineReview?"未提审":"未连接平台"}</Pill></div>
    <p>{summary.offlineReview?"演练项目只有文案和模拟意见，没有安装包和华为记录。":"这里只能核对本机记录。正式发布前，请核实签名、独立验收、应用归属和平台要求。"}</p>
    <small>工作台不会上传或提审。审核进度和上架状态请在华为控制台核对。</small>
  </article>
}

type RestoreSource={history:number}|{backup:string}|{importFile:string}
let catalog:Choices|undefined
let loadingCatalog:Promise<Choices>|undefined
function getCatalog(){
  return loadingCatalog??=api<Choices>('/api/options').then(value=>catalog=value).catch(err=>{loadingCatalog=undefined;throw err})
}
export function Materials(c:Context){
  const {p,summary,busy,act,dirty}=c
  const base=p.materials
  const [serial,setSerial]=useState(base.serial)
  const [updates,edit]=useState<Values>(base.buffer.changes)
  const [hidden,setHidden]=useState(base.buffer.protected)
  const [cleared,setCleared]=useState(base.buffer.cleared)
  const [live,showLive]=useState<CheckSummary>(base.current??base)
  const [checking,waitForCheck]=useState(false),[checkFailed,failCheck]=useState(false)
  const liveTimer=useRef(0),request=useRef<AbortController|null>(null),exclusive=useRef(false)
  const privateKeys=new Set(summary.fields.filter(f=>f.private).map(f=>f.key))
  const [diff,setDiff]=useState<Diff|null>(null),[error,setError]=useState(""),[pending,setPending]=useState(false)
  const [choices,setChoices]=useState<Choices|undefined>(catalog)
  const [attempt,refreshCatalog]=useState(0),[optionsError,failCatalog]=useState(false)
  const [restore,recover]=useState<RestoreSource|null>(null)
  const [auto,setAuto]=useState<"saved"|"writing"|"failed"|"restored"|"idle">(
    Object.keys(base.buffer.changes).length||hidden.length||cleared.length?"restored":"idle")
  const [stampAt,setDate]=useState(base.buffer.updated)
  const [conflict,setConflict]=useState(false)
  const token=useRef(base.buffer.serial),timer=useRef(0),version=useRef(0),inflight=useRef<Promise<void>>(Promise.resolve())
  const latest=useRef(updates),synced=useRef(updates)
  const changed=Object.keys(updates).length>0||hidden.length>0||cleared.length>0
  const stale=conflict||serial!==base.serial&&changed||base.buffer.base!==base.serial&&base.buffer.serial>0&&changed
  const contacts=useContactFields(p.id,serial,token,!stale&&serial===base.serial&&
    (base.protected.length>0||hidden.length>0))
  useEffect(()=>{let mounted=true;failCatalog(false)
    getCatalog().then(cs=>{if(mounted)setChoices(cs)}).catch(()=>{if(mounted)failCatalog(true)})
    return ()=>{mounted=false}
  },[attempt])
  useEffect(()=>{
    dirty(auto==="writing"||auto==="failed"||pending,auto==="writing"&&!pending?async()=>{
      const at=version.current
      await flush()
      return version.current===at&&synced.current===latest.current
    }:pending?async()=>false:undefined)
    return ()=>dirty(false)
  },[dirty,auto,pending,serial])
  useEffect(()=>{if(!changed&&!pending&&serial!==base.serial){setSerial(base.serial);token.current=base.buffer.serial}},[base.serial,serial,changed,pending])
  useEffect(()=>()=>{clearTimeout(timer.current);cancelChecks()},[])
  function cancelChecks(){
    clearTimeout(liveTimer.current)
    request.current?.abort()
    request.current=null
  }
  function checkNow(bound:Values,stamp:number,delay=0){
    cancelChecks()
    failCheck(false);waitForCheck(true)
    const controller=new AbortController()
    request.current=controller
    const valid=()=>!controller.signal.aborted&&stamp===version.current
    const evaluate=async(retried=false):Promise<void>=>{
      let cursor=token.current
      try{
        await inflight.current.catch(()=>{})
        if(!valid())return
        cursor=token.current
        const state=await api<CheckSummary&{id:string;serial:number;buffer:number}>("/api/materials/check",
          {id:p.id,serial,buffer:cursor,changes:bound},"POST",controller.signal)
        if(!valid())return
        if(state.id!==p.id||state.serial!==serial||state.buffer!==cursor||!Array.isArray(state.missing)||!state.errors)
          throw Error("检查结果与当前版本不一致")
        showLive(state)
      }catch(e){
        const conflict=(e as {status?:number}).status===409
        if(conflict&&valid()){
          // A local autosave can finish before a delayed read of its old cursor.
          await inflight.current.catch(()=>{})
          if(!valid())return
          if(!retried&&cursor!==token.current){await evaluate(true);return}
        }
        if(valid()){failCheck(true);if(conflict)setConflict(true)}
      }finally{if(valid())waitForCheck(false)}
    }
    if(!delay||document.hidden)void evaluate()
    else liveTimer.current=window.setTimeout(evaluate,delay)
  }
  const label=(key:string)=>summary.fields.find(x=>x.key===key)?.label||key
  const values={...base.values,...updates}
  const contactValues={...contacts.values,...updates}
  const current=!changed&&!checking&&!checkFailed?{missing:base.missing,errors:base.errors}:live
  const unresolved=current.missing
  const badFields=unresolved.filter(k=>!!current.errors[k])
  const tally=summary.fields.filter(f=>needed(f.key,values)).length
  const lastTotal=useRef(tally)
  useLayoutEffect(()=>{if(!checking&&!checkFailed&&!stale)lastTotal.current=tally},[checking,checkFailed,stale,tally])
  const total=checking?lastTotal.current:tally
  const countText=stale?"请核对版本":checkFailed?"检查未完成":checking&&!unresolved.length?"正在检查…":unresolved.length?"待补资料 · "+unresolved.length:"本机必填项已填齐"
  const changedField=(k:string)=>Object.hasOwn(updates,k)||hidden.includes(k)||cleared.includes(k)
  const removed=(k:string)=>privateKeys.has(k)&&(Object.hasOwn(updates,k)?!updates[k].trim()&&(base.protected.includes(k)||hidden.includes(k)):cleared.includes(k))
  const hasSecret=(k:string)=>!removed(k)&&(base.protected.includes(k)||hidden.includes(k))
  const temporary=auto==="saved"||auto==="restored"
  function flush(clear=false){
    clearTimeout(timer.current)
    const bound=latest.current
    const stamp=version.current
    if(!clear&&synced.current===bound)return inflight.current
    const task=inflight.current.catch(()=>{}).then(async()=>{
      if(!clear&&synced.current===bound)return
      const a=await api<{buffer:number;updated:number;count:number}>("/api/buffer",{
        id:p.id,serial,buffer:token.current,changes:bound,clear})
      token.current=a.buffer;synced.current=bound
      if(stamp===version.current){
        setDate(a.updated);setAuto(a.count?"saved":"idle");setError("")
        if(clear||!a.count){
          const empty={};synced.current=latest.current=empty;edit(empty);setHidden([]);setCleared([]);setError("")
          contacts.reload()
          showLive(base);failCheck(false);waitForCheck(false)
        }
      }
    })
    inflight.current=task
    task.catch(e=>{setAuto("failed");setError((e as Error).message);if(e.status===409)setConflict(true)})
    return task
  }
  async function discard(){
    if(exclusive.current||pending||stale)return
    exclusive.current=true;setPending(true);cancelChecks();version.current++;setDiff(null);recover(null)
    try{await flush(true)}catch{failCheck(true);waitForCheck(false)}
    finally{exclusive.current=false;setPending(false)}
  }
  function change(patch:Values,clear=false){
    if(exclusive.current||pending||stale||locked)return
    const copy={...latest.current}
    for(const [k,v] of Object.entries(patch)){
      // Explicit empty overrides a protected autosave. An omitted key means "keep".
      if(!privateKeys.has(k)&&v===(base.values[k]||"")&&!clear)delete copy[k]
      else copy[k]=v
    }
    latest.current=copy;version.current++
    edit(copy);setError("");setDiff(null);setAuto("writing")
    const instant=Object.keys(patch).some(k=>["category","tag","regions","filing","aiDeclaration","aiTypes","ageRating"].includes(k))
    checkNow(copy,version.current,instant?0:80)
    clearTimeout(timer.current)
    timer.current=window.setTimeout(()=>{void flush().catch(()=>{})},600)
  }
  async function preview(source?:RestoreSource){
    if(exclusive.current||pending||stale)return
    exclusive.current=true
    setPending(true);setError("")
    try{
      await flush()
      const d=await api<Diff>('/api/actions/diff',{id:p.id,expectedVersion:p.version,serial,changes:updates,
        buffer:token.current,restore:source,requestKey:crypto.randomUUID()})
      if(!source){cancelChecks();showLive(d);waitForCheck(false);failCheck(false)}
      recover(source||null);setDiff(d)
    }catch(e){setError((e as Error).message)}finally{exclusive.current=false;setPending(false)}
  }
  async function save(){
    if(!diff?.preview||pending||exclusive.current)return
    exclusive.current=true
    setPending(true)
    let reason=""
    const result=await act('save',{serial,changes:updates,buffer:token.current,restore,preview:diff.preview},undefined,e=>{reason=e.message})
    exclusive.current=false;setPending(false)
    if(result?.saved){
      cancelChecks();version.current++;setCleared([]);showLive(diff);failCheck(false);waitForCheck(false)
      const empty={};synced.current=latest.current=empty;token.current=0;edit(empty);setHidden([])
      recover(null);setDiff(null);dirty(false);setAuto("idle");setSerial(serial+1)
    }else{
      setError(reason||"保存未确认。请核对版本和暂存状态，不要重复提交。")
      setDiff(null);recover(null)
    }
  }
  const pendingFocus=useRef<AbortController|null>(null)
  useLayoutEffect(()=>()=>pendingFocus.current?.abort(),[p.id])
  function focus(k:string){
    pendingFocus.current?.abort()
    const task=new AbortController()
    pendingFocus.current=task
    const target=k==="tag"&&!values.category?"category":k
    const move=()=>{
      if(task.signal.aborted)return true
      const entry=target==="regions"?document.querySelector<HTMLElement>("#item-regions input[type=radio]:checked, #scope-specific input"):document.getElementById("f-"+target)
      if(!entry||entry.matches(":disabled")||entry.closest("[inert]"))return false
      task.abort()
      entry.focus({preventScroll:true})
      ;(entry.closest(".el-select__wrapper,.el-radio")||entry).scrollIntoView({behavior:"instant",block:"center",inline:"nearest"})
      return true
    }
    // ElementField mounts the React portal after its Vue label and slot.
    // Wait for the actual input, also in background tabs without animation frames.
    const reveal=()=>{
      if(move())return
      const area=document.getElementById("item-"+target)?.closest(".page")
      if(!area)return
      const observer=new MutationObserver(move)
      observer.observe(area,{childList:true,subtree:true,attributes:true,attributeFilter:["disabled","inert","id"]})
      const cancel=()=>task.abort()
      document.addEventListener("pointerdown",cancel,{signal:task.signal,capture:true})
      document.addEventListener("keydown",cancel,{signal:task.signal,capture:true})
      task.signal.addEventListener("abort",()=>observer.disconnect(),{once:true})
    }
    if(diff){setDiff(null);recover(null);window.setTimeout(reveal,0)}else reveal()
  }
  // Inactive browser tabs may suspend animation frames indefinitely. Use the mounted form directly.
  const deferredField=useRef("")
  useLayoutEffect(()=>{
    const field=deferredField.current||c.consumeField()
    if(!field)return
    if(!choices&&!optionsError&&["category","tag","regions"].includes(field)){deferredField.current=field;return}
    deferredField.current=""
    focus(field)
  },[p.id,choices,optionsError])
  async function openBackup(file:File){
    try{
      if(!file.name.toLowerCase().endsWith(".hfd")||file.size>86016)throw new Error("请选择工作台导出的 .hfd 备份。")
      const bytes=new Uint8Array(await file.arrayBuffer())
      let raw=""
      for(let i=0;i<bytes.length;i+=4096)raw+=String.fromCharCode(...bytes.slice(i,i+4096))
      await preview({importFile:btoa(raw)})
    }catch(e){setError((e as Error).message)}
  }
  const groups=[{name:"发布国家或地区",keys:["regions"],icon:Shield},
    {name:"可本地化基本信息",keys:["shortDescription","description","reviewerGuide","privacyFacts"],icon:FileText},
    {name:"发布主体与分类",keys:["publisher","support","category","tag"],icon:Shield},
    {name:"备案与内容分级",keys:["filing","aiDeclaration","aiTypes","ageRating"],icon:ClipboardCheck},
    {name:"隐私与权属",keys:["privacyPolicy","privacyLabels","rights"],icon:Shield},
    {name:"联系方式",keys:contactKeys,icon:UserRound}]
  const status=auto==="writing"?(stampAt?"上次暂存 · "+stamp(stampAt):"尚未暂存"):auto==="failed"?"暂存未完成，请保留当前页":auto==="restored"?"已找回上次未保存的编辑":auto==="saved"?"已暂存 · "+stamp(stampAt):base.origin?origins[base.origin]:"尚未保存"
  const locked=busy&&["preview","submit"].includes(p.jobs[0]?.type)
  const disabled=locked||pending||stale
  function links(keys:string[],modal=false){
    return <div className="missing-links">{keys.map(k=><button type="button" key={k} id={(modal?"preview-jump-":"jump-")+k}
      className={current.errors[k]?"invalid":""} title={"定位到"+label(k)}
      disabled={pending} onClick={()=>focus(k)}>{label(k)}{current.errors[k]?" · 待修正":""}</button>)}</div>
  }
  const progress=<article id="live-completeness" className="sheet block live-summary" aria-label="当前填写进度">
    <div className="section-head"><h2 id="live-count" role="status" aria-live="polite">{countText}</h2>
      {!checkFailed&&!stale&&<span className="tally">已填 {total-unresolved.length} / {total}</span>}
    </div>
    {checkFailed||stale?<div className="actions"><small>上次结果已过期，当前填写情况尚未确认。</small>
      {!stale&&<button type="button" className="text" onClick={()=>checkNow(latest.current,version.current)}>重新检查</button>}</div>:<>
      <progress aria-label="本机填写进度" max={total} value={Math.max(0,total-unresolved.length)}/>
      <small>{changed?"按当前编辑检查，尚未保存。":"按本机已保存资料检查。"}{badFields.length>0?"含 "+badFields.length+" 项需修正。":""}{!!unresolved.length&&"点击缺项可直接定位。"}</small>
      <div className="live-links" aria-busy={checking}>{links([...badFields,...unresolved.filter(k=>!current.errors[k])])}</div>
      {changed&&<small>上次保存时还缺 {base.missing.length} 项。预览并确认后才会增加记录。</small>}
    </>}
    <div className="authority-note"><Shield size={15}/><span>{p.remote?"华为记录仅对应已绑定的包。":"当前版本未绑定华为草稿。"}本机检查不代表华为已核验资料。</span></div>
  </article>
  return <><Live p={p} act={act}/>
    <div className="columns publish-columns">
      <div className="stack forms">
        <div className="sheet draft-head">
          <div><h2>发布资料 <span className="active-count" id="page-count">{countText}</span></h2>
            <small role="status">{status}{base.serial?" · 本机第 "+base.serial+" 份":""}{changed?" · 未保存到记录":""}</small></div>
          <button type="button" className="primary" id="preview-diff" disabled={disabled} onClick={()=>preview()}><FileDiff size={16}/>{changed?"预览修改":"检查资料"}</button>
        </div>
        <div className="draft-controls"><small>必填按本机清单标记。先预览再保存，不确定可留空。华为要求以实际版本为准。</small><button type="button" className="text" disabled={!changed||pending||stale} onClick={()=>void discard()}>撤销暂存</button></div>
        {p.correction&&<div className="case-return"><span>{summary.offlineReview?"合成演练":"审核整改"} · {p.correction.action.fields.map(label).join("、")||"查看审核要求"}</span>
          <button type="button" className="text" disabled={pending} onClick={()=>c.goto("review")}>返回审核记录<ArrowRight size={14}/></button></div>}
        {stale&&<Alert kind="warn">另一窗口已有新记录。已保留本页文字，请先复制需要的修改，再重新打开本版资料。</Alert>}
        {error&&<Alert kind="danger">{error}</Alert>}
        {auto==="failed"&&!stale&&<button type="button" className="secondary" disabled={disabled} onClick={()=>{setAuto("writing");void flush().catch(()=>{})}}>重新暂存</button>}
        {locked&&<Alert>正在核对正式申请，完成后可继续编辑。</Alert>}
        {groups.map((g,i)=><article key={g.name} className="sheet block publication-section"><div className="section-head"><h2>{g.name}</h2></div>
          {i===1&&<div className="language-row"><span>语言：</span><span>简体中文 · 默认</span></div>}
          {i===0&&optionsError&&<div className="actions"><small>地区目录读取失败。</small><button className="secondary" type="button" onClick={()=>refreshCatalog(x=>x+1)}>重新加载选项</button></div>}
          {i===2&&(choices?<Recommendation p={p} choices={choices} change={change} values={values} disabled={disabled}/>:optionsError?
            <div className="actions"><small>本机分类和地区目录读取失败。</small><button className="secondary" type="button" onClick={()=>refreshCatalog(x=>x+1)}>重新加载选项</button></div>:<small role="status">正在加载分类和地区选项…</small>)}
          {g.icon===UserRound&&<><small className="contact-copy">审核人员将通过以下方式联系应用负责人。手机验证请在华为开发者中心完成。</small>
            {contacts.error?<div className="actions" role="alert">{contacts.error}{contacts.conflict?
              <button type="button" className="text" onClick={()=>c.goto("review")}>返回审核记录</button>:
              <button type="button" className="text" onClick={contacts.reload}>重新读取</button>}</div>:
            contacts.unavailable&&<span className="sr-only" role="status">正在读取本版联系方式…</span>}</>}
          <fieldset disabled={disabled||g.icon===UserRound&&contacts.unavailable} className={"field-grid group-"+i+(g.icon===UserRound?" contacts":"")}>{g.keys.map(key=>summary.fields.find(f=>f.key===key)!).filter(Boolean).map(f=>
            <FieldEditor disabled={disabled||f.private&&contacts.unavailable} key={f.key} p={p} f={f} values={f.private?contactValues:values} choices={choices} change={change}
              error={checkFailed||stale?undefined:current.errors[f.key]} missing={unresolved.includes(f.key)}
              waiting={checkFailed||stale} changed={changedField(f.key)} temporary={temporary}
              stored={hasSecret(f.key)} removed={removed(f.key)}/>)}</fieldset>
        </article>)}
        <div className="actions end"><button type="button" className="secondary" disabled={!changed||pending||stale} onClick={()=>void discard()}>撤销本次修改</button><button type="button" className="primary" disabled={disabled} onClick={()=>preview()}><FileDiff size={16}/>检查并预览差异</button></div>
      </div>
      <div className="stack release-side">
        {progress}
        <article className="sheet block history-box"><div className="section-head"><h2><History size={17}/>历史与恢复</h2>
          {base.serial>0&&<a className="text" href={projectUrl(p.id)+"/backup/"+base.serial} download><Download size={15}/>导出备份</a>}</div>
          <small>资料和备份由当前 Windows 账户保护。换机或重装系统前请保留原件。</small>
          <div className="history-list">{base.history.map(h=><div key={h.serial} className="history-item">
            <div><b>#{h.serial} · {origins[h.origin]}</b><small>{stamp(h.created,true)}</small></div>
            <button type="button" id={"history-"+h.serial} className="text" disabled={disabled||changed} onClick={()=>preview({history:h.serial})}>{h.serial===base.serial?"查看记录":"比较并恢复"}</button></div>)}</div>
          <details className="recovery"><summary>从备份找回 · {base.backups.length} 份</summary>
            <small>备份与草稿库分开保存。支持在这台电脑、同一 Windows 账户和同一应用版本下恢复。换账户或重装系统后可能无法解密。</small>
            {base.backups.map(f=><button type="button" className="text" disabled={disabled||changed} onClick={()=>preview({backup:f.id})} key={f.id}>检查备份 #{f.id.split("-")[0]} · {stamp(f.created,true)}</button>)}
            <label>载入 .hfd 备份<input type="file" aria-label="载入本机备份" accept=".hfd" disabled={disabled||changed} onChange={e=>{const file=e.target.files?.[0];if(file)void openBackup(file);e.target.value=""}}/></label>
          </details>
          {changed&&<small>有暂存内容。保存或撤销后可以比较历史。</small>}
          {base.proofDigest&&<Copy value={base.proofDigest} title={"主体证明用摘要 "+base.proofDigest.slice(0,14)}/>}
        </article>
        <Gate {...c}/>
      </div>
    </div>
    {diff&&<Modal title={restore?"历史资料预览":diff.delta.length?"发布资料变更预览":"本地资料检查"} close={()=>{if(!pending)setDiff(null)}} wide>
      <p>{summary.offlineReview?"合成演练 · ":""}{p.spec.name} · {p.spec.versionName} / {p.spec.versionCode} · 共 {diff.delta.length} 处更改</p>
      {Object.keys(diff.errors).length>0&&<Alert kind="danger">{Object.entries(diff.errors).map(([k,v])=><p key={k}>{label(k)}　{correction(k,v)}</p>)}</Alert>}
      {restore&&<Alert>恢复会新建一份保存记录。已保存资料、签名和官方记录均不会被覆盖。</Alert>}
      {diff.delta.map(d=><div className="diff" key={d.key}><strong>{label(d.key)}</strong><del>{human(d.key,d.old,choices)||"原值为空"}</del><ins>{human(d.key,d.new,choices)||"清除原值"}</ins></div>)}
      {diff.snapshot&&<details open={!diff.delta.length}><summary>查看这份记录的公开字段</summary>{Object.entries(diff.snapshot).map(([k,v])=><div className="snapshot-line" key={k}><b>{label(k)}</b><p>{human(k,v,choices)}</p></div>)}</details>}
      {diff.missing.length>0?<Alert kind="warn"><strong>仍需补充 {diff.missing.length} 项</strong>{restore?<p>{diff.missing.map(label).join("、")}</p>:<><small>点击可返回对应字段。保存只更新本地记录。</small>{links(diff.missing,true)}</>}</Alert>:<Alert>本地填写检查通过。官方资料、验证及权属证明仍需独立核实。</Alert>}
      {error&&<Alert kind="danger">{error}</Alert>}
      <small>保存只更新本机草稿和备份，不会向华为提交资料或申请审核。</small>
      <div className="actions end"><button type="button" className="secondary" disabled={pending} onClick={()=>setDiff(null)}>返回编辑</button>
        {!!diff.delta.length&&<button type="button" id="save-draft" className="primary" disabled={!diff.preview||disabled} onClick={save}><Save size={16}/>{restore?"恢复为新记录":"保存到本机"}</button>}</div>
    </Modal>}
  </>
}

export function Review(c:Context){
  const {p,summary,goto}=c
  const demo=summary.offlineReview
  const [showDemo,open]=useState(false)
  if(demo&&showDemo)return <RepairDemo exit={()=>{open(false);requestAnimationFrame(()=>document.getElementById("open-repair-demo")?.focus({preventScroll:true}))}}/>
  return <div className="columns review-local">
    <div className="stack">
      {p.correction?<CorrectionPanel {...c}/>:<article className="sheet block">
        <h2><FileText size={18}/>{demo?"这个演练版本没有整改意见":"尚未连接发布平台"}</h2>
        <p>{demo?"请选择带有演练意见的版本，或打开这版的发布资料。":"这里保存本机资料和核对结果。正式草稿、审核意见与上架状态需在平台核实。"}</p>
        <button className="secondary" type="button" onClick={()=>goto("store")}>查看发布资料</button>
      </article>}
      {demo&&p.correction&&<article className="sheet block">
        <h2><ClipboardCheck size={18}/>如何核对这次修改</h2>
        <ol className="example-path">
          <li>从意见跳到对应字段，写出用户能完成的具体操作。</li>
          <li>预览差异，确认保存到本机。暂存内容仍可撤销。</li>
          <li>回到这里核对前后两份文案。其他待补项会继续保留。</li>
        </ol>
      </article>}
    </div>
    <div className="stack">
      <article className="sheet block">
        <div className="section-head"><h2><FileDiff size={18}/>本次核对</h2></div>
        <dl className="facts">
          <dt>版本</dt><dd>{p.spec.versionName} · {p.spec.versionCode}</dd>
          <dt>包名</dt><dd>{p.spec.bundle}</dd>
          <dt>本机资料</dt><dd>{p.materials.serial?"第 "+p.materials.serial+" 份":"未保存"}</dd>
          <dt>待补资料</dt><dd>{p.materials.missing.length} 项</dd>
        </dl>
        <button className="secondary" type="button" onClick={()=>goto("store")}>查看待补资料<ArrowRight size={15}/></button>
      </article>
      {demo&&p.correction&&<article className="sheet block">
        <h2>技术问题怎么改</h2>
        <p>用清单计数错误走一遍复现、对比代码和本机复验。</p>
        <button type="button" id="open-repair-demo" className="secondary" onClick={()=>open(true)}>查看技术整改演练</button>
      </article>}
      <Gate {...c}/>
    </div>
  </div>
}
