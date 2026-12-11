export default function Guidance({ target, summary }) {
  const full = summary && summary.free === 0;
  return (
    <div className="card flex flex-col justify-center p-4">
      <div className="muted text-xs font-medium uppercase tracking-wide">Guidance</div>
      {!summary ? (
        <div className="mt-2 text-lg muted">Waiting for data…</div>
      ) : full ? (
        <div className="mt-2 text-2xl font-bold" style={{ color: "var(--critical-text)" }}>Lot full</div>
      ) : (
        <>
          <div className="mt-1 text-sm muted">Nearest free</div>
          <div className="text-3xl font-bold">
            {target?.zone ? `${target.zone}, ` : ""}{target?.id}
          </div>
          <div className="muted mt-1 text-xs">First free slot counted from the entry, in slot-map order</div>
        </>
      )}
    </div>
  );
}
