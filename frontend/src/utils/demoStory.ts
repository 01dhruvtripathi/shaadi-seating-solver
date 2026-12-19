import type { TranslationKey } from "../i18n";

export type DemoStoryAction =
  | "solve"
  | "inspect_elder"
  | "heater_off_conflict"
  | "restore_and_repair"
  | "summary";

export interface DemoStoryStep {
  id: DemoStoryAction;
  action: DemoStoryAction;
  durationMs: number;
  captionKey: TranslationKey;
}

export const DEMO_STORY_STEPS: readonly DemoStoryStep[] = [
  {
    id: "solve",
    action: "solve",
    durationMs: 4500,
    captionKey: "story.step1",
  },
  {
    id: "inspect_elder",
    action: "inspect_elder",
    durationMs: 4500,
    captionKey: "story.step2",
  },
  {
    id: "heater_off_conflict",
    action: "heater_off_conflict",
    durationMs: 5500,
    captionKey: "story.step3",
  },
  {
    id: "restore_and_repair",
    action: "restore_and_repair",
    durationMs: 6000,
    captionKey: "story.step4",
  },
  {
    id: "summary",
    action: "summary",
    durationMs: 4500,
    captionKey: "story.step5",
  },
] as const;

export const DEMO_STORY_TOTAL_MS: number = DEMO_STORY_STEPS.reduce(
  (sum, s) => sum + s.durationMs,
  0,
);

export function getDemoStoryStep(index: number): DemoStoryStep {
  const clamped = Math.max(0, Math.min(DEMO_STORY_STEPS.length - 1, index));
  return DEMO_STORY_STEPS[clamped];
}
