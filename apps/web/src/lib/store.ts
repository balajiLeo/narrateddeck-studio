import { create } from "zustand";

export type Step = "import" | "voice" | "review" | "export" | "system";

interface UiState {
  step: Step;
  projectId: string | null;
  selectedSlide: number;
  jobId: string | null;
  dictionary: string;
  preset: string;
  overrides: Record<string, number>;
  lastGenKey: string | null;
  setStep: (s: Step) => void;
  setProject: (id: string | null) => void;
  setSelectedSlide: (n: number) => void;
  setJob: (id: string | null) => void;
  setDictionary: (d: string) => void;
  setPreset: (p: string) => void;
  setOverride: (k: string, v: number) => void;
  setLastGenKey: (k: string) => void;
}

export const useUi = create<UiState>((set) => ({
  step: "import",
  projectId: null,
  selectedSlide: 1,
  jobId: null,
  dictionary: "",
  preset: "natural",
  overrides: {},
  lastGenKey: null,
  setStep: (step) => set({ step }),
  setProject: (projectId) => set({ projectId }),
  setSelectedSlide: (selectedSlide) => set({ selectedSlide }),
  setJob: (jobId) => set({ jobId }),
  setDictionary: (dictionary) => set({ dictionary }),
  setPreset: (preset) => set({ preset }),
  setOverride: (k, v) => set((s) => ({ overrides: { ...s.overrides, [k]: v } })),
  setLastGenKey: (lastGenKey) => set({ lastGenKey }),
}));
