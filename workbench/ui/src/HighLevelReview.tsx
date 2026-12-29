// Derived from Appkin (Apache-2.0). Modified for HarmoFlow on 2026-12-29.
// Pinned sources and changes are listed in workbench/THIRD_PARTY.md.
import { useEffect, useRef, useState } from "react";
import type { ElementType, ReactNode } from "react";
import { Icon } from "./icons";
export function InlineText({ value, label, change, editing, disabled, multiline = false, limit = 600, as: Tag = "p" }: { value: string; label: string; change: (value: string) => void; editing: (active: boolean) => void; disabled: boolean; multiline?: boolean; limit?: number; as?: ElementType }) {
  const [active, setActive] = useState(false), original = useRef(value), input = useRef<HTMLInputElement | HTMLTextAreaElement>(null);
  useEffect(() => { if (active) { input.current?.focus(); input.current?.select(); } }, [active]);
  useEffect(() => { if (active && multiline && input.current) { input.current.style.height = "auto"; input.current.style.height = `${input.current.scrollHeight}px`; } }, [active, value, multiline]);
  const begin = () => { if (!disabled) { original.current = value; setActive(true); editing(true); } };
  const finish = (cancel = false) => { if (cancel || !value.trim()) change(original.current); setActive(false); editing(false); };
  if (active) {
    const Editor = multiline ? "textarea" : "input";
    return <Tag className="outline-inline-container"><Editor className="outline-inline-input" ref={(element: HTMLInputElement | HTMLTextAreaElement | null) => { input.current = element; }} aria-label={label} value={value} maxLength={limit} disabled={disabled} rows={multiline ? 2 : undefined} onChange={event => change(event.target.value)} onBlur={() => finish()} onKeyDown={event => { if (event.key === "Escape") { event.preventDefault(); finish(true); } else if (event.key === "Enter" && (!multiline || event.ctrlKey || event.metaKey)) { event.preventDefault(); finish(); } }} /></Tag>;
  }
  return <Tag className="outline-inline-container"><button type="button" className="outline-inline-text" aria-label={`编辑${label}`} disabled={disabled} title="点击编辑，按 Esc 取消" onClick={begin} onKeyDown={event => { if (event.key === "Enter" || event.key === "F2") { event.preventDefault(); begin(); } }}><span>{value}</span><Icon name="NotebookPen" size={13} /></button></Tag>;
}
