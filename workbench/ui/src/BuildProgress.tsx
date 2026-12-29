// Derived from Appkin (Apache-2.0). Modified for HarmoFlow on 2026-12-29.
// Pinned sources and changes are listed in workbench/THIRD_PARTY.md.
import { useEffect, useState } from "react";
import type { Job } from "../shared/contracts";
import { buildStage, buildStages } from "../shared/build-progress";
import { Icon } from "./icons";
import { Square } from "lucide-react";

const labels = {
  prepare: "正在核对输入…",
  create: "正在生成 ArkTS…",
  build: "正在构建鸿蒙应用…",
  check: "正在执行原生验收…",
};
const steps = { prepare: "冻结设计", create: "生成源码", build: "鸿蒙构建", check: "质量验收" };

function duration(milliseconds: number) {
  const n = Math.max(0, Math.floor(milliseconds / 1000));
  return n < 60 ? n + " 秒" : Math.floor(n / 60) + " 分 " + n % 60 + " 秒";
}

export default function BuildProgress({ job: latestJob,stop }: { job: Job | null;stop:()=>Promise<unknown> }) {
  const [waiting,setWaiting]=useState(false)
  const job = latestJob && ["queued", "running"].includes(latestJob.status) ? latestJob : null;
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [job?.id]);
  const building = job?.type === "build";
  const stage = building ? job.buildProgress?.stage || buildStage(job.phase) || "prepare" : "prepare";
  const completed = building ? job.buildProgress?.completed || [] : [];
  const active = job?.status === "running";
  const started = job ? Date.parse(job.createdAt) : NaN;
  const updated = job ? Date.parse(job.buildProgress?.lastActivityAt || job.updatedAt) : NaN;
  return <section className="studio-progress studio-build-progress" aria-label="任务进度">
    <div className="studio-build-status" role="status" aria-live="polite">
      <Icon name="LoaderCircle" size={21} />
      <strong>{job?.status === "queued" ? "已加入队列" : job?.message || labels[stage]}</strong>
      {job&&(job.canStop||job.stopping)&&<button type="button" className="stop-job" id="stop-job" disabled={waiting||job.stopping} onClick={async()=>{setWaiting(true);try{await stop()}finally{setWaiting(false)}}}><Square size={12} fill="currentColor"/>{waiting||job.stopping?"停止中…":job.status==="queued"?"取消排队":"停止任务"}</button>}
    </div>
    {building && <ol className="studio-build-stages" aria-label="构建阶段">{buildStages.map(item =>
      <li key={item} aria-current={active && item === stage ? "step" : undefined} className={completed.includes(item) ? "is-complete" : active && item === stage ? "is-current" : ""}>
        <Icon name={completed.includes(item) ? "Check" : "Circle"} size={15} />
        {steps[item]}<span className="sr-only">{completed.includes(item) ? "，已完成" : active && item === stage ? "，进行中" : "，待开始"}</span>
      </li>)}</ol>}
    <p className="studio-build-time">{Number.isFinite(started) && `已用时 ${duration(now - started)} ·`} {Number.isFinite(updated) && `上次进展在 ${duration(now - updated)}前`}</p>
    <p>{job?.stopping?"正在等待本机任务安全退出。":job?.type==="design"?"完成后停在设计确认。可随时停止，保留需求及上次设计。":building&&!job?.canStop?"正在核实安装与运行结果。设备阶段结束前不强行中断。":building?"关闭页面不会停止。本地编译与静态检查会在当前阶段完成后安全停止。":"操作回执将保留在本版日志中。"}</p>
  </section>;
}
