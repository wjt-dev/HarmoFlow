import {useRef, useState} from "react"
import {ExternalLink, X} from "lucide-react"
import type {Project} from "../shared/contracts"

const docs="https://developer.huawei.com/consumer/cn/"
const hw=["3+","8+","12+","16+","18+"]
const brasil=["AL","A6","A10","A12","A14","A16","A18"]
function parseResult(text:string):Record<string,string>{
  let source:unknown
  try{source=JSON.parse(text)}catch{throw Error("没有读到完整分级。请使用华为返回的原始结果。")}
  if(!source||typeof source!=="object"||Array.isArray(source)||!Object.keys(source).length)
    throw Error("请照录华为问卷的最终结果。")
  for(const [key,value] of Object.entries(source)){
    const allowed=key==="HW"?hw:key==="ClassInd"?brasil:[]
    if(typeof value!=="string"||!allowed.includes(value))throw Error("包含尚未核实的分级或地区，请先回到华为确认。")
  }
  return source as Record<string,string>
}
export function ratingText(text:string){
  try{return Object.entries(parseResult(text)).map(([k,v])=>(k==="HW"?"华为":"巴西")+" "+v).join("、")}
  catch{return text?"已保存的分级格式待核对":""}
}
export function RatingInput({project:p,id,value,onChange,help}:{project:Project;id:string;value:string;onChange:(v:string)=>void;help:string}){
  const [error,warn]=useState(""),[candidate,offer]=useState(""),[raw,paste]=useState("")
  const current=useRef(value)
  current.current=value
  const ref=useRef(0)
  let simple=""
  try{const v=parseResult(value);if(Object.keys(v).length===1&&v.HW)simple=v.HW}catch{}
  function reset(){++ref.current;offer("");warn("");paste("")}
  return <>
    <div className="rating-row">
      <select id={id} aria-describedby={help} aria-label="官方分级问卷结果" value={simple||(value?"multiple":"")} onChange={e=>{
        const next=e.target.value
        if(next==="multiple")return
        reset();onChange(next?JSON.stringify({HW:next}):"")
      }}>
        <option value="">未取得结果，先留空</option>
        {value&&!simple&&<option value="multiple" disabled>{ratingText(value)}</option>}
        {hw.map(v=><option key={v} value={v}>华为 {v}</option>)}
      </select>
      <a href={docs+"hdc-console"} rel="noreferrer" target="_blank">打开华为开发者中心 <ExternalLink size={13}/></a>
    </div>
    <div className="rating-links">
      <a href={docs+"doc/app/agc-help-release-app-rating-0000002313511005/"} rel="noreferrer" target="_blank">问卷图文步骤 <ExternalLink size={12}/></a>
      <details className="import-rating"><summary>粘贴已有分级</summary>
        <div className="import-body">
          <label htmlFor="official-rating-text">只粘贴官方分级字段（contentRate）</label>
          <textarea id="official-rating-text" aria-label="粘贴官方分级字段" autoComplete="off" rows={2} maxLength={256} placeholder="只粘贴分级字段的值，请勿粘贴账号信息或凭据" value={raw} onChange={e=>{++ref.current;paste(e.target.value);warn("");offer("")}}/>
          <button className="text" disabled={!raw.trim()} type="button" onClick={()=>{
            try{parseResult(raw.trim());offer(raw.trim());warn("")}catch(e){warn((e as Error).message)}
          }}>检查粘贴内容</button>
          <small>请核对实际版本。多地区结果请保留完整原值。<a href={docs+"doc/doccenter-connect-api/agc-help-connect-api-appendix-applevel-0000002271000745"} target="_blank" rel="noreferrer">华为分级取值说明</a></small>
          {error&&<small className="field-error" role="alert">{error}</small>}
          {candidate&&<div className="actions"><b>{p.spec.name} · {p.spec.versionCode} · {ratingText(candidate)}</b>
            <button type="button" className="secondary" onClick={()=>{onChange(candidate);reset()}}>确认填入分级</button>
            <button type="button" className="text" onClick={reset}><X size={13}/>取消</button></div>}
        </div>
      </details>
    </div>
  </>
}
