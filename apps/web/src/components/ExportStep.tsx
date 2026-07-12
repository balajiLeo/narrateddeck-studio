import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useUi } from "../lib/store";
import ErrorBox from "./ErrorBox";

export default function ExportStep() {
  const { projectId } = useUi();
  const [outDir, setOutDir] = useState("");
  const [browsing, setBrowsing] = useState(false);

  useEffect(() => {
    if (!outDir) {
      api.defaultExportDir().then((d) => setOutDir((current) => current || d.path))
        .catch(() => undefined);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const browse = async () => {
    setBrowsing(true);
    try {
      const picked = await api.pickFolder();
      if (picked.path) setOutDir(picked.path);
    } finally {
      setBrowsing(false);
    }
  };
  const [mode, setMode] = useState("presenter");
  const [policy, setPolicy] = useState("replace");
  const [padding, setPadding] = useState(700);
  const [result, setResult] = useState<{ output_path: string; narrated_slides: number[]; warnings: string[] } | null>(null);

  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.getProject(projectId!),
    enabled: !!projectId,
  });

  const doExport = useMutation({
    mutationFn: () => api.exportProject(projectId!, {
      out_dir: outDir, mode, existing_audio_policy: policy, padding_ms: padding,
    }),
    onSuccess: setResult,
  });

  const ready = project.data?.slides.filter((s) => s.duration_s != null).length ?? 0;
  return (
    <div className="centered">
      <h2>Export</h2>
      <p className="muted">{ready} slide(s) have generated narration ready to embed.
        Your original file is never modified.</p>
      <div className="panel">
        <div className="field">
          <label htmlFor="outdir">Destination folder</label>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <input id="outdir" placeholder="C:\Users\you\Documents" value={outDir}
              onChange={(e) => setOutDir(e.target.value)} />
            <button onClick={browse} disabled={browsing} style={{ whiteSpace: "nowrap" }}>
              {browsing ? "Choosing…" : "Browse…"}
            </button>
          </div>
        </div>
        <div className="field">
          <label htmlFor="mode">Export type</label>
          <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="presenter">Narrated PowerPoint (you advance slides)</option>
            <option value="self_running">Self-running narrated PowerPoint</option>
            <option value="audio_only">Audio files only</option>
            <option value="bundle">Script and audio package (.zip)</option>
          </select>
        </div>
        {(mode === "presenter" || mode === "self_running") && (
          <div className="field">
            <label htmlFor="policy">Slides that already contain narration</label>
            <select id="policy" value={policy} onChange={(e) => setPolicy(e.target.value)}>
              <option value="replace">Replace existing narration</option>
              <option value="keep">Keep existing narration (add nothing there)</option>
              <option value="skip">Skip those slides</option>
            </select>
          </div>
        )}
        {mode === "self_running" && (
          <div className="field">
            <label htmlFor="pad">Pause after narration before advancing: {padding} ms</label>
            <input id="pad" type="range" min={250} max={1500} step={50} value={padding}
              onChange={(e) => setPadding(Number(e.target.value))} />
          </div>
        )}
        <button className="primary" disabled={!outDir || doExport.isPending}
          onClick={() => { setResult(null); doExport.mutate(); }}>
          {doExport.isPending ? "Exporting…" : "Export"}
        </button>
        <ErrorBox error={doExport.error} onRetry={() => doExport.mutate()} />
        {result && (
          <div className="panel ok-panel" style={{ marginTop: 12 }}>
            <strong>Export complete.</strong>
            <p>Saved to: <code>{result.output_path}</code></p>
            <p className="muted">{result.narrated_slides.length} slide(s) narrated.</p>
            {result.warnings.map((w, i) => <p className="muted" key={i}>⚠ {w}</p>)}
          </div>
        )}
      </div>
    </div>
  );
}
