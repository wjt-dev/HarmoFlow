import {ConfirmCall} from './Providers'
import { GuideButton } from "./Guide"
import { useEffect, useState } from "react"
import { ArrowLeft, ArrowRight, BadgeCheck, Blocks, Check, ChevronLeft, ChevronRight, CircleAlert, Clock3, Code2, Download, Expand, FileArchive, FileCode2, Focus, GitCommitHorizontal, Layers, ListChecks, LoaderCircle, LockKeyhole, Play, RotateCcw, ScanLine, ScrollText, ShieldCheck, Smartphone, Sparkles, SquareTerminal } from "lucide-react"
import type { BuildArtifact, Context, Project, Tab } from "../shared/contracts"
import { active, Alert, Copy, jobNames, jobStates, Live, Modal, Pill, remoteLabel, stamp, stateNames, Timeline } from "./common"
import { api, projectUrl } from "./api"
import { InlineText } from "./HighLevelReview"
import BuildRepair from "./BuildRepair"

function Gallery({p}:{p:Project}){
  const pics=(p.info?.screenshots||[]).map(pic=>{
    const n=p.checks?.steps.findIndex(s=>s.id===pic.title)??-1
    return n<0?pic:{...pic,title:n===0?"启动画面":"第 "+(n+1)+" 步操作后"}
  })
  const [idx,select]=useState(0),[full,expand]=useState(false)
  const at=Math.min(idx,pics.length-1),view=pics[at]
  const path=projectUrl(p.id)+'/screen-'+at
  const cycle=(n:number)=>select((idx+n+pics.length)%pics.length)
  const picker=<div className="gallery-picker"><button type="button" className="icon" aria-label="上一张截图" disabled={pics.length<2} onClick={()=>cycle(-1)}><ChevronLeft/></button>
    <span>{String(at+1).padStart(2,"0")}<i>/</i>{String(pics.length).padStart(2,"0")}</span>
    <button type="button" className="icon" id="next-shot" aria-label="下一张截图" disabled={pics.length<2} onClick={()=>cycle(1)}><ChevronRight/></button></div>
  return <article className="sheet gallery">
    <div className="section-head"><h2><Smartphone size={18}/>应用画面</h2>{view&&<button type="button" title="放大当前画面" aria-label="放大当前画面" className="icon" onClick={()=>expand(true)}><Expand/></button>}</div>
    <div className="scene">
      <div className="scene-label"><i/>原生模拟器 · {p.info?"实测截图":"等待运行"}</div>
      {view?<><div className="back-symbol" aria-hidden="true"></div><button type="button" className="phone" aria-label="查看原始截图" onClick={()=>expand(true)}><img src={path} alt={view.title} fetchPriority="high"/></button>
        <div className="thumbs">{pics.map((v,n)=><button type="button" key={n} title={v.title} aria-label={"查看第 "+(n+1)+" 张画面"} className={n===at?"selected":""} onClick={()=>select(n)}><img alt="" src={projectUrl(p.id)+'/screen-'+n}/></button>)}</div></>:<div className="empty"><ScanLine size={40}/><strong>还没有本版运行画面</strong><p>构建并运行后，这里会显示对应模拟器记录。</p></div>}
    </div>
    {view&&<div className="gallery-foot"><div><strong>{view.title}</strong><small>版本码 {p.spec.versionCode}</small></div>{picker}</div>}
    {full&&view&&<Modal title={view.title} close={()=>expand(false)} wide><img className="full-image" src={path} alt={view.title}/><div className="between"><Copy title={"SHA-256  "+view.sha256.slice(0,12)} value={view.sha256}/>{picker}</div></Modal>}
  </article>
}

function Artifacts({p}:{p:Project}){
  if(!p.info)return null
  const info=p.info
  const a=(name:string,route:string,sha256:string):BuildArtifact=>({name,url:projectUrl(p.id)+"/"+route,sha256})
  const downloads=[a("原生工程","source",info.identity.sourceManifest),a("验收 HAP","hap",info.identity.hapSHA256),a("未签名 APP","unsigned",info.identity.unsignedAppSHA256)]
  if(info.signed)downloads.push(a("正式签名 APP","signed",info.signed))
  return <article className="sheet downloads"><div className="section-head"><h2><FileArchive size={18}/>版本产物</h2><small>点击摘要可复制 · 源码显示清单摘要</small></div>
    <div className="download-items">{downloads.map((d,i)=><div className="download" key={d.url}><a href={d.url} download>{i===0?<FileCode2 size={17}/>:<Layers size={17}/>}{d.name}<Download size={14}/></a><Copy value={d.sha256} title={d.sha256.slice(0,13)+"…"}/></div>)}</div>
  </article>
}

export function Home(c:Context){
  const {p,goto,act}=c
  const r=p.remote,info=p.info
  const [to,label]:[Tab,string]=active(p.jobs[0])?[p.jobs[0].type==='design'?'design':'build','查看任务进度']:
    !p.approved&&!p.info?['design',p.checks?'核对设计':'继续设计']:!info?['build','准备构建']:r&&(r.state!==7||r.requires_reconciliation||r.submitted_by_harmoflow)?['review','查看审核记录']:['store','完善发布资料']
  const summary=<article className="sheet brief">
          <div className="section-head"><h2><FileCode2 size={17}/>应用需求</h2><button type="button" className="text" onClick={()=>goto('design')}>查看详情<ChevronRight size={14}/></button></div>
          <p>{p.spec.request}</p>
        </article>
  return <>
    <Live p={p} act={act}/>
    <div className={info?"dashboard":"dashboard pending-dashboard"}>
      {info?<Gallery p={p}/>:<div className="stack before-run">
        {summary}
        {p.spec.interface&&<article className="sheet block"><div className="section-head"><h2><Smartphone size={17}/>原生界面设计</h2>
          <button type="button" className="text" onClick={()=>goto("design")}>查看验收步骤<ChevronRight size={14}/></button></div>
          <p>{p.spec.interface}</p></article>}
        <div className="awaiting-run"><ScanLine size={18}/><span>本版尚未运行，验收后可在此查看原生画面。</span></div>
      </div>}
      <div className="flow-stack">
        <article className="sheet delivery">
          <div className="section-head"><h2><ListChecks size={19}/>交付进度</h2><small>{p.info?.independent?"已独立验收":stateNames[p.state]}</small></div>
          <Timeline p={p} goto={goto}/>
          <div className="flow-actions"><button type="button" id="continue" className="primary" onClick={()=>goto(to)}>{label}<ArrowRight size={16}/></button><button type="button" className="secondary" onClick={()=>goto("build")}><SquareTerminal size={16}/>查看日志</button></div>
        </article>
        {info&&summary}
      </div>
    </div>
    <Artifacts p={p}/>
  </>
}

function Tests({p}:{p:Project}){
  const [step,setStep]=useState(0)
  if(!p.checks)return null
  return <article className="sheet checklist">
    <div className="section-head"><h2><ListChecks size={18}/>验收步骤</h2><GuideButton topic="testing">验收教程</GuideButton><Pill>{p.checks.steps.length} 步</Pill></div>
    <small>{p.info?"本版本模拟器实测记录与下列预期一致。":"预期在编码前生成，实际验收由模拟器执行。"}</small>
    {p.checks.steps.map((s,i)=><div key={s.id} className={"test-step "+(step===i?"opened":"")}>
      <button type="button" onClick={()=>setStep(i===step?-1:i)} aria-expanded={i===step}><span className="number">{i+1}</span><span>{s.tap?"点击 "+s.tap:"打开应用"}{s.times&&s.times>1?" × "+s.times:""}</span>{p.info?<Check size={15}/>:null}<ChevronRight size={15}/></button>
      {step===i&&<dl>{Object.entries(s.see).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
    </div>)}
  </article>
}

export function Design({p,busy,act,goto,revise,summary,dirty}:Context){
  const [inspecting,inspect]=useState("")
  const [authorize,review]=useState(false)
  const request=p.pending?.spec.request??p.spec.request
  const [req,setReq]=useState(request),[ui,setUI]=useState(p.spec.interface||""),[editing,edit]=useState(false)
  const [base,remember]=useState({hash:p.designHash,request,ui:p.spec.interface||""})
  const writable=p.state==="IDEA"||p.state==="DESIGNED"
  const changed=req!==base.request,changedUI=ui!==base.ui
  const stale=(!writable||base.hash!==p.designHash||base.request!==request)&&(changed||changedUI)
  const last=p.jobs[0],designing=active(last)&&last.type==="design"
  const retry=last?.type==="design"&&["failed","cancelled","interrupted"].includes(last.status)
  const reset=()=>{edit(false);remember({hash:p.designHash,request,ui:p.spec.interface||""});setReq(request);setUI(p.spec.interface||"")}
  useEffect(()=>{if(!changed&&!changedUI)reset()},[p.designHash,request])
  useEffect(()=>{dirty(stale||writable&&(changed||changedUI));return ()=>dirty(false)},[changed,changedUI,dirty,writable,stale])
  const submit=async(kind:"brief"|"design",value=req,consent?:string)=>{
    if(kind==="design"&&!consent){review(true);return}
    const result=await act(kind,{request:value,model:p.model,...(consent?{consent,allowOnce:true}:{})})
    if(result){setReq(value);remember({hash:p.designHash,request:value,ui:base.ui})}
  }
  if(stale)return <article className="sheet block"><Alert kind="warn">另一窗口更新了设计。以下文字尚未保存，请保留需要的内容。</Alert>
    <label>本次需求<textarea readOnly value={req}/></label><label>本次设计<textarea readOnly value={ui}/></label>
    <button type="button" className="secondary" onClick={reset}>放弃本次编辑，载入最新设计</button></article>
  return <><Live p={p} act={act}/>
    {authorize&&<ConfirmCall p={p} request={req} action="design" close={()=>review(false)} busy={busy}
      accept={token=>{review(false);void submit("design",req,token)}}/>}
    <div className="columns">
    <div className="stack">
      <article className="sheet block">
        <div className="section-head"><h2><Sparkles size={18}/>功能需求</h2><Pill>{p.provider?p.provider.id+" · "+p.model:p.model==="default"?"仅保存需求":"Codex CLI · "+p.model}</Pill></div>
        {writable&&<small>{p.model==="default"?"本版只记录需求。要生成设计，请先在「模型与工具」确认配置，再新建带模型名的版本。":summary.codexEnabled?"保存不联网。生成设计前，请确认本次发送给 Codex 的需求。":"当前未启用 Codex。可先保存需求，再按「模型与工具」说明启用。"}</small>}
        {writable?<label>描述要实现的操作与结果<textarea id="edit-requirement" aria-label="功能需求" disabled={busy} rows={6} value={req} onChange={e=>setReq(e.target.value)} maxLength={4000}/></label>:<p className="prose">{p.spec.request}</p>}
        {writable&&<><div className="between"><small>{changed?"有未保存的修改":p.pending?"新需求已保存，保留上次有效设计":"当前需求已保存"} · {req.length}/4000</small>
          {p.pending&&<button type="button" className="text" disabled={busy} onClick={()=>submit('brief',p.spec.request)}>恢复上次设计的需求</button>}</div>
          {!designing&&<div className="actions"><button type="button" className="secondary" id="brief" disabled={busy||!changed||changedUI||req.trim().length<6} onClick={()=>submit("brief")}><Check size={15}/>保存需求</button>
          <button type="button" id="generate-design" className="primary" disabled={busy||!summary.codexEnabled||p.model==="default"||req.trim().length<6||changedUI} onClick={()=>submit("design")}><Sparkles size={16}/>{retry?"重试设计":p.checks?"重新生成设计":"生成设计"}</button></div>}</>}
        {changedUI&&<button type="button" className="text" onClick={()=>setUI(base.ui)}>还原本次设计说明</button>}
        {changed&&<Alert kind="warn">保存需求不会调用模型。要应用变更，请生成新设计后再确认。</Alert>}
      </article>
      {p.spec.interface&&<article className="sheet block">
        <div className="section-head"><h2><Blocks size={18}/>{p.pending||designing?"上次有效设计":"原生界面设计"}</h2>{p.approved?<Pill tone="good"><LockKeyhole size={12}/>已冻结</Pill>:!p.spec.preserve&&<small>单击文字编辑</small>}</div>
        <InlineText value={ui} label="设计说明" change={setUI} editing={edit} multiline limit={10000} disabled={!writable||!!p.spec.preserve||!!p.pending||busy||changed}/>
        {p.designHash&&<div className="meta">设计摘要 <Copy value={p.designHash} title={p.designHash.slice(0,16)+"…"}/></div>}
        <div className="actions">
          {p.state==="DESIGNED"?<button type="button" id="confirm-design" className="primary" disabled={busy||changed||!!p.pending||editing||!ui.trim()} onClick={()=>act("confirm",{designHash:p.designHash,interface:ui},"build")}><Check size={16}/>确认设计，进入构建</button>:
          <button type="button" className="primary" onClick={()=>goto("build")}>{p.info?"查看原生验收":"前往构建"}<ArrowRight size={16}/></button>}
          {!writable&&p.latest&&<button type="button" className="secondary" disabled={busy} onClick={()=>revise()}>新建版本</button>}
        </div>
        {changedUI&&<small>确认会冻结当前说明与验收步骤。交互改变时请先还原说明，再更新需求并重新生成。</small>}
      </article>}
    </div>
    {p.checks?<Tests p={p}/>:<article className="sheet block"><h2>{designing?"设计生成中":"设计与验收"}</h2><p>{designing?"下一步会在此显示准备好的操作和期望结果。完成前不需要确认。":"先约定控件、操作和可见变化，再由你确认是否构建。"}</p>
    <Alert>支持单页离线业务。需要登录、服务器或额外权限的功能，请在独立工程中实现和验证。</Alert></article>}
    </div></>
}

function Logs({p}:{p:Project}){
  const [raw,show]=useState<{lines:string[];sha:string}|null>(null),[error,setError]=useState("")
  const logs=p.events.slice(-40).reverse()
  return <article className="sheet block logs"><div className="section-head"><h2><SquareTerminal size={18}/>任务日志</h2>
    {p.info&&<button type="button" className="text" onClick={async()=>{try{show(await api(projectUrl(p.id)+'/logs'))}catch(e){setError((e as Error).message)}}}>Hvigor 日志<ChevronRight size={14}/></button>}</div>
    <div className="terminal" id="event-log" role="log" aria-live="polite">{logs.map(e=><div key={e.seq} data-seq={e.seq} className={e.phase}>
      <time>{stamp(e.created)}</time><span>{e.message}</span><code>#{e.seq}</code></div>)}</div>
    {p.jobs.map(j=><details className="job-detail" key={j.id}><summary><span>{jobNames[j.type]} · {jobStates[j.status]}</span><small>{j.elapsed!==null?j.elapsed+" 秒":"进行中"}</small></summary>
      <p>{j.message}</p><small>开始于 {stamp(j.createdAt,true)} · 任务 {j.id.slice(0,12)}</small>
      {j.usage.map(u=><div className="usage" key={u.role}><b>{u.provider?u.provider+" / ":""}{u.model} · {u.role==="planner"?"需求设计":"编码"}</b><p>输入 {u.usage?.input_tokens??"未记录"} · 输出 {u.usage?.output_tokens??"未记录"} tokens · {u.duration} 秒 · 费用{u.cost??"未回传"}</p></div>)}</details>)}
    {error&&<Alert kind="danger">{error}</Alert>}
    {raw&&<Modal title="Hvigor 构建记录" close={()=>show(null)} wide><small>仅显示已校验日志中的构建步骤，路径和环境变量已排除。</small><pre className="rawlog">{raw.lines.join("\n")||"当前记录没有可展示的步骤"}</pre><Copy value={raw.sha} title={"完整日志 SHA-256 · "+raw.sha.slice(0,18)}/></Modal>}
  </article>
}

export function Build({p,busy,act,goto,revise}:Context){
  const last=p.jobs[0],runningDesign=active(last)&&last.type==="design"
  const info=p.info,canBuild=p.state==="CONFIRMED"&&p.latest
  const [scope,freeze]=useState("")
  const identity=JSON.stringify([p.id,p.version,p.designHash])
  const confirm=scope===identity&&canBuild&&!busy
  const set=(v:boolean)=>freeze(v?identity:"")
  useEffect(()=>{if(scope&&!confirm)freeze("")},[scope,confirm])
  return <><Live p={p} act={act}/>
    <div className="columns">
    <div className="stack">
      <article className="sheet block">
        <div className="section-head"><h2><Code2 size={19}/>原生构建与运行</h2>{info&&<Pill tone="good"><Check size={14}/>{info.independent?"已独立验收":"本地运行通过"}</Pill>}</div>
        {info?<><div className="measures">
            <div><b>{info.lint.actual_ets_files}</b><span>实检 ETS 文件</span></div>
            <div><b>{info.lint.issues}</b><span>静态问题</span></div>
            <div><b>{info.states}</b><span>实测状态</span></div>
          </div>
          <dl className="facts"><dt>运行环境</dt><dd>DevEco · FlowPhone</dd><dt>源码提交</dt><dd><Copy value={info.identity.sourceCommit} title={info.identity.sourceCommit.slice(0,15)}/></dd>
            <dt>原生验收时间</dt><dd>{stamp(info.tested,true)}</dd><dt>安装包</dt><dd><Copy value={info.identity.hapSHA256} title={info.identity.hapSHA256.slice(0,15)+"…"}/></dd></dl>
          <details><summary>查看实际 lint 覆盖文件</summary><ul className="filenames">{info.files.map(f=><li key={f}>{f}</li>)}</ul><Copy value={info.identity.lintSHA256} title={"检查清单 "+info.identity.lintSHA256.slice(0,15)}/></details>
          <div className="actions"><button type="button" className="secondary" disabled={busy} id="audit" onClick={()=>act("audit")}><ShieldCheck size={16}/>复核本地证据</button><button type="button" className="text" onClick={()=>goto("home")}>查看实测画面<ChevronRight size={15}/></button></div>
          <small>{info.independent?"复核只读取当前源码、制品、控件树与独立回执，不会重新运行应用。":"本地运行已记录。发布仍需独立验收、签名与华为绑定。"}</small></>:canBuild?
        <><p>使用已确认的设计生成 ArkTS。DevEco 会创建原生工程，构建 Release、执行静态检查，再在隔离模拟器中安装并按步骤验收。</p>
          <Alert>{p.spec.increment?.mode==="reuse"?"将复用之前的源码，不重新请求编码模型。":"如需生成源码将调用 "+p.model+"。"}只更新此项目在专用模拟器中的版本，不操作华为账号。</Alert>
          <button type="button" className="primary" id="start-build" disabled={busy} onClick={()=>set(true)}><Play size={15}/>{last?.type==="build"&&["failed","cancelled","interrupted"].includes(last.status)?"从安全阶段重试":"生成、构建并验收"}</button></>:
          <><p>{runningDesign?"正在生成验收步骤。完成后可进入设计页确认。":p.latest?(last?.type==="design"&&!!last.error?"上一步设计未完成。回到需求页查看原因、修改或重试。":"确认本版设计后才能构建。"):"已保留此版本，请在最新版本启动构建。"}</p><button type="button" className="secondary" onClick={()=>goto("design")}>{runningDesign?"查看设计进度":"前往需求与设计"}</button></>}
      </article>
      <Logs p={p}/>
      {p.latest&&p.info&&<BuildRepair busy={busy} submit={revise}/>}
    </div>
    <div className="stack">{p.checks&&<Tests p={p}/>}<article className="sheet block"><h2>本版证据</h2><p>只有版本、源码、HAP 摘要与模拟器实际运行标识一致时，才会记录本地通过。</p><small>版本码 {p.spec.versionCode} · {p.spec.bundle}</small></article></div>
    </div><Artifacts p={p}/>
    {confirm&&<ConfirmCall p={p} request={p.spec.request} action="code" busy={busy} close={()=>set(false)}
      accept={()=>{set(false);void act("build",{designHash:p.designHash,allowOnce:true})}}/>}
  </>
}
