function Stat({ label, value, sub, tone }) {
  return (
    <div className="card p-4">
      <div className="muted text-xs font-medium uppercase tracking-wide">{label}</div>
      <div className="mt-1 text-4xl font-bold" style={tone ? { color: tone } : undefined}>{value ?? "–"}</div>
      {sub && <div className="muted mt-1 text-xs">{sub}</div>}
    </div>
  );
}

export default function Counters({ summary, lastUpdate }) {
  const pct = summary?.total ? Math.round((summary.occupied / summary.total) * 100) : null;
  return (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
      <Stat label="Free" value={summary?.free} tone="var(--good-text)" sub="slots available now" />
      <Stat label="Occupied" value={summary?.occupied} tone="var(--critical-text)" />
      <Stat label="Total" value={summary?.total} sub={pct == null ? null : `${pct}% full`} />
      <Stat label="Last change"
            value={<span className="text-2xl">{lastUpdate ? lastUpdate.toLocaleTimeString() : "–"}</span>}
            sub="server time of last push" />
    </div>
  );
}
