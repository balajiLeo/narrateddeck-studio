import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, CandidateSegment } from "../lib/api";
import { useUi } from "../lib/store";
import ErrorBox from "./ErrorBox";

export default function VoiceStep() {
  const { projectId, setStep } = useUi();
  const queryClient = useQueryClient();
  const voices = useQuery({ queryKey: ["voices"], queryFn: api.listVoices });
  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.getProject(projectId!),
    enabled: !!projectId,
  });
  const [candidates, setCandidates] = useState<CandidateSegment[] | null>(null);
  const [ownVoice, setOwnVoice] = useState(false);
  const [authorized, setAuthorized] = useState(false);

  const select = useMutation({
    mutationFn: (voice_id: string) => api.selectVoice(projectId!, voice_id, {}),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      setStep("review");
    },
  });

  const extract = useMutation({
    mutationFn: () => api.extractCandidates(project.data!.source_path),
    onSuccess: (r) => setCandidates(r.candidates),
  });

  const createProfile = useMutation({
    mutationFn: () =>
      api.createVoiceProfile({
        name: "My Voice", provider: "chatterbox",
        segment_ids: candidates!.filter((c) => c.included).map((c) => c.segment_id),
        confirmed_own_voice: ownVoice, authorized_profile_creation: authorized,
      }),
    onSuccess: (r) => { queryClient.invalidateQueries({ queryKey: ["voices"] }); select.mutate(r.voice_id); },
  });

  const removeProfile = useMutation({
    mutationFn: (id: string) => api.deleteVoiceProfile(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["voices"] }),
  });

  const gpu = voices.data?.providers?.["chatterbox"]?.state === "ready";
  return (
    <div className="centered">
      <h2>Choose a voice</h2>
      <p className="muted">
        Engine status: {gpu ? "High-quality engine ready" : "High-quality engine not installed — built-in voices available"}
      </p>

      {voices.data?.my_voices.map((v) => (
        <div className="panel row" key={v.voice_id} style={{ justifyContent: "space-between", marginBottom: 10 }}>
          <div><strong>{v.name}</strong> <span className="badge">cloned · {v.clips} clips</span></div>
          <div className="row">
            <button className="primary" onClick={() => select.mutate(v.voice_id)}>Use this voice</button>
            <button onClick={() => removeProfile.mutate(v.voice_id)}>Delete My Voice</button>
          </div>
        </div>
      ))}

      <div className="panel" style={{ marginBottom: 10 }}>
        <h3>Create “My Voice” from this deck's recordings</h3>
        <p className="muted">Uses the narration already recorded in your presentation. Nothing leaves this computer.</p>
        {!candidates && (
          <button onClick={() => extract.mutate()} disabled={extract.isPending || !project.data}>
            {extract.isPending ? "Analyzing recordings…" : "Analyze deck recordings"}
          </button>
        )}
        <ErrorBox error={extract.error} onRetry={() => extract.mutate()} />
        {candidates && (
          <>
            <p>{candidates.filter((c) => c.included).length} clean segments selected
              ({Math.round(candidates.filter((c) => c.included).reduce((a, c) => a + c.duration_s, 0))}s total)</p>
            <div style={{ maxHeight: 200, overflowY: "auto" }}>
              {candidates.map((c, i) => (
                <label key={c.segment_id} className="row" style={{ padding: "4px 0" }}>
                  <input type="checkbox" style={{ width: "auto" }} checked={c.included}
                    onChange={(e) => setCandidates(candidates.map((x, j) => j === i ? { ...x, included: e.target.checked } : x))} />
                  <span>{c.source}</span>
                  <span className="badge">{c.duration_s.toFixed(1)}s · quality {c.score}</span>
                </label>
              ))}
            </div>
            <label className="row" style={{ marginTop: 8 }}>
              <input type="checkbox" style={{ width: "auto" }} checked={ownVoice} onChange={(e) => setOwnVoice(e.target.checked)} />
              These recordings contain my own voice.
            </label>
            <label className="row">
              <input type="checkbox" style={{ width: "auto" }} checked={authorized} onChange={(e) => setAuthorized(e.target.checked)} />
              I authorize creating a local voice profile from them.
            </label>
            <button className="primary" style={{ marginTop: 8 }}
              disabled={!ownVoice || !authorized || createProfile.isPending}
              onClick={() => createProfile.mutate()}>
              {createProfile.isPending ? "Creating…" : "Create My Voice"}
            </button>
            <ErrorBox error={createProfile.error} />
          </>
        )}
      </div>

      <div className="panel">
        <h3>Built-in voices</h3>
        {voices.data?.builtin.map((v) => (
          <div className="row" key={v.voice_id} style={{ justifyContent: "space-between", padding: "6px 0" }}>
            <div>{v.name} <span className="badge">{v.provider}</span></div>
            <button className="primary" onClick={() => select.mutate(v.voice_id)}>Use this voice</button>
          </div>
        ))}
      </div>
      <ErrorBox error={select.error} />
    </div>
  );
}
