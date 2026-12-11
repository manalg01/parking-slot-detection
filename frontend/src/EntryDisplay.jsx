import { useSlots, nearestFree } from "./useSlots";

/** Big, glanceable screen for the lot gate: free count + where to go. */
export default function EntryDisplay() {
  const { slots, summary, connected } = useSlots();
  const target = nearestFree(slots);
  const full = summary && summary.free === 0;

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 p-8 text-center"
         style={{ background: "#0f0f10", color: "#efefef" }}>
      <div className="text-2xl font-semibold uppercase tracking-[0.3em]" style={{ color: "#9c9c9c" }}>ParkSmart</div>
      {!summary ? (
        <div className="text-4xl" style={{ color: "#9c9c9c" }}>{connected ? "Loading…" : "Connecting…"}</div>
      ) : full ? (
        <div className="text-[12vw] font-black leading-none" style={{ color: "#f07c7d" }}>LOT FULL</div>
      ) : (
        <>
          <div>
            <div className="text-[22vw] font-black leading-none" style={{ color: "#4cd264" }}>{summary.free}</div>
            <div className="text-3xl font-semibold">free {summary.free === 1 ? "space" : "spaces"}</div>
          </div>
          <div className="rounded-2xl px-8 py-5 text-4xl font-bold" style={{ background: "#1e2a3a" }}>
            Go to {target?.zone ? `${target.zone} · ` : ""}{target?.id} →
          </div>
        </>
      )}
      {!connected && summary && <div className="text-lg" style={{ color: "#f07c7d" }}>⚠ Offline – showing last known state</div>}
    </div>
  );
}
