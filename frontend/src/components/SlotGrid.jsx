/** One tile per slot, grouped by zone. Colour is always paired with a text label and icon. */
function Tile({ s, highlight }) {
  const color = s.occupied ? "var(--status-critical)" : "var(--status-good)";
  return (
    <div
      title={`${s.id}${s.zone ? ` · ${s.zone}` : ""}: ${s.occupied ? "Occupied" : "Free"}`}
      className="rounded-lg px-2 py-3 text-center transition-colors duration-300"
      style={{
        background: `color-mix(in srgb, ${color} 16%, var(--surface-1))`,
        border: `2px solid ${color}`,
        outline: highlight ? "3px solid var(--series-1)" : "none",
        outlineOffset: 2,
      }}
    >
      <div className="text-base font-semibold">{s.id}</div>
      <div className="text-xs font-medium" style={{ color: s.occupied ? "var(--critical-text)" : "var(--good-text)" }}>
        <span aria-hidden>{s.occupied ? "■ " : "○ "}</span>{s.occupied ? "Occupied" : "Free"}
      </div>
    </div>
  );
}

export default function SlotGrid({ slots, highlight }) {
  const zones = [];
  for (const s of slots) {
    const z = s.zone || "Slots";
    let group = zones.find((g) => g.zone === z);
    if (!group) zones.push((group = { zone: z, slots: [] }));
    group.slots.push(s);
  }
  return (
    <section className="card p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h2 className="font-semibold">Slot map</h2>
        <span className="muted text-xs">Outlined slot = current guidance target</span>
      </div>
      {slots.length === 0 && <div className="muted py-8 text-center text-sm">No slot data yet.</div>}
      <div className="space-y-4">
        {zones.map((g) => {
          const free = g.slots.filter((s) => !s.occupied).length;
          return (
            <div key={g.zone}>
              <div className="muted mb-1.5 text-xs font-medium">{g.zone} · {free} of {g.slots.length} free</div>
              <div className="grid grid-cols-4 gap-2 sm:grid-cols-6 lg:grid-cols-12">
                {g.slots.map((s) => <Tile key={s.id} s={s} highlight={s.id === highlight} />)}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
