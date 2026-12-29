// Derived from Appkin (Apache-2.0). Modified for HarmoFlow on 2026-12-29.
// Pinned sources and changes are listed in workbench/THIRD_PARTY.md.
export const buildStages = ["prepare", "create", "build", "check"] as const;
export type BuildStage = typeof buildStages[number];
export type BuildProgress = {
  stage: BuildStage;
  completed: BuildStage[];
  lastActivityAt: string;
};

// Internal events map to stable customer-facing milestones; never show raw logs.
export function buildStage(phase: string): BuildStage | undefined {
  if (["compile", "build"].includes(phase)) return "build";
  if (["lint", "device", "audit", "verify"].includes(phase)) return "check";
  if (["generate", "source"].includes(phase)) return "create";
  if (["queued", "started", "prepare"].includes(phase)) return "prepare";
  return undefined;
}

export function advanceBuildProgress(previous: BuildProgress | undefined, phase: string, now: string): BuildProgress | undefined {
  const stage = buildStage(phase);
  if (!stage) return previous;
  const position = buildStages.indexOf(stage);
  const completed = new Set(previous?.completed || []);
  // Later milestones from an earlier implementation pass no longer apply.
  for (const item of completed) if (buildStages.indexOf(item) >= position) completed.delete(item);
  if (previous && buildStages.indexOf(previous.stage) < position) completed.add(previous.stage);
  return { stage, completed: buildStages.filter(item => completed.has(item)), lastActivityAt: now };
}
