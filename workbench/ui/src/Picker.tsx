import {Children,isValidElement,useCallback,useMemo,useRef,type ReactNode} from "react"
import {h,nextTick,ref,shallowRef,type Component} from "vue"
import {ElOption,ElSelect} from "element-plus/es/components/select/index.mjs"
import type {State} from "@popperjs/core"
import {ElementHost} from "./ElementField"

type Choice={code:string;name:string;disabled?:boolean}
type Props={
  id:string;label:string;choices:Choice[];value:string;disabled?:boolean;multiple?:boolean;regions?:boolean
  change?:(v:string)=>void;describedBy?:string;invalid?:boolean;required?:boolean
}
type SelectAPI={focus:()=>void;toggleMenu:()=>void;selectOption:()=>void;expanded:boolean}
const scale=()=>parseFloat(getComputedStyle(document.documentElement).zoom)||1
function room(el:HTMLElement){
  const box=el.getBoundingClientRect(),modal=el.closest("dialog")
  const heads=modal?modal.querySelectorAll(".modal-title"):el.closest(".forms")?document.querySelectorAll(".tabs,.draft-head"):[]
  const edge=Math.max(8,...Array.from(heads).filter(n=>getComputedStyle(n).position==="sticky").map(n=>n.getBoundingClientRect().bottom+5))
  return {box,below:Math.min(innerHeight,window.visualViewport?.height??innerHeight)-box.bottom-13,above:box.top-edge-5}
}

// Popper observes nested scrolling and viewport changes. DOMRect and the
// viewport already use the same units. Convert once, at the CSS write boundary.
function popupOptions(id:string,multi:boolean){
  return {strategy:"fixed",modifiers:[
    {name:"flip",enabled:false},{name:"computeStyles",options:{adaptive:false,gpuAcceleration:false}},
    {name:"studioViewport",phase:"beforeWrite",enabled:true,requires:["computeStyles"],fn:({state}:{state:State})=>{
      const panel=state.elements.popper,anchor=state.elements.reference as HTMLElement
      const {box,above,below}=room(anchor)
      const up=state.placement.startsWith("top"),z=scale()
      const right=Math.min(innerWidth,document.documentElement.clientWidth)-8
      const width=Math.min(right-8,Math.max(box.width,(id==="ui-size"?106:158)*z))
      const x=Math.max(8,Math.min(id==="ui-size"?box.right-width:box.left,right-width))
      const h=Math.max(0,Math.floor((up?above:below)/z))
      Object.assign(state.styles.popper,{
        left:x/z+"px",top:(up?box.top-5:box.bottom+5)/z+"px",right:"auto",bottom:"auto",
        transform:up?"translateY(-100%)":"none",width:width/z+"px",maxHeight:h+"px"
      })
      panel.style.setProperty("--hf-list-height",Math.max(0,Math.min(304,h-(multi?44:2)))+"px")
      panel.dataset.side=up?"top":"bottom"
      if(multi)panel.querySelector('[role=listbox]')?.setAttribute("aria-multiselectable","true")
    }}
  ]}
}

function SelectHost({id,label,choices,value,disabled,multiple=false,regions=false,change,describedBy,invalid,required}:Props){
  const emit=useRef(change)
  emit.current=change
  const ctrl=useMemo(()=>shallowRef<SelectAPI>(),[])
  const isOpen=useMemo(()=>ref(false),[])
  const side=useMemo(()=>ref("bottom-start"),[])
  const brief=useMemo(()=>ref(false),[])
  const popup=useMemo(()=>popupOptions(id,multiple),[id,multiple])
  const fitListener=useRef<()=>void>(()=>{})
  const chosen=useMemo(()=>value?value.split(","):[],[value])
  const names=chosen.map(k=>choices.find(c=>c.code===k)?.name||k)
  const full=names.join("、")
  const observer=useRef<ResizeObserver|null>(null)
  const draw=useCallback((host:HTMLDivElement)=>{
    const prepare=()=>{
      if(isOpen.value)return
      const {below,above}=room(host)
      side.value=below<(multiple?122:82)*scale()&&above>below?"top-start":"bottom-start"
    }
    const fit=()=>{
      const text=host.querySelector<HTMLElement>(".hf-selection")
      if(!text||names.length<2){brief.value=false;return}
      const style=getComputedStyle(text),ctx=document.createElement("canvas").getContext("2d")
      if(ctx){ctx.font=style.fontWeight+" "+style.fontSize+" "+style.fontFamily;brief.value=ctx.measureText(full).width>text.clientWidth+1}
    }
    fitListener.current=fit
    const key=(e:KeyboardEvent)=>{
      if(e.isComposing||disabled)return
      prepare()
      if(e.key==="Escape"&&isOpen.value){
        e.preventDefault();e.stopPropagation();ctrl.value?.toggleMenu();ctrl.value?.focus()
      }else if(e.key==="Escape"&&host.closest("dialog")){
        // The closed select normally consumes Esc. Let the native dialog
        // dispatch its cancel event and keep its existing unsaved-edit guard.
        e.stopPropagation()
      }else if(e.key===" "&&!regions){
        e.preventDefault();e.stopPropagation();ctrl.value?.selectOption()
      }
    }
    const meta=()=>{
      const input=host.querySelector("input")
      if(!input)return
      input.setAttribute("aria-invalid",String(!!invalid))
      if(required)input.setAttribute("aria-required","true")
      const help=[multiple&&value?id+"-value":"",describedBy].filter(Boolean).join(" ")
      if(help)input.setAttribute("aria-describedby",help)
      else input.removeAttribute("aria-describedby")
      fit()
    }
    const labelText=brief.value&&names.length>1?names[0]+"等"+names.length+(regions?"个地区":"项"):full
    return h("div",{class:"hf-select-host",onPointerdownCapture:prepare,onKeydownCapture:key,
      onVnodeMounted:()=>{meta();if(multiple){const ro=new ResizeObserver(()=>fitListener.current());ro.observe(host);observer.current=ro}},
      onVnodeUpdated:meta,onVnodeBeforeUnmount:()=>observer.current?.disconnect()},[
      h(ElSelect as Component,{
        id,ref:ctrl,ariaLabel:label,modelValue:multiple?chosen:value,disabled:!!disabled,multiple,filterable:regions,
        // Reuse the long country list across open/close, and release it with its field.
        defaultFirstOption:regions,reserveKeyword:false,persistent:regions,showArrow:false,offset:5,
        noMatchText:"无匹配项，请换一个名称或地区码",noDataText:"暂无选项",emptyValues:[null,undefined],
        placeholder:regions?"搜索中文名或地区码，可多选":multiple?"请选择，可多选":choices.find(o=>!o.code)?.name||"请选择",
        teleported:true,appendTo:host.closest("dialog")||document.body,popperClass:"hf-popup hf-popup-"+id,
        placement:side.value,fallbackPlacements:[side.value],popperOptions:popup,
        onVisibleChange:(open:boolean)=>{isOpen.value=open;if(open)void nextTick(meta)},
        "onUpdate:modelValue":(v:string|string[])=>{
          const next=Array.isArray(v)?v.join(","):String(v??"")
          if(!disabled&&next!==value)emit.current?.(next)
        }
      },{
        default:()=>choices.map(o=>h(ElOption as Component,{
          key:o.code,value:o.code,label:regions?o.name+"（"+o.code+"）":o.name,
          disabled:o.disabled,"data-value":o.code
        },()=>[h("span",o.name),regions&&h("small","（"+o.code+"）"),regions&&o.code==="CN"&&h("em","推荐")])),
        ...(multiple?{
          tag:()=>names.length?h("span",{class:"hf-selection",id:id+"-value",title:full},labelText):null,
          footer:()=>h("div",{class:"hf-finish"},[
            h("span",{"aria-live":"polite"},"已选 "+chosen.length+" 项"),
            h("button",{type:"button",class:"text",onMousedown:(e:Event)=>e.preventDefault(),
              onClick:()=>{if(isOpen.value)ctrl.value?.toggleMenu();ctrl.value?.focus()}},"完成")
          ])
        }:{
          // A deferred catalogue can change the label while the stored code stays
          // the same (notably the empty option). The closed menu may be unmounted.
          label:({label:cached}:{label:string})=>h("span",choices.find(o=>o.code===value)?.name??cached)
        })
      })
    ])
  },[id,label,choices,value,disabled,multiple,regions,describedBy,invalid,required,chosen,ctrl,side,isOpen,brief,popup])
  return <ElementHost name={"hf-choice"+(multiple?" hf-multi":"")+(regions?" hf-regions":"")+" hf-id-"+id} code={value} draw={draw}/>
}

type Single={id:string;children:ReactNode;value?:string;disabled?:boolean;onPick?:(v:string)=>void;
  "aria-label"?:string;"aria-describedby"?:string;"aria-required"?:boolean;"aria-invalid"?:boolean}
export function Picker({id,value="",children,onPick,disabled,...attr}:Single){
  const choices=Children.toArray(children).flatMap(item=>{
    if(!isValidElement<{value?:string|number;children:ReactNode;disabled?:boolean}>(item)||item.type!=="option")return []
    return [{code:String(item.props.value??""),name:Children.toArray(item.props.children).join(""),disabled:!!item.props.disabled}]
  })
  return <SelectHost id={id} label={attr["aria-label"]||""} value={value} change={onPick} disabled={disabled}
    choices={choices} describedBy={attr["aria-describedby"]} required={attr["aria-required"]} invalid={attr["aria-invalid"]}/>
}

type MultiProps={id:string;value:string;label:string;options:Record<string,string>;change:(v:string)=>void;disabled?:boolean}
export function Multi({id,value,label,options,change,disabled}:MultiProps){
  const regions=id==="f-regions"
  const choices=useMemo(()=>{
    const pairs=Object.entries(options)
    if(regions)pairs.sort(([a,x],[b,y])=>a==="CN"?-1:b==="CN"?1:x.localeCompare(y,"zh-CN"))
    return pairs.map(([code,name])=>({code,name}))
  },[regions,options])
  const available=useMemo(()=>{
    const unknown=value.split(",").filter(k=>k&&!Object.hasOwn(options,k)).map(code=>({code,name:"原值待核对 · "+code}))
    return unknown.length?[...unknown,...choices]:choices
  },[choices,options,value])
  return <SelectHost id={id} label={label} choices={available} value={value} multiple regions={regions}
    change={change} disabled={disabled} required describedBy={id+"-help"}/>
}
