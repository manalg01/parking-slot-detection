export default function ConnectionBanner() {
  return (
    <div role="alert" className="card flex items-center gap-3 px-4 py-3 text-sm"
         style={{ borderColor: "var(--status-critical)" }}>
      <span aria-hidden className="text-lg" style={{ color: "var(--critical-text)" }}>⚠</span>
      <span>
        <strong>Disconnected from the ParkSmart backend.</strong>{" "}
        <span className="muted">Retrying every 2 s. Is <code>uvicorn main:app --port 8000</code> running in backend/?</span>
      </span>
    </div>
  );
}
