import {useEffect,useRef,useState} from "react"
import {ArrowRight,ChevronRight,ClipboardList,CodeXml,FileCheck2,GitBranch,PackageCheck,ScanSearch,ShieldCheck,Smartphone,X} from "lucide-react"
import {Pill} from "./common"
import "./repair-journey.css"

// Exercise a pure calculation with independent expected values, never a user's app.
const remainingBefore=(total:number,done:number)=>total+done
const remainingAfter=(total:number,done:number)=>total-done
const cases=[[3,1,2],[3,3,0],[3,0,3],[5,2,3]] as const
const steps=[
  ["问题描述",ClipboardList],["复现问题",ScanSearch],["修复与代码差异",CodeXml],["生成新版本",GitBranch],
  ["构建与静态检查",PackageCheck],["复验与设备验证",Smartphone],["签名与提审准备",ShieldCheck],["官方回执",FileCheck2]
] as const
const notes=[
  "清单里有三件事，勾掉一件后，顶部的剩余项数从 3 变成了 4。预期还剩 2 件。","","",
  "演练只替换计数函数。实际修复请保留原版，给改动分配新的版本码。",
  "本次没有生成 HAP。实际项目需重新构建并检查修改过的 ArkTS 文件。","",
  "准备签名包后，逐项核对应用、版本、证书和发布资料。",
  "演练没有连接发布平台。正式审核进度请在华为开发者中心查看。"
]
function Cases({after}:{after:boolean}){
  const run=after?remainingAfter:remainingBefore
  return <div className="repair-measure" role="table" aria-label="剩余项数">
    <div role="row"><span role="columnheader">总数 / 已完成</span><span role="columnheader">预期剩余</span><span role="columnheader">{after?"修改后":"原结果"}</span></div>
    {cases.map(([total,done,expected])=>{
      const actual=run(total,done)
      return <div key={total+"-"+done} role="row"><span role="cell">{total} / {done}</span><span role="cell">{expected}</span>
        <b role="cell" className={expected===actual?"":"mismatch"}>{actual}{expected!==actual&&" · 不符"}</b></div>
    })}
  </div>
}
export function RepairDemo({exit}:{exit:()=>void}){
  const [step,pick]=useState(0)
  const ref=useRef<HTMLElement>(null)
  const failures=(run:typeof remainingAfter)=>cases.filter(([total,done,expected])=>run(total,done)!==expected).length
  const before=failures(remainingBefore),after=failures(remainingAfter)
  const status=["模拟",before+" 组不符","改动 1 行","未创建","未运行",after?after+" 组不符":"仅函数","未执行","无回执"]
  useEffect(()=>{document.getElementById("repair-step-0")?.focus({preventScroll:true})},[])
  function show(i:number){
    pick(i)
    if(ref.current&&ref.current.getBoundingClientRect().width<660)
      requestAnimationFrame(()=>ref.current?.querySelector(".repair-evidence")?.scrollIntoView({block:"nearest",behavior:"instant"}))
  }
  return <section ref={ref} className="sheet repair-journey" id="repair-journey" aria-label="技术整改演练"
    onKeyDown={e=>{if(e.key==="Escape"&&!e.nativeEvent.isComposing)exit()}}>
    <div className="repair-top"><div><h2>技术整改演练 <Pill tone="amber">合成演练</Pill></h2>
      <small>纸间清单 · 剩余项数算错了 · 在浏览器中运行示例函数</small></div>
      <button type="button" className="secondary" id="exit-repair-demo" onClick={exit}><X size={15}/>退出演练</button></div>
    <div className="repair-grid">
      <ol>{steps.map(([title,Icon],i)=><li key={title}>
        <button type="button" id={"repair-step-"+i} aria-pressed={step===i} aria-controls="repair-evidence" onClick={()=>show(i)}>
          <Icon size={17}/><span>{title}</span><small>{status[i]}</small><ChevronRight size={14}/></button>
      </li>)}</ol>
      <div className="repair-evidence" id="repair-evidence" role="region" aria-live="polite" aria-label={steps[step][0]}>
        <h3>{steps[step][0]}</h3>
        {step===0?<blockquote>{notes[0]}</blockquote>:step===1?<Cases after={false}/>:step===2?<><p>勾选一项，剩余数应该减一。原来的计数函数把已完成的项又加了一遍。</p>
          <pre className="repair-diff" aria-label="源码差异"><span className="meta-line">remaining(total, done)</span><span className="removal">- return total + done</span><span className="addition">+ return total - done</span></pre>
          <Cases after/></>:step===5?<><p>用同一批输入复验计数函数，{cases.length} 组中有 {after} 组不符。</p><Cases after/><small>模拟器与真机验证尚未运行。</small></>:<p>{notes[step]}</p>}
        <div className="repair-more">{step<steps.length-1&&<button type="button" className="text" id="next-repair-step" onClick={()=>show(step+1)}>查看{steps[step+1][0]}<ArrowRight size={15}/></button>}</div>
      </div>
    </div>
  </section>
}
