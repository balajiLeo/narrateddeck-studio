import { useUi } from "./lib/store";
import ImportStep from "./components/ImportStep";
import VoiceStep from "./components/VoiceStep";
import ReviewStep from "./components/ReviewStep";
import ExportStep from "./components/ExportStep";
import SystemCheck from "./components/SystemCheck";

const STEPS = [
  { id: "import", label: "1 · Presentation" },
  { id: "voice", label: "2 · Voice" },
  { id: "review", label: "3 · Review & Generate" },
  { id: "export", label: "4 · Export" },
  { id: "system", label: "System Check" },
] as const;

export default function App() {
  const { step, setStep, projectId } = useUi();
  return (
    <>
      <header className="topbar">
        <h1>NarratedDeck Studio</h1>
        <nav className="steps" aria-label="Workflow steps">
          {STEPS.map((s) => (
            <button
              key={s.id}
              aria-current={step === s.id ? "step" : undefined}
              disabled={s.id !== "import" && s.id !== "system" && !projectId}
              onClick={() => setStep(s.id)}
            >
              {s.label}
            </button>
          ))}
        </nav>
      </header>
      <main>
        {step === "import" && <ImportStep />}
        {step === "voice" && <VoiceStep />}
        {step === "review" && <ReviewStep />}
        {step === "export" && <ExportStep />}
        {step === "system" && <SystemCheck />}
      </main>
    </>
  );
}
