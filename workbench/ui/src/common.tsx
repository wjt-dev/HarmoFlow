import { GuideButton, stopGuide } from "./Guide";
import { useEffect, useRef, useState, type ReactNode, createContext, useContext } from "react";
import { Activity, AlertTriangle, ArrowRight, Check, CheckCircle2, Circle, ClipboardCheck, Clock3, Copy as CopyGlyph, Info, LoaderCircle, LockKeyhole, Smartphone, X } from "lucide-react";
import type { Job, Official, Project, Tab, Group, Context } from "../shared/contracts";
import { advanceBuildProgress, type BuildProgress as StageProgress } from "../shared/build-progress";
import BuildProgress from "./BuildProgress";
import { projectUrl } from "./api";

export const tabs:Record<Tab,string>={home:"项目概览",design:"需求与设计",build:"构建与验收",store:"发布资料",review:"审核记录"}
export const jobNames:Record<string,string>={design:"需求设计",build:"原生构建与验收",audit:"复核验收证据",preflight:"发布预检",observe:"官方只读查询",opinion:"核对拒审意见",repair:"官方问题整改",preview:"正式提审预览",submit:"正式提审"}
export const jobStates:Record<string,string>={queued:"已排队",running:"运行中",succeeded:"已完成",failed:"执行失败",interrupted:"待核对",cancelled:"已停止"}
export const stateNames:Record<string,string>={EXAMPLE:"合成演练",IMPORTED:"已导入 · 待核验",IDEA:"待设计",DESIGNED:"待确认设计",CONFIRMED:"待构建",ARCHIVED:"本地已验收",VERIFIED:"本地运行通过"}
export function stamp(value:number|string|undefined|null,full=false){
  if(!value)return "暂无记录"
  const d=new Date(typeof value==="number"?value*1000:value)
  return d.toLocaleString("zh-CN",{...(full?{year:"numeric",month:"2-digit",day:"2-digit"} as const:{}),hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:false})
}
export function remoteLabel(o:Official|null){
  if(!o)return "未关联 AGC"
  if(o.requires_reconciliation)return "提交结果待核对"
  if(o.on_shelf && o.state===0 && o.observation==="OFFICIAL_ON_SHELF")return "已正式上架"
  if(o.review_failure)return "审核未通过"
  if(o.state===7)return o.submitted_by_harmoflow?"已提交，待刷新":"正式草稿 · 未提审"
  if(o.state===3)return "审核通过 · 待上架"
  if(o.state===12)return "预审中"
  if(o.state===4||o.state===5)return "审核中"
  return "需核对发布状态"
}
export function active(j?:Job){return !!j && ['queued','running'].includes(j.status)}
export function latestJob(p:Project):Job|undefined{
  const last=p.jobs[0]
  if(!last)return
  let phase:StageProgress|undefined
  for(const e of p.events.filter(e=>e.job===last.id))phase=advanceBuildProgress(phase,e.phase,e.created)
  return {...last,buildProgress:phase}
}
export const DialogError = createContext("")
export function Modal({title,children,close,wide=false,tutorial}:{title:string;children:ReactNode;close:()=>void;wide?:boolean;tutorial?:"create"|"revision"|"model"}){
  const message=useContext(DialogError)
  const el=useRef<HTMLDialogElement>(null)
  useEffect(()=>{const d=el.current!;d.showModal();return ()=>{stopGuide();d.close()}},[])
  return <dialog ref={el} aria-label={title} className={wide?"wide":""} onCancel={e=>{e.preventDefault();if(!stopGuide())close()}}>
    <div className="modal-title"><h2>{title}</h2>{tutorial&&<GuideButton topic={tutorial} id="dialog-guide">操作教程</GuideButton>}<button type="button" className="icon" aria-label="关闭窗口" onClick={close}><X/></button></div>
    <div className="modal-body">{message&&<Alert kind="danger">{message}</Alert>}{children}</div></dialog>
}
export function ProjectIcon({group,size=32}:{group:Group;size?:number}){
  const real=group.revisions.find(r=>r.bound)
  if(real)return <img width={size} height={size} alt="" className="appicon" src={projectUrl(real.id)+'/icon'}/>
  return <span className="appicon drawn" style={{width:size,height:size}}><ClipboardCheck size={Math.round(size*.64)} strokeWidth={1.8}/></span>
}
export function Pill({children,tone="muted"}:{children:ReactNode;tone?:string}){
  return <span className={"pill "+tone}>{children}</span>
}
export function Copy({value,title}:{value:string;title?:string}){
  const [state,set]=useState("")
  return <button type="button" className="copy" title={value} onClick={async()=>{try{await navigator.clipboard.writeText(value);set("已复制")}catch{set("请手动复制")}setTimeout(()=>set(""),1800)}}>{state||title||value}<CopyIcon/></button>
}
function CopyIcon(){return <CopyGlyph size={13}/>}
export function Alert({children,kind="info"}:{children:ReactNode;kind?:"info"|"warn"|"good"|"danger"}){
  const Mark=kind==="info"?Info:kind==="good"?CheckCircle2:AlertTriangle
  return <div className={"notice "+kind}><Mark size={17}/><div>{children}</div></div>
}
export function Live({p,act}:{p:Project;act:Context["act"]}){
  const j=latestJob(p)
  if(!j)return null
  if(active(j))return <BuildProgress job={j} stop={()=>act("stop",{job:j.id})}/>
  if(j.status==="cancelled")return <Alert><strong>{jobNames[j.type]}已停止</strong><p>{j.message}</p></Alert>
  if(j.error)return <Alert kind="danger"><strong>{jobNames[j.type]} · {jobStates[j.status]}</strong><p>{j.error}</p></Alert>
  return null
}
export function Timeline({p,goto}:{p:Project;goto:(tab:Tab)=>void}){
  const i=p.info,r=p.remote
  const rows:[Tab,string,string,boolean,boolean][]=[
    ["design","需求与设计",p.approved?"已冻结 "+(p.checks?.steps.length||0)+" 步验收设计":p.checks?"请核对控件和验收步骤":"填写想法，生成可核对的设计",!!p.approved,!p.approved],
    ["build","原生构建与验收",i?"Release · "+i.lint.actual_ets_files+" 个 ETS 文件 · "+i.states+" 个实测状态":"ArkTS · Hvigor · DevEco 模拟器",!!i,!!p.approved&&!i],
    ["store","发布资料",p.materials.missing.length?"本机清单待补 "+p.materials.missing.length+" 项":"本机清单已填完，仍需核实",!p.materials.missing.length,!!i],
    ["review","平台审核","本地版不连接发布账户",false,false]
  ]
  return <ol className="timeline">{rows.map(([to,name,detail,done,current],idx)=>
    <li key={name} className={done?"done":current?"current":"future"}>
      <button type="button" onClick={()=>goto(to)}><span className="point">{done?<Check size={14} strokeWidth={3}/>:current?<span/>:<Circle size={10}/>}</span><span className="line-copy"><b>{name}</b><small>{detail}</small></span>
        {current?<ArrowRight size={16}/>:!done&&idx>3?<LockKeyhole size={14}/>:null}</button>
    </li>)}</ol>
}
export function StatusBar({p}:{p:Project}){
  const j=p.jobs[0]
  if(active(j))return <Pill tone="blue"><LoaderCircle className="spin" size={14}/>{j.stopping?"正在停止":j.status==="queued"?"等待执行":jobNames[j.type]+"中"}</Pill>
  if(j?.status==="cancelled")return <Pill>已停止 · 结果保留</Pill>
  if(j?.error)return <Pill tone="amber"><AlertTriangle size={13}/>需要核对</Pill>
  if(p.remote)return <Pill tone={p.remote.on_shelf?"good":p.remote.review_failure?"red":"amber"}><Clock3 size={13}/>{remoteLabel(p.remote)}</Pill>
  return <Pill tone={p.info?"good":"blue"}>{p.info?<CheckCircle2 size={13}/>:<Activity size={13}/>}{stateNames[p.state]}</Pill>
}
