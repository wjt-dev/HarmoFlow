import {useState} from "react"
import type {Act, Overview, Project} from "../shared/contracts"
import {Alert,Modal} from "./common"

type Options={overview:Overview;choice:string;change:(v:string)=>void;model:string;onModel:(v:string)=>void;busy:boolean}
export function ConnectionPicker({model,onModel,busy}:Options){
  return <label>Codex 模型名（可留空）<input disabled={busy} maxLength={70} placeholder="留空时只保存需求"
    value={model==="default"?"":model} onChange={e=>onModel(e.target.value.trim()||"default")}/></label>
}

export function Profile({overview,close,act,busy}:{overview:Overview;close:()=>void;act:Act;busy:boolean}){
  const [model,set]=useState(overview.model)
  return <Modal title="模型与工具" close={close}>
    <h3>Codex CLI · {overview.codexEnabled?"已允许调用，连接未验证":"未启用"}</h3>
    <p>整理发布资料和演练不需要模型。要生成应用，先自行配置 Codex CLI，在 PowerShell 中设置
      <code> $env:HARMOFLOW_ENABLE_CODEX="1" </code> 后重新启动日常工作区。</p>
    <ConnectionPicker overview={overview} choice="codex" change={()=>{}} model={model} onModel={set} busy={busy}/>
    <small>只对新版本生效。请使用当前账号有权调用的模型，勿在此填写密钥。</small>
    <Alert>本地版仅接入 Codex CLI。保存设置不会发送请求。设计、生成源码会分别请求你确认，可能产生费用。</Alert>
    <div className="actions end"><button type="button" className="secondary" onClick={close}>取消</button>
      <button className="primary" disabled={busy||model===overview.model} type="button" onClick={async()=>{
        if(await act("model",{previous:overview.model,model}))close()
      }}>保存默认设置</button></div>
  </Modal>
}

export function ConfirmCall({p,request,action,busy,close,accept}:{p:Project;request:string;action:"design"|"code";busy:boolean;close:()=>void;accept:(v:string)=>void}){
  return <Modal title={action==="design"?"确认生成设计":"确认生成和构建"} close={close}>
    <h3>{p.spec.name} · {p.spec.versionName} / {p.spec.versionCode}</h3>
    <p>将通过 Codex CLI 调用 {p.model}，可能产生费用。请先检查需求里有没有敏感信息。</p>
    <blockquote>{request}</blockquote>
    <small>{action==="design"?"发送应用名和需求，生成设计及可检查的步骤。":"发送应用名、包名、版本、需求和设计。生成 ArkTS 后会构建、静态检查并在专用模拟器上运行。已有可复用源码时会跳过模型调用。"}</small>
    <div className="actions end"><button type="button" className="secondary" onClick={close}>取消</button>
      <button className="primary" disabled={busy} type="button" onClick={()=>accept("confirmed")}>仅允许本次任务</button></div>
  </Modal>
}
