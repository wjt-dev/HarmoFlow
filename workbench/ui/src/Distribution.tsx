import {useRef,useState} from "react"
import {h,type Component} from "vue"
import {ElRadio,ElRadioGroup} from "element-plus/es/components/radio/index.mjs"
import {ElCheckbox} from "element-plus/es/components/checkbox/index.mjs"
import {ElementHost} from "./ElementField"
import {Multi} from "./Picker"
import type {Values} from "./PublishingFields"

export function allRegions(value:string,options:Values){
  const codes=value.split(","),known=Object.keys(options)
  return !!value&&known.length===codes.length&&new Set(codes).size===known.length&&codes.every(k=>Object.hasOwn(options,k))
}

// A saved range is an explicit snapshot. New countries and the reading note
// are never inferred from an existing record or a previous release.
export function Distribution({value,options,notice,change,disabled}:{
  value:string;options:Values;notice?:string;change:(v:Values)=>void;disabled:boolean
}){
  const all=allRegions(value,options)
  const [editing,setEditing]=useState(false)
  const previous=useRef("")
  const codes=Object.keys(options)
  const specific=!all&&(!!value||editing)
  const overseas=value.split(",").some(k=>k&&k!=="CN")
  function update(next:string){
    if(disabled||next===value)return
    change(notice?{regions:next,overseasNotice:""}:{regions:next})
  }
  function scope(next:string){
    if(next==="all"){
      previous.current=value
      setEditing(false)
      update(codes.join(","))
    }else{
      setEditing(true)
      if(all)update(previous.current)
    }
  }
  return <div className="distribution">
    <ElementHost name="hf-scope" draw={()=>h(ElRadioGroup as Component,{
      modelValue:all?"all":specific?"specific":"",disabled,ariaLabel:"发布国家或地区",name:"distribution",
      "aria-describedby":"f-regions-help","aria-required":"true","onUpdate:modelValue":scope
    },()=>[
      h(ElRadio as Component,{value:"all",id:"scope-all",disabled:!codes.length},()=>"本机目录中的全部地区"),
      h("p","按本机目录保存当前 "+codes.length+" 个国家或地区。新增地区请在华为后台确认。"),
      h("div",{class:"scope-choice"},[
        h(ElRadio as Component,{value:"specific",id:"scope-specific",onVnodeMounted:()=>{
          const input=document.querySelector<HTMLInputElement>("#scope-specific input")
          if(input)input.id="region-option"
        }},()=>"特定国家或地区"),
        !value&&options.CN&&h("button",{type:"button",class:"text",id:"recommend-cn",disabled,
          onClick:()=>{setEditing(true);update("CN")}},"推荐选择中国大陆（CN）")
      ]),
      h("p","仅在选定的国家或地区发布。")
    ])}/>
    {specific&&<Multi id="f-regions" label="发布地区" value={value} options={options} change={update} disabled={disabled}/>}
    {overseas&&<div className="scope-note">
      <ElementHost name="hf-notice" draw={()=>h(ElCheckbox as Component,{
        id:"overseas-notice",modelValue:notice===value,disabled,
        "onUpdate:modelValue":(checked:boolean)=>change({overseasNotice:checked?value:""})
      },()=>"我已核对境外分发与个人信息出境说明")}/>
      <p>仅作本版备忘。正式授权请在华为开发者中心阅读并确认。</p>
    </div>}
  </div>
}
