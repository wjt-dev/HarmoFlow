/** Keep the native keyboard, type-ahead and accessibility tree. Reserve space before the native popup opens. */
function prepare(el:HTMLSelectElement){
  if(el.disabled||el.multiple||el.size>1||el.matches(":open"))return
  const scale=Number.parseFloat(getComputedStyle(document.documentElement).zoom)||1
  const edge=window.visualViewport?.height||window.innerHeight
  const desired=Math.min(348*scale,(el.options.length*40+21)*scale,edge*.48)
  const modal=el.closest("dialog")
  const rect=el.getBoundingClientRect()
  const safeTop=modal?(modal.querySelector(".modal-title")?.getBoundingClientRect().bottom??0):
    el.closest(".forms")?Math.max(0,...Array.from(document.querySelectorAll(".tabs,.draft-head")).filter(x=>getComputedStyle(x).position==="sticky").map(x=>x.getBoundingClientRect().bottom)):0
  const move=Math.min(rect.top-safeTop-10,rect.bottom+desired+12-edge)
  if(move>1){
    if(modal)modal.scrollBy({top:move/scale,behavior:"instant"})
    else window.scrollBy({top:move,behavior:"instant"})
  }
  const room=edge-el.getBoundingClientRect().bottom-10
  el.style.setProperty("--menu-available",Math.max(36,Math.floor(room/scale))+"px")
}
if(CSS.supports("appearance","base-select")&&CSS.supports("selector(select:open)")){
  document.addEventListener("pointerdown",e=>{
    if(e.button===0&&e.target instanceof HTMLSelectElement)prepare(e.target)
  },true)
  document.addEventListener("keydown",e=>{
    if(e.target instanceof HTMLSelectElement&&[" ","Enter","ArrowDown","ArrowUp","F4"].includes(e.key))prepare(e.target)
  },true)
}
