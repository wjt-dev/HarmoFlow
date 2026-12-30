import {Multi,Picker} from "./Picker"
import {Distribution,allRegions} from "./Distribution"
import {ElementField,ElementHost} from "./ElementField"
import { useEffect, useState } from "react"
import {h,type Component} from "vue"
import {ElInput} from "element-plus/es/components/input/index.mjs"
import {api} from "./api"
import { ExternalLink, Sparkles } from "lucide-react"
import type { Field, Project } from "../shared/contracts"
import { RatingInput, ratingText } from "./RatingInput"

export type Values=Record<string,string>
export const contactKeys=["reviewerPhone","reviewerEmail","reviewerName"]
type ContactRead={id:string;serial:number;buffer:number;values:Values}
// A display snapshot never enters the dirty patch, project cache, URL or browser storage.
export function useContactFields(id:string,serial:number,cursor:{current:number},read:boolean){
  const [generation,bump]=useState(0)
  const [result,set]=useState<{scope:string;values?:Values;error?:string;conflict?:boolean}>()
  const scope=id+"/"+serial+"/"+generation
  const reload=()=>bump(n=>n+1)
  useEffect(()=>{
    if(!read){set(undefined);return}
    const request=new AbortController(),buffer=cursor.current
    api<ContactRead>("/api/materials/contacts",{id,serial,buffer},"POST",request.signal).then(data=>{
      if(request.signal.aborted)return
      if(buffer!==cursor.current){reload();return}
      if(data.id!==id||data.serial!==serial||data.buffer!==buffer||
         !contactKeys.every(k=>typeof data.values?.[k]==="string"))throw Error()
      set({scope,values:Object.fromEntries(contactKeys.map(k=>[k,data.values[k]]))})
    }).catch(e=>{
      if(request.signal.aborted)return
      if(buffer!==cursor.current){reload();return}
      const conflict=e?.status===409
      set({scope,conflict,error:conflict?"资料已更新。请保留当前编辑，再从审核记录重新打开发布资料。":"未能读取本版联系方式。请核对版本后重试。"})
    })
    return ()=>request.abort()
  },[id,serial,scope,read,cursor])
  const view=read&&result?.scope===scope?result:undefined
  return {values:view?.values,conflict:view?.conflict,unavailable:read&&!view?.values,error:view?.error,reload}
}
export type Choices={updated:string;sources:{country:string;category:string;age:string};
  groups:Record<string,{label:string;tags:Values}>;regions:Values;unavailable:Values}
type Edit=(patch:Values,clear?:boolean)=>void
const filing:Values={"0":"服务器设在中国大陆","1":"服务器设在中国大陆以外","2":"单机应用"}
const ai:Values={"0":"不涉及 AI 生成或合成服务","1":"涉及 AI 生成或合成服务"}
const types:Values={"1":"文本","2":"图片","3":"音频","4":"视频","5":"虚拟场景","-1":"其他"}
export function human(key:string,value:string,opts?:Choices){
  if(!value)return ""
  if(key==="overseasNotice")return "已核对本版所选地区的境外分发说明"
  if(key==="regions"&&opts&&allRegions(value,opts.regions))return "全部 "+Object.keys(opts.regions).length+" 个国家或地区（当前本机目录）"
  if(key==="regions")return value.split(",").map(s=>opts?.regions[s]||s).join("、")
  if(key==="category")return opts?.groups[value]?.label||value
  if(key==="tag")return Object.values(opts?.groups||{}).map(g=>g.tags[value]).find(Boolean)||value
  if(key==="ageRating")return ratingText(value)
  if(key==="filing")return filing[value]||value
  if(key==="aiDeclaration")return ai[value]||value
  if(key==="aiTypes")return value.split(",").map(v=>types[v]||v).join("、")
  return value
}

export function suggest(p:Project,choices:Choices){
  const primary=p.spec.name.toLowerCase(),usage=(p.spec.request+" "+(p.materials.values.shortDescription||"")).toLowerCase()
  let best:{category:string;tag:string;key:string;score:number}|undefined
  const generic=new Set(["工具","应用","生活","软件","页面","手机","系统","服务","网络","登录","其他","数字","启动","默认","按钮","选择"])
  for(const [category,group] of Object.entries(choices.groups)){
    for(const [tag,title] of Object.entries(group.tags)){
      const name=title.toLowerCase()
      if(generic.has(name)||name.length<2)continue
      const matches=[name]
      if(name.length>2)for(let n=0;n<name.length-1;n++)matches.push(name.slice(n,n+2))
      for(const key of matches){
        if(generic.has(key))continue
        const weight=primary.includes(key)?10:usage.includes(key)?4:0
        if(!weight)continue
        const score=weight+(key===name?3:0)+Math.min(4,usage.split(key).length-1)
        if(score>=(key===name?8:10)&&(!best||score>best.score))best={category,tag,key,score}
      }
    }
  }
  return best
}

export function Recommendation({p,choices,change,values,disabled}:{p:Project;choices:Choices;change:Edit;values:Values;disabled:boolean}){
  const item=suggest(p,choices),group=item&&choices.groups[item.category]
  const applied=!!item&&values.category===item.category&&values.tag===item.tag
  return <>
    {item&&group&&<section className="suggestion"><div><b><Sparkles size={15}/> 建议 {group.label} → {group.tags[item.tag]}</b>
      <small>名称或需求包含「{item.key}」，与标签匹配。采用后仍可更改。</small></div>
      <button type="button" id="adopt" className="secondary" disabled={applied||disabled} onClick={()=>change({category:item.category,tag:item.tag})}>{applied?"已选择":"采用推荐"}</button></section>}
    <small>这里只列出部分常用地区和分类，方便整理草稿。建议来自本机文字匹配。正式分发范围和标签请在华为控制台核实。</small>
  </>
}
const guidance:Values={
  shortDescription:"用一句话告诉商店里的用户，这个版本能帮他们做什么。可从已确认的应用需求里提炼。",
  description:"按真实功能写使用场景和主要操作，帮助用户判断是否适用。请展开说明，和一句话介绍区分开。",
  reviewerGuide:"按已验收版本写出从首次打开到完成主要功能的步骤和预期结果，方便审核员复现。不要填个人账号或密码。",
  privacyFacts:"对照代码、权限与第三方服务，说明读取哪些数据、存放在哪里、是否发送给其他人，供核对隐私声明。",
  publisher:"个人填华为开发者账号的实名姓名，企业填认证公司全称。在账号的实名认证资料里核对，用于确认谁发布这款应用。",
  support:"填你实际维护、愿意向用户公开的邮箱、电话或 HTTPS 客服网页。上架后用户可以通过它求助。",
  regions:"选这款应用计划上架的国家或地区，可多选。按实际服务范围决定。选择中国大陆时还需核对权属。",
  category:"按最主要的用途选择商店分类。可先看下方目录或采用本机建议，再对照华为应用信息确认。",
  tag:"先选分类，再从对应的标签里选最能代表核心功能的一项，方便用户在商店找应用。",
  filing:"按实际联网方式与服务器所在地，对照华为的应用类型选择。单机选项需核实是否符合条件。此项不代表已办妥备案。",
  aiDeclaration:"核对用户能否在应用里用 AI 生成内容，也要检查随包内容和服务。仅开发时用了 AI 写代码，不能据此选“涉及”。不确定时按华为当前表单核实。",
  aiTypes:"在本版实际提供的生成能力中多选，供华为核对相应声明。其他类型需按平台要求补充。",
  privacyPolicy:"在华为的隐私政策管理中核对本应用正式托管的网址，填公开可访问的 HTTPS 链接。工作台只检查格式，仍需用签名版真机打开验证。",
  privacyLabels:"对照实际数据行为和第三方服务，按华为隐私标签表单说明收集、使用及共享的数据和目的。填写后仍需在平台核对。",
  rights:"选中国大陆后需填。对照本应用的权属证明，说明材料名称、权利人和授权范围。原件单独保管，实际所需资质请向平台核实。",
  ageRating:"先在华为选择本应用和待发布版本，依次进入「应用上架 → 版本信息 → 内容分级 → 设置 → 填写调查问卷」。如实验证后，只照录最终确认的分级，用于商店展示。不要自行估计。",
  reviewerName:"填审核期间能回答问题的本人或授权联系人真实姓名。仅供审核联系，不作为公开客服。",
  reviewerPhone:"填写该联系人在审核期间能接听的号码。本人还须在华为页面完成验证。请勿在这里输入验证码。",
  reviewerEmail:"填写该联系人能及时查收的邮箱，用于接收审核沟通。请与华为后台的审核联系人资料核对。"
}
const shortHelp:Values={
  shortDescription:"一句话说清这个版本有什么用。",description:"写实际用途、主要功能和使用方法。",
  reviewerGuide:"写出审核员可重复的操作和预期结果。",privacyFacts:"说明数据从哪里来、存在哪里、发给谁。",
  publisher:"个人填华为实名姓名，企业填认证全称。",support:"这是所有用户都能看到的联系方式。",
  regions:"按实际服务范围多选。",category:"按应用的主要用途选择。",tag:"先选分类，再选最贴切的一项。",
  filing:"核对联网方式和服务器所在地。",aiDeclaration:"仅开发时用过 AI 写代码，不代表应用提供生成服务。",
  aiTypes:"选择本版实际提供的生成能力。",privacyPolicy:"填写华为托管的正式 HTTPS 链接。",
  ageRating:"照录华为本版问卷的最终结果。",privacyLabels:"列出收集、使用和共享的数据及目的。",
  rights:"在中国大陆发布时核对证明材料和授权范围。",reviewerName:"填能回答审核问题的真实联系人。",
  reviewerPhone:"须能接听，并在华为完成验证。",reviewerEmail:"填写审核期间能查收的邮箱。"
}
const hints:Values={
  publisher:"与华为实名认证一致",support:"公开邮箱、电话或 HTTPS 客服页",
  shortDescription:"一句话说明这个版本的用途",description:"主要用途、特色和操作方式",
  reviewerGuide:"从打开应用到看到结果",privacyFacts:"实际读取、存储与传输的内容",
  privacyPolicy:"https://",privacyLabels:"数据种类、用途和共享情况",
  rights:"本应用的证明材料及授权范围",reviewerName:"请输入姓名",reviewerPhone:"请输入手机号码",reviewerEmail:"请输入邮箱"
}
const accessibleLabels:Values={publisher:"发布主体",support:"公开客服邮箱、电话或网址",regions:"发布地区",category:"应用分类",tag:"主标签",filing:"适用备案类型",aiDeclaration:"AI 生成内容声明",ageRating:"官方分级问卷结果"}
const mistakes:Values={support:"请输入可公开的邮箱、电话或以 https:// 开头的客服网址。",privacyPolicy:"请填完整的 HTTPS 网址，包括域名。不能包含空格、账号或密码。",
  reviewerPhone:"请核对联系电话，使用 7 至 15 位数字，可加国家或地区码。",reviewerEmail:"邮箱需要用户名、@ 和完整域名。",description:"应用介绍和一句话介绍相同，请补充使用场景或主要操作。"}
export function correction(key:string,message?:string){
  if(!message||message.includes("凭据"))return message
  return mistakes[key]||message
}
export function needed(key:string,values:Values){
  return key==="overseasNotice"?false:key==="rights"?(values.regions||"").split(",").includes("CN"):key==="aiTypes"?values.aiDeclaration==="1":true
}
export function FieldEditor({p,f,values,stored,changed,change,choices,error,missing,waiting,temporary,removed,disabled}:{
  p:Project;f:Field;values:Values;stored:boolean;change:Edit;choices?:Choices;error?:string;missing:boolean;changed:boolean;waiting:boolean;temporary:boolean;removed:boolean;disabled:boolean
}){
  const [touched,touch]=useState(false)
  const key=f.key,id="f-"+key,value=values[key]||"",group=choices?.groups[values.category]
  const [errorVisible,reveal]=useState(!!error)
  const [composing,compose]=useState(false)
  useEffect(()=>{
    if(!error){reveal(false);return}
    if(errorVisible||composing)return
    if(document.activeElement?.id!==id){reveal(true);return}
    const t=window.setTimeout(()=>reveal(true),340)
    return ()=>clearTimeout(t)
  },[error,errorVisible,composing,id,value])
  if(key==="aiTypes"&&values.aiDeclaration!=="1")return null
  const labels:Values={...accessibleLabels,filing:"备案所用的应用类型",support:"公开客服联系方式",privacyPolicy:"正式隐私政策网址",rights:"应用权属证明说明",reviewerGuide:"给审核员的操作说明",privacyFacts:"应用如何处理数据",ageRating:"年龄分级问卷结果",aiDeclaration:"AI 生成与合成内容声明"}
  const label=key==="regions"?"AppGallery 华为应用市场":labels[key]||f.label
  const single:Record<string,Values>={category:Object.fromEntries(Object.entries(choices?.groups||{}).map(([code,g])=>[code,g.label])),tag:group?.tags||{},filing,aiDeclaration:ai}
  const box=single[key]
  const update=(v:string)=>change({[key]:v})
  const wide=["description","shortDescription","regions","privacyPolicy","rights","aiTypes","ageRating","privacyLabels","reviewerGuide","privacyFacts"].includes(key)
  const multiline=["description","reviewerGuide","privacyFacts","privacyLabels","rights"].includes(key)
  const req=needed(key,values)
  const wrong=!waiting&&errorVisible&&error
  const confirmEmpty=touched&&!waiting&&missing&&!error&&req&&!removed&&!value.trim()
  const description=id+"-help"
  const state=wrong?"请修正":removed?"将清除":waiting&&changed?"检查中":missing&&req?"待填写":changed?temporary?"已暂存":"未保存":stored?"已保存":value?"本机已填":req?"待填写":"按需填写"
  const name=accessibleLabels[key]||f.label
  const attr={"aria-label":name,"aria-describedby":description+(wrong||confirmEmpty?" "+id+"-error":""),"aria-invalid":!!wrong,"aria-required":req}
  const hint=hints[key]||""
  return <div className={(wide?"span-both ":"")+"field"+(wrong?" has-error":"")} id={"item-"+key}
    onCompositionStart={()=>compose(true)} onCompositionEnd={()=>compose(false)} onBlur={e=>{if(e.target.id===id&&!document.getElementById(id+"-panel")?.contains(e.relatedTarget))touch(true)}}>
    <ElementField label={label} control={key==="regions"?"region-option":id} required={req}
      state={f.private||state==="待填写"&&!confirmEmpty?"":state} bad={!!wrong}>
    {key==="ageRating"?<RatingInput project={p} value={value} id={id} help={description} onChange={update}/>:
     !choices&&["regions","category","tag"].includes(key)?<Picker id={id} disabled {...attr}><option>等待目录加载</option></Picker>:
      key==="regions"?<Distribution value={value} options={choices!.regions} notice={values.overseasNotice} disabled={disabled} change={change}/>:
      box?<Picker {...attr} id={id} value={value} disabled={disabled||key==="tag"&&!group} onPick={v=>{
        if(key==="category")change({category:v,tag:""})
        else if(key==="aiDeclaration"&&v!=="1")change({aiDeclaration:v,aiTypes:""})
        else update(v)
      }}>
        <option value="">{key==="tag"&&!group?"请先选择应用分类":"请选择，未确认可先留空"}</option>
        {value&&!box[value]&&<option value={value}>原值待核对 · {value}</option>}
        {Object.entries(box).map(([k,v])=><option key={k} value={k}>{v}{key==="category"||key==="tag"?" · "+k:""}</option>)}
      </Picker>:key==="aiTypes"?<Multi id={id} label={name} value={value} options={types} change={update} disabled={disabled}/>:
      f.private?<ElementHost name="hf-contact" draw={()=>h(ElInput as Component,{
        id,type:"text",modelValue:value,disabled,maxlength:f.limit,placeholder:hint,autocomplete:"off",
        inputmode:key==="reviewerPhone"?"tel":key==="reviewerEmail"?"email":"text",
        spellcheck:false,autocapitalize:"off",...attr,"onUpdate:modelValue":update
      })}/>:
      multiline?<textarea id={id} {...attr} rows={key==="description"?4:2} maxLength={f.limit} value={value} placeholder={hint} onChange={e=>update(e.target.value)}/>:
      <input id={id} type="text" {...attr} value={value} maxLength={f.limit} placeholder={hint} autoComplete="off" onChange={e=>update(e.target.value)}/>}
    {/* On blur the next target may already be under a pressed pointer. Show
        the empty state in the existing label, without inserting another row. */}
    {wrong?<small className="field-error" role="status" id={id+"-error"}>{correction(key,error)}</small>:
      confirmEmpty?<span className="sr-only" id={id+"-error"}>这项还没填，可先保存其他资料。</span>:null}
    {f.private?<span className="sr-only" id={description}>{guidance[key]}</span>:<div className="field-foot">
      <details className="field-more">
        <summary id={description} aria-label={label+"填写说明"}>{key==="regions"&&value.split(",").includes("CN")?"包含中国大陆，请在「隐私与权属」核对权属材料。":shortHelp[key]}</summary>
        <small className="field-help" id={"detail-"+key}>{guidance[key]}
      {key==="privacyPolicy"&&<> <a href="https://developer.huawei.com/consumer/cn/doc/App/agc-help-privacy-policy-app-0000002282162168/" target="_blank" rel="noreferrer">配置隐私政策 <ExternalLink size={12}/></a></>}
      {key==="filing"&&<> <a href="https://developer.huawei.com/consumer/cn/doc/app/agc-help-publish-api-data-appinfo-0000002236041454" target="_blank" rel="noreferrer">华为字段说明 <ExternalLink size={12}/></a></>}
        </small>
      </details>
      {!f.private&&!box&&!["ageRating","regions","aiTypes"].includes(key)&&<span className="word-count"> {value.length}/{f.limit}</span>}
    </div>}
    {removed&&<small>保存后会清除这一项。撤销暂存可找回上次保存的内容。</small>}
    </ElementField>
  </div>
}
