import {useRef,type ReactNode} from "react"
import {BookOpen,X} from "lucide-react"

const notes:Record<string,string>={
  quick:"新应用从需求开始，已签名的 .app 可以直接准备资料。合成演练只开放资料和审核记录，退出演练请按 README 启动日常工作区。",
  create:"写下谁在什么情况下会用它，再举一个点按后画面应怎样变化的例子。只想记录需求时可以不选模型。",
  revision:"版本码要大于上一版。确认应用名和包名，再核对新版本的需求与模型。",
  model:"每个版本单独锁定模型名。保存默认设置不会启动任务，已有版本保持原样。",
  home:"先看右上角的版本。实测画面和构建记录只属于选中的这一版。",
  design:"核对界面说明和预期的操作结果。确认会冻结设计，需要改动时新建版本。",
  build:"构建和模拟器验收分开记录。失败时查任务日志，先解决最早的报错。",
  testing:"每一步都要核对操作前后的可见结果。没有实测记录的步骤仅代表预期。",
  store:"点待补项可直接定位。暂存便于下次继续，预览差异并保存后才会加入历史。演练请勿填写真实身份。",
  review:"合成意见只能指导本机修改。点意见下方的字段按钮，改好后先预览和保存，再回到这里复核。"
}

export function stopGuide(){
  const tip=document.querySelector<HTMLDialogElement>("dialog.local-guide[open]")
  if(!tip)return false
  tip.close()
  return true
}

export function GuideButton({topic,id,children}:{topic:string;id?:string;children?:ReactNode}){
  const note=useRef<HTMLDialogElement>(null)
  return <>
    <button type="button" className="guide-entry" id={id} onClick={()=>note.current?.showModal()}><BookOpen size={15}/>{children??"使用教程"}</button>
    <dialog className="local-guide" ref={note} aria-label="使用提示" onCancel={e=>e.stopPropagation()}>
      <div className="modal-title"><h2>{children??"使用提示"}</h2><button type="button" className="icon" aria-label="关闭提示" onClick={()=>note.current?.close()}><X/></button></div>
      <div className="modal-body"><p>{notes[topic]||notes.quick}</p></div>
    </dialog>
  </>
}
