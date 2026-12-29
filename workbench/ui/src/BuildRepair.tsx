// Derived from Appkin (Apache-2.0). Modified for HarmoFlow on 2026-12-29.
// Pinned sources and changes are listed in workbench/THIRD_PARTY.md.
import { useState } from "react";
import { Icon } from "./icons";

export default function BuildRepair({ busy, submit }: { busy: boolean; submit: (description: string) => void }) {
  const [description, setDescription] = useState("");
  return <div className="studio-card studio-customize">
    <h2>根据使用反馈改进</h2>
    <p>说明操作、实际结果和期望。新版本会保留当前版本的需求和记录。</p>
    <label className="studio-input-label" htmlFor="app-repair">改进说明</label>
    <textarea id="app-repair" value={description} onChange={event => setDescription(event.target.value)} maxLength={3000} rows={4} disabled={busy} placeholder="描述你发现的问题，或补充需求" />
    <button type="button" className="studio-button secondary" disabled={busy || !description.trim()} onClick={() => submit(description.trim())}>转为新版本需求 <Icon name="Sparkles" size={16} /></button>
    <p className="studio-note">这里只记录使用反馈，华为审核意见由官方接口独立读取。</p>
  </div>;
}
