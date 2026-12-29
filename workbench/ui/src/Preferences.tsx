import { useEffect, useState } from "react"
import { Moon, Sun, SlidersHorizontal, ChevronDown } from "lucide-react"

const root=document.documentElement
const sizes=[80,90,100,110,120]
const read=(key:string)=>{try{return localStorage.getItem('hf.'+key)}catch{return null}}
const save=(key:string,value:string)=>{try{localStorage.setItem("hf."+key,value)}catch{}}
const initial=read("theme")|| (window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light")
root.dataset.theme=initial==="dark"?"dark":"light"
const value=Number(read("size"))
root.dataset.size=String(sizes.includes(value)?value:100)

export function Appearance(){
  const [dark,set]=useState(root.dataset.theme==="dark")
  const [size,resize]=useState(root.dataset.size)
  useEffect(()=>{root.dataset.theme=dark?"dark":"light";save("theme",root.dataset.theme)},[dark])
  useEffect(()=>{root.dataset.size=size;save("size",size||"100")},[size])
  useEffect(()=>{
    function sync(e:StorageEvent){
      if(e.key==="hf.size"&&sizes.includes(Number(e.newValue)))resize(e.newValue!)
      if(e.key==="hf.theme"&&["dark","light"].includes(e.newValue||""))set(e.newValue==="dark")
    }
    window.addEventListener("storage",sync)
    return ()=>window.removeEventListener("storage",sync)
  },[])
  const label=dark?"切换到亮色":"切换到暗色"
  return <div className="appearance">
    <label title="界面大小 · 100% 为默认值" className="scale-picker"><SlidersHorizontal size={14}/><select id="ui-size" aria-label="界面大小" value={size} onChange={e=>resize(e.target.value)}>
      {sizes.map(n=><option key={n} value={n}>{n}%</option>)}</select><ChevronDown size={13}/></label>
    <button type="button" id="theme-toggle" title={label} aria-label={label} aria-pressed={dark} onClick={()=>set(v=>!v)}>{dark?<Sun size={18}/>:<Moon size={18}/>}</button>
  </div>
}

export function DisplayInfo(){
  const [description,show]=useState("")
  useEffect(()=>{
    const display=()=>{
      const size=root.dataset.size||"100"
      const scale=Number(size)/100
      const page=document.querySelector("main")?.getBoundingClientRect()
      const panel=page?Math.round(page.width/scale):0
      const right=document.getElementById("theme-toggle")?.getBoundingClientRect()
      const controls=right&&right.right<=innerWidth+1&&right.left>innerWidth/2&&right.top+scrollY<90
      const visible=root.scrollWidth<=root.clientWidth+1
      const select=document.getElementById("ui-size")
      const custom=select&&CSS.supports("appearance","base-select")&&getComputedStyle(select).appearance==="base-select"
      const pane=document.querySelector(".content")
      const motion=pane&&getComputedStyle(pane).animationName!=="none"?Math.round(parseFloat(getComputedStyle(pane).animationDuration)*1000):0
      show([root.dataset.theme==="dark"?"暗色":"亮色",size+"%","可用宽度 "+panel+" px",
        visible?"页面无横向溢出":"页面可左右滚动",controls?"右上角显示控件可用":"可在页首调整显示",custom?"主题下拉菜单":"系统下拉菜单",motion?"切页 "+motion+" ms":"已减少动态效果"].join(" · "))
    }
    display()
    window.addEventListener("resize",display)
    return ()=>window.removeEventListener("resize",display)
  },[])
  return <small>{description}</small>
}
