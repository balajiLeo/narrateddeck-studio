import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useUi } from "../lib/store";
import ErrorBox from "./ErrorBox";

export default function ImportStep() {
  const [drag, setDrag] = useState(false);
  const [path, setPath] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const { setProject, setStep } = useUi();
  const queryClient = useQueryClient();

  const projects = useQuery({ queryKey: ["projects"], queryFn: api.listProjects });

  const importFile = useMutation({
    mutationFn: async (file: File) => {
      const uploaded = await api.uploadDeck(file);
      return api.createProject(uploaded.path, uploaded.original_name.replace(/\.pptx$/i, ""));
    },
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      setProject(project.project_id);
      setStep("voice");
    },
  });

  const importPath = useMutation({
    mutationFn: (p: string) => api.createProject(p),
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      setProject(project.project_id);
      setStep("voice");
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.deleteProject(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["projects"] }),
  });

  const busy = importFile.isPending || importPath.isPending;

  return (
    <div className="centered">
      <div
        className={`dropzone ${drag ? "active" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          const file = e.dataTransfer.files[0];
          if (file) importFile.mutate(file);
        }}
      >
        <h2>Add a presentation</h2>
        <p className="muted">Drop a .pptx file here, or choose it from your computer.</p>
        <input
          ref={fileInput}
          type="file"
          accept=".pptx"
          style={{ display: "none" }}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) importFile.mutate(file);
            e.target.value = "";
          }}
        />
        <button className="primary" style={{ fontSize: 16, padding: "12px 28px" }}
          disabled={busy} onClick={() => fileInput.current?.click()}>
          {busy ? "Importing…" : "Browse for a presentation"}
        </button>
        <ErrorBox error={importFile.error} />

        <p className="muted" style={{ marginTop: 16 }}>
          <button style={{ border: "none", background: "none", color: "var(--muted)",
            textDecoration: "underline", cursor: "pointer" }}
            onClick={() => setShowAdvanced(!showAdvanced)}>
            Advanced: import by file path
          </button>
        </p>
        {showAdvanced && (
          <div className="row" style={{ justifyContent: "center" }}>
            <input
              aria-label="Presentation file path"
              style={{ maxWidth: 420 }}
              placeholder="C:\Users\you\Documents\my-deck.pptx"
              value={path}
              onChange={(e) => setPath(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && path && importPath.mutate(path)}
            />
            <button disabled={!path || busy} onClick={() => importPath.mutate(path)}>
              Import
            </button>
          </div>
        )}
        {showAdvanced && <ErrorBox error={importPath.error} onRetry={() => path && importPath.mutate(path)} />}
      </div>

      {projects.data && projects.data.length > 0 && (
        <div className="panel" style={{ marginTop: 24 }}>
          <h3>Recent projects</h3>
          {projects.data.map((p) => (
            <div className="row" key={p.project_id} style={{ justifyContent: "space-between", padding: "6px 0" }}>
              <button className="slide-item" onClick={() => { setProject(p.project_id); setStep("review"); }}>
                <span>{p.name}</span>
                <span className="badge">{p.slide_count} slides</span>
              </button>
              <button aria-label={`Delete project ${p.name}`} onClick={() => remove.mutate(p.project_id)}>Delete</button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
