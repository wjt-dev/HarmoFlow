// Derived from Appkin (Apache-2.0). Modified for HarmoFlow on 2026-12-29.
// Pinned sources and changes are listed in workbench/THIRD_PARTY.md.
// Job, Project, BuildArtifact and JobStatus retain the upstream identifiers.
// The remaining wire fields describe HarmonyOS versions, local evidence and scoped official observations.
export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "interrupted" | "cancelled";
export type Job = {
  buildProgress?: import("./build-progress").BuildProgress; id: string; projectId: string;
  type: "design"|"build"|"audit"|"preflight"|"observe"|"opinion"|"repair"|"preview"|"submit";
  status: JobStatus; phase: string; createdAt: string; updatedAt: string;
  message: string; designHash: string | null; elapsed: number | null; error: string | null; usage: Use[];
  canStop:boolean;stopping:boolean;
  result?: {approval?:string;ticket?:string;expires?:number;opinion?:string;event?:string;child?:string;acknowledged?:boolean} | null;
};
export type BuildArtifact = { name: string; url: string; sha256: string };
export type Use={provider?:string;actualModel?:string;source?:string;role:string;model:string;duration:number;exit:number;usage:{input_tokens:number;output_tokens:number;cached_input_tokens?:number}|null;cost:number|null;toolCalls:number}
export type RevisionState="EXAMPLE"|"ARCHIVED"|"VERIFIED"|"IDEA"|"DESIGNED"|"CONFIRMED"|"IMPORTED"
export type LocalPackage={bundle:string;versionName:string;versionCode:number;appId:string;hap:string;signed:string;cert:string;profile:string;checked:number;validUntil:number}
export type Readback={id:string;team:string;appId:string;projectId:string;versionId:string;packageId:string;signed:string;shaMatched:boolean;at:number}
export type Revision={id:string;name:string;code:number;state:RevisionState;bound:boolean}
export type Group={id:string;name:string;bundle:string;revisions:Revision[]}
export type Field={key:string;label:string;limit:number;private:boolean;reusable:boolean}
export type Provider={legacyCredential?:boolean;id:string;model:string;endpoint:string;adapter:string;mode:string;max_output_tokens:number;timeout_s:number;credential_ref:string;digest:string}
export type CreationRule={min:number;max:number;pattern?:string;message:string}
export type Overview={creationRules:Record<string,CreationRule>;offlineReview:boolean;codexEnabled:boolean;providers:Provider[];provider?:Provider|null;agents:{name:string;available:boolean;connected:boolean;limit:string}[];projects:Group[];model:string;fields:Field[];cursor:number;build:string;active:{revision:string;id:string;kind:string;state:string}[]}
export type Spec={bundle:string;name:string;request:string;interface?:string;versionCode:number;versionName:string;preserve?:{kind:string;source:string;parent:string};increment?:{mode:"reuse"|"patch";rationale:string}}
export type Checks={title:string;steps:{id:string;tap?:string;see:Record<string,string>;times?:number}[]}
export type Official={submissionDigest?:string|null;officialUpdate?:number|null;teamDigest?:string;appId:string;versionId:string;packageId:string;projectId:string;source:string;state:number;event:string;observation:string;
  action:string;observed_at:number;sourceCommit:string;signedApp:string;package_revision:number;review_approved:boolean;on_shelf:boolean;
  review_failure:boolean;opinion_sha256:string|null;requires_reconciliation:boolean;submitted_by_harmoflow:boolean}
export type Checkpoint={scopeHash?:string|null;packageId:string;event:string;blockers:string[];at:number;ownerPresent:boolean;observedAt:number|null}
export type Info={trial:string;states:number;lint:{actual_ets_files:number;issues:number;es_lint_finished:boolean};files:string[];
  identity:{sourceCommit:string;sourceManifest:string;hapSHA256:string;unsignedAppSHA256:string;sdkBuildHash:string;lintSHA256:string};
  independent:boolean;localDigest:string;screenshots:{title:string;sha256:string}[];signed:string|null;media:boolean;origin:string;tested:number;built:number}
export type CheckSummary={missing:string[];errors:Record<string,string>}
export type Draft={current:CheckSummary;serial:number;proofDigest:string|null;values:Record<string,string>;protected:string[];origin:string|null;missing:string[];savedAt:number|null;errors:Record<string,string>;
  buffer:{base:number;serial:number;updated:number|null;changes:Record<string,string>;protected:string[];cleared:string[]}
  backups:{id:string;created:number;size:number}[]
  history:{serial:number;origin:string;created:number}[]}
export type Diff={errors:Record<string,string>;missing:string[];delta:{key:string;old:string;new:string}[];preview?:string;snapshot?:Record<string,string>}
export type LogEvent={seq:number;revision:string;phase:string;message:string;created:string;job:string|null}
export type Correction={
  origin:"SIMULATED"|"DECLARED_HISTORY"|"OFFICIAL_SDK";event:string;opinion:string;binding:string;round:number;baseline:number;serial:number;
  action:{kind:"MATERIAL"|"TECHNICAL"|"PROOF"|"MANUAL"|"SAFETY";fields:string[];needs:string[]};delta:Diff["delta"];
  pending:boolean;changed:boolean;stale:boolean;snapshot:string|null;currentMaterials:string;beforeMaterials:string;missing:string[];text:string|null;canSubmit:false
}
export type Project={correction:Correction|null;provider?:Provider|null;recovery?:{token:string;steps:number;hap:string;source:string;design:string}|null;id:string;version:number;project:string;spec:Spec;model:string;state:RevisionState;checks:Checks|null;designHash:string|null;
  approved:boolean;incoming?:LocalPackage|null;comparison?:Readback|null;info:Info|null;remote:Official|null;materials:Draft;gate:Checkpoint|null;events:LogEvent[];jobs:Job[];snapshots:Official[];latest:boolean;parent:string|null;pending?:{spec:Spec;model:string}|null}
export type Tab="home"|"design"|"build"|"store"|"review"
export type Act=(verb:string,data?:Record<string,unknown>,go?:Tab,onError?:(failure:{message:string;field?:string;status?:number})=>void)=>Promise<{id?:string;job?:string;saved?:boolean;model?:string}|undefined>
export type Context={p:Project;locate:(field:string)=>void;consumeField:()=>string;selectVersion:(id:string)=>void;summary:Overview;busy:boolean;act:Act;goto:(t:Tab)=>void;revise:(note?:string)=>void;notify:(v:string)=>void;dirty:(v:boolean,flush?:()=>Promise<boolean>)=>void}
