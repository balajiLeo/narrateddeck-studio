import { ApiError } from "../lib/api";

export default function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null;
  const detail = error instanceof ApiError ? error.detail : null;
  return (
    <div className="error-box" role="alert">
      <strong>{detail?.message ?? "Something went wrong."}</strong>
      {detail?.slide_number != null && <div>Slide {detail.slide_number}</div>}
      {detail?.remediation && <div>{detail.remediation}</div>}
      <div className="muted">
        Your work has been preserved.
        {detail && <> · Diagnostic ID {detail.diagnostic_id}</>}
      </div>
      {(detail?.retryable ?? true) && onRetry && (
        <button onClick={onRetry} style={{ marginTop: 8 }}>Retry</button>
      )}
    </div>
  );
}
