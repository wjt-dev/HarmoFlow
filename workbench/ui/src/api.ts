// Derived from Appkin (Apache-2.0). Modified for HarmoFlow on 2026-12-29.
// Pinned sources and changes are listed in workbench/THIRD_PARTY.md.
import type { Project, Job } from "../shared/contracts";
export class ApiError extends Error {
  constructor(readonly code: string, message: string, readonly status: number, readonly field?:string) { super(message); }
}
export function diagnosticSuffix(response: Response) {
  const id = response.headers.get("X-Diagnostic-Id");
  return id ? ` 诊断编号 ${id}` : "";
}
export async function api<T>(url: string, body?: unknown, method = body === undefined ? "GET" : "POST", signal?: AbortSignal): Promise<T> {
  const binary=body instanceof Blob
  const response = await fetch(url, { method, headers: { "Content-Type": binary?"application/octet-stream":"application/json", "X-HarmoFlow": "studio", "X-CSRF": document.querySelector<HTMLMetaElement>('meta[name="csrf"]')!.content }, body: binary?body:body === undefined ? undefined : JSON.stringify(body), signal });
  const result = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(result?.error?.code || "request_failed", (result?.error?.message || "操作没有完成，请核对本地服务。") + diagnosticSuffix(response), response.status, result?.error?.field);
  if (!result || typeof result !== "object" || Array.isArray(result) || !Object.keys(result).length) throw new Error("未取得完整回执");
  return result;
}
export const projectUrl = (id: string) => "/api/projects/" + encodeURIComponent(id);
export type { Project, Job };
