import {useCallback,useLayoutEffect,useRef,useState,type ReactNode} from "react"
import {createPortal} from "react-dom"
import {createApp,h,shallowRef,type VNode} from "vue"
import {ElForm,ElFormItem} from "element-plus/es/components/form/index.mjs"

// React owns the revision and draft. Vue patches the same component instance
// until its React host leaves the page, preserving the user's focus and input.
let serial=0
export function ElementHost({draw,name="",code}:{draw:(host:HTMLDivElement)=>VNode;name?:string;code?:string}){
  const root=useRef<HTMLDivElement>(null)
  const view=useRef(shallowRef(draw))
  useLayoutEffect(()=>{
    const el=root.current!
    const app=createApp({render:()=>view.current.value(el)})
    app.config.idPrefix="hf"+(++serial)
    app.mount(el)
    return ()=>app.unmount()
  },[])
  useLayoutEffect(()=>{view.current.value=draw},[draw])
  return <div className={"hf-element "+name} data-value={code} ref={root}/>
}

export function ElementField({label,control,required,state,bad,children}:{
  label:string;control:string;required:boolean;state?:string;bad?:boolean;children:ReactNode
}){
  const [slot,body]=useState<HTMLElement|null>(null)
  const mount=useCallback((node:unknown)=>{if(node instanceof HTMLElement)body(node)},[])
  const draw=useCallback(()=>h(ElForm,{labelWidth:220,labelPosition:"right",onSubmit:(e:Event)=>e.preventDefault()},()=>[
    h(ElFormItem,{for:control,required,label,labelPosition:"right"},{
      label:()=>h("span",{class:"hf-caption"},[
        h("span",{class:"label-main"},label+"："),
        state&&h("small",{class:"field-status"+(bad?" bad":"")},state)
      ]),
      default:()=>h("div",{ref:mount,class:"field-body"})
    })
  ]),[label,control,required,state,bad,mount])
  return <><ElementHost name="hf-form" draw={draw}/>{slot&&createPortal(children,slot)}</>
}
