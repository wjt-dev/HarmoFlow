import {useEffect,useLayoutEffect,useRef,useState} from "react"
import {Sparkles} from "lucide-react"
import type {Act,Overview,Project} from "../shared/contracts"
import {Alert,Modal} from "./common"
import {ConnectionPicker} from "./Providers"
import "./creation.css"

const fields=["name","model","request","versionName","code","bundle"] as const
type Key=typeof fields[number]
type Errors=Partial<Record<Key,string>>
const hints:Record<Key,string>={
  name:"填写手机桌面上显示的名称。",model:"",
  request:"写清点哪里、会发生什么。支持单页离线应用。",
  versionName:"给用户看，例如 1.0.0。",code:"用于区分安装包，每次更新要增大。",
  bundle:"例如 com.studio.notes。可改成自己的包名，创建后固定。"
}
const ids:Record<Key,string>={name:"app-name",request:"idea",versionName:"version-name",code:"version-code",bundle:"bundle-name",model:"idea-model"}
async function suggest(name:string){
  // Match the existing empty-bundle fallback for the same normalized app name.
  const hash=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(name))
  return "com.harmoflow.app"+Array.from(new Uint8Array(hash,0,5),n=>n.toString(16).padStart(2,"0")).join("")
}
type Props={previous?:Project;note:string;overview:Overview;close:()=>void;act:Act;busy:boolean;quick?:boolean}
export function Create({previous,note,overview,close,act,busy,quick=false}:Props){
  const [name,setName]=useState(previous?.spec.name||"")
  const [request,setRequest]=useState((previous?.spec.request||"")+(note?"\n改进要求 "+note:""))
  const last=previous?.spec.versionCode||0
  const [code,setCode]=useState(String(previous?last+1:1000001))
  const [versionName,setNameV]=useState(previous?.spec.versionName||"1.0.0")
  const [model,setModel]=useState(overview.model)
  const [connection,change]=useState(overview.provider?.id||"codex")
  const provider=overview.providers.find(t=>t.id===connection)
  const [edited,manual]=useState<string|null>(null)
  const [auto,offer]=useState({name:"",bundle:""})
  const [touched,touch]=useState<Partial<Record<Key,boolean>>>({})
  const [remote,server]=useState<Errors>({})
  const [message,warn]=useState("")
  const [target,focus]=useState<Key>()
  const form=useRef<HTMLDivElement>(null)
  const composing=useRef(false)
  const rules=overview.creationRules
  const clean=name.trim()
  const bundle=previous?.spec.bundle??edited??(auto.name===clean?auto.bundle:"")
  const values={name,request,versionName,code,bundle,model}
  const errors:Errors={...remote}
  for(const k of fields){
    if(previous&&(k==="name"||k==="bundle")||k==="model"&&provider)continue
    const v=values[k].trim(),r=rules[k]
    if(k==="bundle"&&edited===null&&!v)continue
    if(k==="code"){
      if(last>=r.max)errors.code="内部版本码已达上限，无法再递增。"
      else if(!/^[0-9]+$/.test(v)||v.length>10||Number(v)<r.min||Number(v)>r.max)errors.code=r.message
      else if(Number(v)<=last)errors.code="请输入大于 "+last+" 的整数。"
      continue
    }
    const length=Array.from(v).length
    if(!v&&k==="name")errors.name="请填写应用名称。"
    else if(!v&&k==="bundle")errors.bundle="请填写包名，或点「使用推荐」。"
    else if(length<r.min||length>r.max||/[\x00-\x08\x0b-\x1f\x7f]/.test(v)||r.pattern&&!new RegExp("^(?:"+r.pattern+")$","u").test(v))
      errors[k]=r.message
  }
  if(!previous){
    if(!errors.name&&overview.projects.some(p=>p.name===clean))errors.name="本机已有同名应用。请换个名称，或在原项目中新建版本。"
    if(bundle.trim()&&!errors.bundle&&overview.projects.some(p=>p.bundle===bundle.trim()))
      errors.bundle="本机已有这个包名。请换一个，或在原项目中新建版本。"
  }
  if(connection!=="codex"&&!provider)errors.model="此连接已失效，请重新选择。"
  useEffect(()=>{
    if(previous||edited!==null||!clean||errors.name)return
    let current=true
    suggest(clean).then(v=>{if(current)offer({name:clean,bundle:v})}).catch(()=>{
      if(current)manual("")
    })
    return ()=>{current=false}
  },[previous,clean,edited,errors.name])
  useLayoutEffect(()=>{
    if(!target||busy)return
    const el=target==="model"?form.current?.querySelector<HTMLElement>(".creation-model input:not([readonly]):not(:disabled),.creation-model [role=combobox]"):document.getElementById(ids[target])
    el?.focus({preventScroll:true});el?.scrollIntoView({block:"nearest",behavior:"instant"})
    focus(undefined)
  },[target,busy])
  function edit(k:Key){
    warn("")
    server(s=>{
      const next={...s};delete next[k]
      if(k==="name"&&edited===null)delete next.bundle
      return next
    })
  }
  const reveal=(k:Key)=>touch(old=>({...old,[k]:true}))
  function input(k:Key){
    return {id:ids[k],"aria-describedby":ids[k]+"-hint","aria-invalid":!!(touched[k]&&errors[k]),
      "aria-required":true,onBlur:()=>reveal(k)}
  }
  function help(k:Key,text=hints[k]){
    const error=touched[k]&&errors[k]
    return <small id={ids[k]+"-hint"} className={"creation-hint"+(error?" invalid":"")} aria-live="polite">{error||text}</small>
  }
  async function send(plan:boolean){
    if(busy||composing.current)return
    touch(Object.fromEntries(fields.map(k=>[k,true])))
    const invalid=fields.find(k=>errors[k])
    if(invalid){focus(invalid);return}
    warn("")
    const data={name:clean,request:request.trim(),bundle:bundle.trim(),versionName:versionName.trim(),code:Number(code),provider:connection,pin:provider?.digest,model:provider?.model||model.trim(),plan}
    const result=await act(previous?"revision":"create",data,"design",failure=>{
      const key=fields.find(k=>k===failure.field)
      if(key&&!(previous&&(key==="name"||key==="bundle"))){
        server({[key]:failure.message});focus(key)
      }else warn(failure.message)
    })
    if(result)close()
  }
  const locked=last>=rules.code.max
  return <Modal title={previous?"新建版本":"创建鸿蒙应用"} close={()=>{if(!busy)close()}} tutorial={previous?"revision":"create"}>
    <div className="creation-form" ref={form} onCompositionStart={()=>{composing.current=true}} onCompositionEnd={()=>{composing.current=false}}>
      <div className="two-input">
        <label>应用名称<input {...input("name")} disabled={busy||!!previous} value={name} placeholder="例如，出门清单" onChange={e=>{setName(e.target.value);edit("name")}}/>{help("name",previous?"沿用原应用名称。":hints.name)}</label>
        <div className="creation-model" onBlur={()=>reveal("model")}>
          <ConnectionPicker overview={overview} choice={connection} change={v=>{change(v);edit("model")}} model={model} onModel={v=>{setModel(v);edit("model")}} busy={busy}/>
          {help("model")}
        </div>
      </div>
      <label>应用需求<textarea {...input("request")} rows={4} value={request} disabled={busy} placeholder="例如，点一下勾选，再点一次取消，顶部显示还差几件。" onChange={e=>{setRequest(e.target.value);edit("request")}}/>{help("request")}</label>
      <div className="two-input">
        <label>版本名称<input {...input("versionName")} value={versionName} disabled={busy} onChange={e=>{setNameV(e.target.value);edit("versionName")}}/>{help("versionName")}</label>
        <label>内部版本码<input {...input("code")} value={code} disabled={busy||locked} inputMode="numeric" onChange={e=>{setCode(e.target.value);edit("code")}}/>{help("code",locked?errors.code:previous?"大于上版的 "+last+"。":hints.code)}</label>
      </div>
      <div>
        <div className="bundle-row"><label htmlFor="bundle-name">包名</label>{!previous&&edited!==null&&clean&&
          <button type="button" className="text" id="suggest-bundle" disabled={busy||!!errors.name} onClick={()=>{manual(null);edit("bundle")}}>使用推荐</button>}</div>
        <input {...input("bundle")} disabled={!!previous||busy} value={bundle} onChange={e=>{manual(e.target.value);edit("bundle")}} spellCheck={false} autoComplete="off" placeholder={clean?"例如 com.studio.notes":"填写应用名称后推荐包名"}/>
        {help("bundle",previous?"新版本沿用原包名，不能修改。":hints.bundle)}
      </div>
      {message&&<Alert kind="danger">{message}</Alert>}
      {previous&&<Alert>沿用可复用的资料。旧版安装包、验收和审核记录保持独立。</Alert>}
      {provider?<Alert>本版锁定 {provider.id} / {provider.model}。保存后再核对发送范围。</Alert>:!quick&&<small>只想先记下需求？模型名可以留空。要生成应用，请先启用 Codex 并填好模型名。</small>}
      <div className="actions end">
        <button type="button" className="text" disabled={busy} onClick={close}>取消</button>
        <button type="button" className={quick&&!provider?"secondary":"primary"} id="save-idea" disabled={busy||locked} onClick={()=>send(false)}>{provider?"保存并进入设计":quick?"仅保存需求":"保存需求"}</button>
        {quick&&!provider&&<button type="button" id="plan-now" className="primary" disabled={busy||locked} onClick={()=>send(true)}><Sparkles size={16}/>生成设计</button>}
      </div>
    </div>
  </Modal>
}
