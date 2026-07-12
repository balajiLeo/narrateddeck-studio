import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";

export default function SystemCheck() {
  const report = useQuery({ queryKey: ["system"], queryFn: api.systemCheck });
  if (!report.data) return <div className="centered"><p>Checking your system…</p></div>;
  const r = report.data;
  const Row = ({ label, ok, detail }: { label: string; ok: boolean; detail: string }) => (
    <tr><td>{label}</td><td>{ok ? "✓" : "✗"}</td><td className="muted">{detail}</td></tr>
  );
  return (
    <div className="centered">
      <h2>System Check</h2>
      <div className="panel">
        <table className="sys">
          <tbody>
            <Row label="Application" ok detail={`version ${r.app_version}`} />
            <Row label="Microsoft PowerPoint" ok={r.powerpoint_available}
              detail={r.powerpoint_available ? "installed — MP4 export available" : "not found — .pptx export still works"} />
            <Row label="Graphics card (GPU)" ok={r.gpu_detected}
              detail={r.gpu_detected ? `${r.gpu_model} (${Math.round(r.vram_mb / 1024)} GB)` : "not detected — CPU mode"} />
            <Row label="CUDA acceleration" ok={r.cuda_available}
              detail={r.cuda_available ? "available" : "using CPU fallback"} />
            <Row label="Audio processing (FFmpeg)" ok={r.ffmpeg_available} detail={r.ffmpeg_available ? "ready" : "missing — run setup"} />
            <Row label="Free disk space" ok={r.free_disk_gb > 10} detail={`${r.free_disk_gb} GB free`} />
          </tbody>
        </table>
        <h3>Voice engines</h3>
        <table className="sys">
          <tbody>
            {Object.entries(r.providers).map(([name, p]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>{p.state === "ready" ? "✓ ready" : p.state.replace(/_/g, " ")}</td>
                <td className="muted">{p.tier} {p.cloning ? "· voice cloning" : ""} — {p.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
