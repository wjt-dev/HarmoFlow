import {ArrowRight,FileCheck2,ShieldCheck} from "lucide-react"
import type {Context} from "../shared/contracts"
import {Alert,Copy,Pill} from "./common"
import "./correction.css"

export function CorrectionPanel(ctx:Context){
  const {p,busy,act,summary,locate}=ctx
  const c=p.correction
  if(!c)return null
  const {kind,fields,needs}=c.action
  const label=(k:string)=>summary.fields.find(f=>f.key===k)?.label||"相关资料"
  const title={MATERIAL:fields.length?"修改发布资料":"核对商店素材",TECHNICAL:"复现技术问题",PROOF:"需要发布人补充证明",MANUAL:"请人工核对意见",SAFETY:"先核实原文来源"}[kind]
  const source={SIMULATED:"合成样本 · 非官方",DECLARED_HISTORY:"脱敏历史 · 未核实",OFFICIAL_SDK:"官方意见 · 已匹配"}[c.origin]
  const status=c.pending?"暂存尚未保存":c.changed?"修改已保存，待复核":c.stale?"资料已变更，需重新核对":"等待修改"
  const child=p.jobs.find(j=>j.type==="repair"&&j.status==="succeeded"&&j.result?.child&&j.result.event===c.event)?.result?.child
  return <article className="sheet block case-panel" id="correction" aria-label="本版整改">
    <div className="section-head"><h2><FileCheck2 size={18}/>{title}</h2><Pill tone={summary.offlineReview?"amber":"blue"}>{source}</Pill></div>
    {c.text&&<blockquote>{c.text}</blockquote>}
    <small>{p.spec.versionName} / {p.spec.versionCode} · 修改前为本机第 {c.baseline} 份资料</small>
    {kind==="MATERIAL"&&fields.length>0&&<>
      {!c.snapshot&&<div className="case-steps"><strong role="status">{status}</strong>
        <span>{c.pending?"请回到发布资料预览并保存，暂存不会用于复核。":c.changed?"对照修改前后内容，检查本机还缺哪些资料。":"按意见修改对应字段，再预览并保存到本机。"}</span>
      </div>}
      {!!c.delta.length&&<div className="case-changes">{c.delta.map(d=><div key={d.key}><b>{label(d.key)}</b>
        <div><small>修改前</small><span>{d.old||"原来未填"}</span></div>
        <div><small>已保存</small><span>{d.new}</span></div></div>)}</div>}
      {c.stale&&<Alert kind="warn">上次复核已失效。请保存当前修改并重新核对。</Alert>}
      <div className="actions">
        {!c.snapshot&&!c.pending&&c.changed&&<button type="button" className="primary" id="prepare-correction" disabled={busy}
          onClick={()=>act("recheck",{event:c.event,binding:c.binding,serial:c.serial})}>复核本机修改</button>}
        {fields.map(k=><button className="secondary" type="button" key={k} id={"correct-"+k} disabled={busy} onClick={()=>locate(k)}>
          {c.changed?"查看":"修改"}{label(k)}<ArrowRight size={14}/></button>)}
      </div>
      {c.snapshot&&<div className="case-result" role="status"><b><ShieldCheck size={16}/>本机复核已记录，尚未提审</b>
        <p>已对照第 {c.serial} 份本机资料。{c.missing.length?"本机还缺 "+c.missing.length+" 项资料。":""}演练不产生发布凭证。</p>
        {!!c.missing.length&&<button type="button" className="text" onClick={()=>locate(c.missing[0])}>补充{label(c.missing[0])}<ArrowRight size={14}/></button>}
      </div>}
    </>}
    {kind==="MATERIAL"&&needs.length>0&&<Alert kind="warn">
      请在华为 AppGallery Connect 核对这个应用和版本的商店资料，按意见更新{needs.join("、")}。
      {needs.includes("应用名称")&&"如果安装后显示的名称也要改，请同步检查原生工程并重新验收新包。"}
      这里不会替换官方素材或确认它们已通过。
    </Alert>}
    {kind!=="MATERIAL"&&!!needs.length&&<p>需核实{needs.join("、")}。{kind==="PROOF"?"请按真实情况准备原件。系统不会代填、签署或提交声明。":kind==="TECHNICAL"?"复现后才可修改源码，修复版仍需独立验收。":""}</p>}
    {kind==="PROOF"&&fields.length>0&&<div className="actions">{fields.map(k=>
      <button key={k} type="button" className="secondary" disabled={busy} onClick={()=>locate(k)}>核对{label(k)}<ArrowRight size={14}/></button>)}</div>}
    {kind==="TECHNICAL"&&!child&&<small>{summary.offlineReview?"离线记录不能调用模型或生成修复版本。":!p.latest?"已有更新版本，请先核对修复是否已包含。":p.provider?"当前模型连接未获准处理整改。":"核对原文后，可在下方授权本地复现。"}</small>}
    {child&&<button type="button" className="secondary" onClick={()=>ctx.selectVersion(child)}>查看本地回归版本 {child.split("-").at(-1)}</button>}
    <details className="case-proof"><summary>核对版本和证据</summary>
      <dl className="facts scope">
        {([["审核事件",c.event],["意见摘要",c.opinion],["签名包",p.remote?.signedApp],["源码提交",p.remote?.sourceCommit],
           ["提交回执",summary.offlineReview?null:p.remote?.submissionDigest],["修改前资料",c.beforeMaterials],
           ["已保存资料",c.currentMaterials],["本机复核",c.snapshot]] as const).map(([name,value])=>value?
           <div key={name}><dt>{name}</dt><dd><Copy value={value} title={value.slice(0,16)+"…"}/></dd></div>:null)}
      </dl><small>摘要用于比对本机演练记录，不能证明华为收到过这些资料。</small>
    </details>
  </article>
}
