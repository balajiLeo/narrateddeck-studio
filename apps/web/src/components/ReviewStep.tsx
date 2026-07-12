import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useUi } from "../lib/store";
import ErrorBox from "./ErrorBox";

const PRESETS = ["natural", "professional_instructor", "conversational", "energetic",
  "calm", "storytelling", "technical_explanation", "dramatic"];

/** Which style controls each voice engine can actually apply. Controls not
 *  listed here (pauses, trailing silence, volume) work with every engine. */
const ENGINE_SUPPORTS: Record<string, { expressiveness: boolean; speed: boolean }> = {
  chatterbox: { expressiveness: true, speed: true },
  "windows-sapi": { expressiveness: false, speed: true },
  "espeak-ng": { expressiveness: false, speed: true },
  kokoro: { expressiveness: false, speed: true },
};

export default function ReviewStep() {
  const { projectId, selectedSlide, setSelectedSlide, jobId, setJob,
    dictionary, setDictionary, preset, setPreset, overrides, setOverride,
    lastGenKey, setLastGenKey, setStep } = useUi();
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<string | null>(null);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [previewError, setPreviewError] = useState<unknown>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const previewAudioRef = useRef<HTMLAudioElement | null>(null);

  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.getProject(projectId!),
    enabled: !!projectId,
    refetchInterval: jobId ? 2000 : false,
  });

  const job = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api.jobStatus(jobId!),
    enabled: !!jobId,
    refetchInterval: (q) =>
      q.state.data && ["completed", "completed_with_errors", "cancelled"].includes(q.state.data.state) ? false : 1500,
  });

  const slide = project.data?.slides.find((s) => s.slide_number === selectedSlide);
  useEffect(() => setDraft(null), [selectedSlide]);

  const saveScript = useMutation({
    mutationFn: (script: string | null) => api.updateScript(projectId!, selectedSlide, script),
    onSuccess: () => { setDraft(null); queryClient.invalidateQueries({ queryKey: ["project", projectId] }); },
  });
  const approve = useMutation({
    mutationFn: () => api.approveSlide(projectId!, selectedSlide),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["project", projectId] }),
  });
  const settingsKey = JSON.stringify({ preset, overrides, dictionary });
  const generate = useMutation({
    mutationFn: (slides: number[]) => api.generate(projectId!, {
      slide_numbers: slides, preset, overrides, dictionary, per_slide: {},
    }),
    onSuccess: (j) => { setJob(j.job_id); setLastGenKey(settingsKey); },
  });

  const engine = project.data?.voice_id?.split(":")[0] ?? "";
  const supports = ENGINE_SUPPORTS[engine] ?? { expressiveness: true, speed: true };
  const settingsChanged = lastGenKey !== null && lastGenKey !== settingsKey;

  const playStylePreview = async () => {
    if (!project.data?.voice_id) return;
    setPreviewBusy(true);
    setPreviewError(null);
    try {
      const blob = await api.previewStyle(project.data.voice_id, preset, overrides);
      previewAudioRef.current?.pause();
      const player = new Audio(URL.createObjectURL(blob));
      previewAudioRef.current = player;
      await player.play();
    } catch (err) {
      setPreviewError(err);
    } finally {
      setPreviewBusy(false);
    }
  };

  const running = job.data && ["queued", "running", "paused"].includes(job.data.state);
  const doneCount = job.data?.slides.filter((s) => ["generated", "failed", "skipped"].includes(s.status)).length ?? 0;

  if (!project.data) return <div className="centered"><p>Loading project…</p></div>;
  return (
    <div className="layout">
      <aside className="panel" aria-label="Slides">
        {project.data.slides.map((s) => (
          <button key={s.slide_number} className="slide-item" aria-selected={s.slide_number === selectedSlide}
            onClick={() => setSelectedSlide(s.slide_number)}>
            <span style={{ minWidth: 24 }}>{s.slide_number}</span>
            <span className={`badge ${s.status}`}>{s.status.replace(/_/g, " ")}</span>
            {s.duration_s != null && <span className="muted">{Math.round(s.duration_s)}s</span>}
          </button>
        ))}
      </aside>

      <section className="panel" aria-label="Narration script">
        {slide && (
          <>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <h3 style={{ margin: 0 }}>Slide {slide.slide_number}</h3>
              <span className={`badge ${slide.status}`}>{slide.status.replace(/_/g, " ")}</span>
            </div>
            {slide.has_existing_audio && (
              <p className="muted">This slide already has recorded narration; exporting with “replace” will substitute it.</p>
            )}
            <textarea rows={12} aria-label="Narration script"
              value={draft ?? slide.script}
              onChange={(e) => setDraft(e.target.value)} />
            <div className="row" style={{ marginTop: 8 }}>
              <button className="primary" disabled={draft === null || saveScript.isPending}
                onClick={() => saveScript.mutate(draft)}>Save script</button>
              <button disabled={!slide.edited} onClick={() => saveScript.mutate(null)}>Reset to original notes</button>
              <button disabled={!!running} onClick={() => generate.mutate([slide.slide_number])}>
                Generate this slide
              </button>
              <button disabled={slide.status !== "generated" && slide.status !== "needs_review"}
                onClick={() => approve.mutate()}>Approve</button>
            </div>
            {slide.last_error && (
              <div className="error-box" role="alert">
                <strong>{slide.last_error.message}</strong>
                <div>{slide.last_error.remediation}</div>
                <div className="muted">Diagnostic ID {slide.last_error.diagnostic_id}</div>
                <button style={{ marginTop: 6 }} onClick={() => generate.mutate([slide.slide_number])}>Retry</button>
              </div>
            )}
            {slide.duration_s != null && (
              <div style={{ marginTop: 12 }}>
                <h4 style={{ marginBottom: 4 }}>Preview narration
                  {settingsChanged && (
                    <span className="badge needs_review" style={{ marginLeft: 10 }}>
                      Settings changed — regenerate to hear them
                    </span>
                  )}
                </h4>
                <p className="muted" style={{ margin: "0 0 6px" }}>
                  This plays the last generated take for this slide.
                </p>
                <audio ref={audioRef} controls style={{ width: "100%" }}
                  src={api.slideAudioUrl(projectId!, slide.slide_number) + `?v=${slide.duration_s}`} />
              </div>
            )}
            <ErrorBox error={saveScript.error ?? generate.error} />
          </>
        )}
      </section>

      <aside className="panel" aria-label="Voice and expression settings">
        <h3>Generation</h3>
        <div className="field">
          <label htmlFor="preset">Narration style</label>
          <select id="preset" value={preset} onChange={(e) => setPreset(e.target.value)}>
            {PRESETS.map((p) => <option key={p} value={p}>{p.replace(/_/g, " ")}</option>)}
          </select>
        </div>
        {([["speed", "Speaking speed", 0.5, 2, 0.05, 1, supports.speed],
           ["expressiveness", "Expressiveness", 0, 1, 0.05, 0.5, supports.expressiveness],
           ["stability", "Steadiness", 0, 1, 0.05, 0.5, supports.expressiveness],
           ["pause_scale", "Pause length", 0.5, 2, 0.1, 1, true],
           ["volume", "Volume", 0.5, 1.5, 0.05, 1, true],
           ["trailing_silence_ms", "Trailing silence (ms)", 250, 1500, 50, 700, true]] as const)
          .map(([key, label, min, max, step, dflt, enabled]) => (
          <div className="field" key={key} style={enabled ? undefined : { opacity: 0.45 }}>
            <label htmlFor={key}>{label}: {overrides[key] ?? dflt}
              {!enabled && <span className="muted"> — not supported by this voice</span>}
            </label>
            <input id={key} type="range" min={min} max={max} step={step}
              disabled={!enabled}
              value={overrides[key] ?? dflt}
              onChange={(e) => setOverride(key, Number(e.target.value))} />
          </div>
        ))}
        <button style={{ width: "100%", marginBottom: 12 }}
          disabled={previewBusy || !project.data.voice_id}
          onClick={playStylePreview}>
          {previewBusy ? "Preparing preview…" : "▶ Preview style (sample sentence)"}
        </button>
        <ErrorBox error={previewError} />
        <div className="field">
          <label htmlFor="dict">Pronunciation dictionary (term = spoken form)</label>
          <textarea id="dict" rows={4} placeholder={"SailPoint IIQ = Sail Point eye eye cue\nOAuth = oh-auth"}
            value={dictionary} onChange={(e) => setDictionary(e.target.value)} />
        </div>

        <h3>Whole deck</h3>
        {!running && (
          <button className="primary" style={{ width: "100%" }}
            onClick={() => generate.mutate([])}>Generate all slides</button>
        )}
        {job.data && (
          <div style={{ marginTop: 10 }}>
            <div className="progress" role="progressbar"
              aria-valuenow={doneCount} aria-valuemax={job.data.slides.length}>
              <div style={{ width: `${(doneCount / Math.max(job.data.slides.length, 1)) * 100}%` }} />
            </div>
            <p className="muted">
              {job.data.state === "running" && job.data.current_slide != null
                ? `Generating slide ${job.data.current_slide}…` : job.data.state.replace(/_/g, " ")}
              {" "}({doneCount}/{job.data.slides.length})
            </p>
            {running && (
              <div className="row">
                {job.data.state === "running"
                  ? <button onClick={() => api.jobAction(jobId!, "pause")}>Pause</button>
                  : <button onClick={() => api.jobAction(jobId!, "resume")}>Resume</button>}
                <button onClick={() => api.jobAction(jobId!, "cancel")}>Cancel</button>
              </div>
            )}
            {!running && (
              <div className="row">
                {job.data.slides.some((s) => s.status === "failed") && (
                  <button onClick={() => generate.mutate(
                    job.data!.slides.filter((s) => s.status === "failed").map((s) => s.slide_number))}>
                    Retry failed slides
                  </button>
                )}
                <button className="primary" onClick={() => setStep("export")}>Continue to export</button>
              </div>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}
