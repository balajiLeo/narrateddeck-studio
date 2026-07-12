/** Typed API client. Every call funnels user-facing errors into AppError. */

export interface AppError {
  code: string;
  message: string;
  remediation: string;
  slide_number: number | null;
  retryable: boolean;
  diagnostic_id: string;
}

export class ApiError extends Error {
  constructor(public detail: AppError) {
    super(detail.message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err: AppError = body?.error ?? {
      code: "NDS-9999",
      message: "Something unexpected went wrong.",
      remediation: "Retry the action.",
      slide_number: null,
      retryable: true,
      diagnostic_id: "unknown",
    };
    throw new ApiError(err);
  }
  return body as T;
}

export interface SlideOut {
  slide_number: number;
  slide_id: number;
  status: string;
  script: string;
  edited: boolean;
  duration_s: number | null;
  approved: boolean;
  has_existing_audio: boolean;
  last_error: AppError | null;
}

export interface ProjectOut {
  project_id: string;
  name: string;
  source_path: string;
  voice_id: string | null;
  slide_count: number;
  slides: SlideOut[];
}

export interface SystemReport {
  app_version: string;
  powerpoint_available: boolean;
  gpu_detected: boolean;
  gpu_model: string;
  vram_mb: number;
  cuda_available: boolean;
  cpu_fallback: boolean;
  ffmpeg_available: boolean;
  free_disk_gb: number;
  providers: Record<string, { state: string; detail: string; tier: string; cloning: boolean }>;
}

export interface VoicesOut {
  my_voices: { voice_id: string; name: string; provider: string; clips: number }[];
  builtin: { voice_id: string; name: string; provider: string; language: string; description: string }[];
  providers: Record<string, { state: string; tier: string }>;
}

export interface JobOut {
  job_id: string;
  project_id: string;
  state: string;
  current_slide: number | null;
  slides: { slide_number: number; status: string; duration_s: number | null; error: AppError | null; warnings: string[] }[];
}

export interface CandidateSegment {
  segment_id: string;
  source: string;
  duration_s: number;
  score: number;
  snr_db: number;
  included: boolean;
}

async function requestUpload(file: File): Promise<{ path: string; original_name: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/decks/upload", { method: "POST", body: form });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ApiError(body?.error ?? {
      code: "NDS-9999", message: "The file could not be uploaded.",
      remediation: "Try again.", slide_number: null, retryable: true, diagnostic_id: "upload",
    });
  }
  return body as { path: string; original_name: string };
}

async function requestPreview(voice_id: string, preset: string,
                              overrides: Record<string, number>): Promise<Blob> {
  const res = await fetch("/api/voices/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ voice_id, preset, overrides }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(body?.error ?? {
      code: "NDS-9999", message: "The style preview could not be generated.",
      remediation: "Try again.", slide_number: null, retryable: true, diagnostic_id: "preview",
    });
  }
  return res.blob();
}

export const api = {
  systemCheck: () => request<SystemReport>("/api/system/check"),
  pickFolder: () => request<{ path: string | null; cancelled: boolean }>(
    "/api/system/pick-folder", { method: "POST", body: JSON.stringify({}) }),
  defaultExportDir: () => request<{ path: string }>("/api/system/default-export-dir"),
  uploadDeck: (file: File) => requestUpload(file),
  previewStyle: (voice_id: string, preset: string, overrides: Record<string, number>) =>
    requestPreview(voice_id, preset, overrides),
  scanDeck: (path: string) => request<Record<string, unknown>>("/api/decks/scan", { method: "POST", body: JSON.stringify({ path }) }),
  createProject: (path: string, name?: string) =>
    request<ProjectOut>("/api/projects", { method: "POST", body: JSON.stringify({ path, name }) }),
  listProjects: () => request<{ project_id: string; name: string; updated_at: string; slide_count: number }[]>("/api/projects"),
  getProject: (id: string) => request<ProjectOut>(`/api/projects/${id}`),
  deleteProject: (id: string) => request<{ deleted: boolean }>(`/api/projects/${id}`, { method: "DELETE" }),
  updateScript: (id: string, slide: number, script: string | null) =>
    request(`/api/projects/${id}/slides/${slide}/script`, { method: "PUT", body: JSON.stringify({ script }) }),
  approveSlide: (id: string, slide: number) =>
    request(`/api/projects/${id}/slides/${slide}/approve`, { method: "POST" }),
  selectVoice: (id: string, voice_id: string, settings: Record<string, unknown>) =>
    request(`/api/projects/${id}/voice`, { method: "PUT", body: JSON.stringify({ voice_id, settings }) }),
  listVoices: () => request<VoicesOut>("/api/voices"),
  extractCandidates: (deck_path: string) =>
    request<{ candidates: CandidateSegment[] }>("/api/voices/candidates", { method: "POST", body: JSON.stringify({ deck_path }) }),
  createVoiceProfile: (body: {
    name: string; provider: string; segment_ids: string[];
    confirmed_own_voice: boolean; authorized_profile_creation: boolean;
  }) => request<{ voice_id: string }>("/api/voices/profiles", { method: "POST", body: JSON.stringify(body) }),
  deleteVoiceProfile: (voice_id: string) =>
    request(`/api/voices/profiles/${voice_id}`, { method: "DELETE" }),
  normalizePreview: (text: string, dictionary: string) =>
    request<{ normalized: string; chunks: { text: string; pause_after_ms: number }[] }>(
      "/api/projects/normalize-preview", { method: "POST", body: JSON.stringify({ text, dictionary }) }),
  generate: (id: string, body: Record<string, unknown>) =>
    request<JobOut>(`/api/projects/${id}/generate`, { method: "POST", body: JSON.stringify(body) }),
  jobStatus: (jobId: string) => request<JobOut>(`/api/jobs/${jobId}`),
  jobAction: (jobId: string, action: "pause" | "resume" | "cancel") =>
    request(`/api/jobs/${jobId}/${action}`, { method: "POST" }),
  exportProject: (id: string, body: Record<string, unknown>) =>
    request<{ output_path: string; narrated_slides: number[]; warnings: string[] }>(
      `/api/projects/${id}/export`, { method: "POST", body: JSON.stringify(body) }),
  slideAudioUrl: (id: string, slide: number) => `/api/projects/${id}/slides/${slide}/audio`,
};
