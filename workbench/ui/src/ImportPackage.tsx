import {useEffect,useRef,useState} from "react"
import {Archive,ArrowRight,Check,FileArchive,LoaderCircle,ShieldCheck,Cloud} from "lucide-react"
import type {Act,Context,LocalPackage,Overview,Project,Readback} from "../shared/contracts"
import {api} from "./api"
import {Alert,Copy,Modal,stamp} from "./common"

type Found={id:string;name:string;proof:boolean;linked:boolean}
type Inspection={preview:string;package:LocalPackage;existing:Found|null}
function Receipt({x}:{x:LocalPackage}){
  return <div className="package-receipt">
    <div className="section-head"><h3><ShieldCheck size={17}/>本机 SDK 验签通过</h3><small>{stamp(x.checked,true)}</small></div>
    <dl className="facts"><dt>包名</dt><dd>{x.bundle}</dd><dt>版本</dt><dd>{x.versionName} · {x.versionCode}</dd>
      <dt>Profile App ID</dt><dd>{x.appId}</dd><dt>Profile 有效至</dt><dd>{stamp(x.validUntil,true)}</dd>
      <dt>签名包摘要</dt><dd><Copy title={x.signed.slice(0,16)+"…"} value={x.signed}/></dd></dl>
    <details><summary>查看完整 SHA-256</summary>{[[".app",x.signed],["HAP",x.hap],["证书",x.cert],["Profile",x.profile]].map(([name,val])=>
      <div className="hash-row" key={name}><b>{name}</b><code>{val}</code></div>)}</details>
  </div>
}

export function ImportPackage({close,act,busy,overview,review}:{close:()=>void;act:Act;busy:boolean;overview:Overview;review:(id:string)=>void}){
  const [pending,setPending]=useState(false),[error,setError]=useState(""),[name,label]=useState("")
  const [result,setResult]=useState<Inspection|null>(null)
  const input=useRef<HTMLInputElement>(null),req=useRef<AbortController|null>(null)
  useEffect(()=>()=>{req.current?.abort()},[])
  async function inspect(file:File){
    if(req.current||busy)return
    setError("");setResult(null)
    if((!file.name.toLowerCase().endsWith(".app")||file.size>128*1024*1024||!file.size)){
      setError("请选择完整的 .app 文件，大小不超过 128 MB。");return
    }
    const c=req.current=new AbortController()
    setPending(true)
    try{
      const data=await api<Inspection>("/api/import/inspect",file,"POST",c.signal)
      if(c.signal.aborted)return
      label(data.existing?.name||overview.projects.find(g=>g.bundle===data.package.bundle)?.name||"")
      setResult(data)
    }catch(e){if(!c.signal.aborted)setError((e as Error).message)}
    finally{if(!c.signal.aborted)setPending(false);req.current=null}
  }
  return <Modal title="发布已有应用" close={()=>{if(!busy)close()}}>
    {!result?<><p>已有鸿蒙安装包？直接核对签名并准备发布资料。无需填写开发需求，也不会调用模型或重新构建。</p>
      <div className="release-file-drop"><label htmlFor="release-file"><FileArchive size={19}/>选择已签名的 .app</label>
      <input id="release-file" type="file" accept=".app" ref={input} disabled={pending||busy} onChange={e=>{
        const file=e.target.files?.[0];e.target.value="";if(file)void inspect(file)
      }}/>
      <small>使用 DevEco Studio 导出的正式发布包。需安装 cryptography 并设置 DEVECO_STUDIO_HOME。仅传给本机工作台。支持单 entry、无额外权限的普通应用，最大 128 MB。</small></div>
      {pending&&<p role="status"><LoaderCircle size={16} className="spin"/> 正在核对版本、证书与发布 Profile…</p>}
      {error&&<div role="alert"><Alert kind="danger">{error}</Alert></div>}
    </>:<>
      <Receipt x={result.package}/>
      {result.existing?<Alert kind="good"><strong>{result.existing.name} · 已有相同签名包</strong><p>{result.existing.proof?"已匹配本版源码、HAP 和独立验收。":"未找到完整的独立验收。"}
        {result.existing.linked?"保留已关联的华为记录。":""}打开原资料，不会新增版本或覆盖草稿。</p></Alert>:<>
        <label>工作台显示名称<input id="import-name" value={name} maxLength={30} onChange={e=>{label(e.target.value);setError("")}} placeholder="只用于在本机区分应用"/></label>
        <Alert kind="warn">将把这个签名包保存在当前 Windows 用户目录。还需独立验收、静态检查、开发者授权和官方草稿核对，当前不能提审。</Alert></>}
      <small>仅在你有权处理该应用时继续。本机验签不代表华为已确认开发者身份或同意上架。</small>
      {!result.existing&&!name.trim()&&<small id="import-name-hint">请填写应用在工作台里显示的名称。</small>}
      {error&&<div role="alert"><Alert kind="danger">{error}</Alert></div>}
      <div className="actions end"><button type="button" disabled={busy} className="secondary" onClick={()=>{setResult(null);setError("");requestAnimationFrame(()=>input.current?.focus())}}>重新选择</button>
        <button type="button" id="open-import" className="primary" disabled={busy||!name.trim()} onClick={()=>act("import",{
          localOnly:true,name,preview:result.preview,signed:result.package.signed
        },"store",e=>setError(e.message))}><Check size={15}/>{result.existing?"打开原版发布资料":"仅导入本机并填写资料"}</button></div>
    </>}
  </Modal>
}

export function Imported({p,goto}:Context){
  const x=p.incoming!
  return <div className="columns">
    <article className="sheet block"><h2><FileArchive size={18}/>本机导入的签名包</h2><Receipt x={x}/>
      <p>此版本没有导入源码，无法直接修改或重新编译。你可以保留原开发流程，在这里准备资料。</p>
      <button className="primary" type="button" onClick={()=>goto("store")}>准备发布资料<ArrowRight size={16}/></button></article>
    <article className="sheet block"><h2><Cloud size={18}/>还缺哪些依据</h2>
      <p>需要能与本版 HAP 和源码对应的独立功能验收、静态检查覆盖，以及开发者授权、真机与发布证明。</p>
      <Alert kind="warn">当前仅记录本机验签，不会把已签名视为通过测试或已上架。</Alert>
      <button type="button" className="secondary" onClick={()=>goto("review")}>查看发布边界</button></article>
  </div>
}
