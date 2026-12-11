import { useSlots, nearestFree } from "./useSlots";
import Counters from "./components/Counters.jsx";
import SlotGrid from "./components/SlotGrid.jsx";
import Guidance from "./components/Guidance.jsx";
import Sustainability from "./components/Sustainability.jsx";
import PeakChart from "./components/PeakChart.jsx";
import ConnectionBanner from "./components/ConnectionBanner.jsx";

export default function Dashboard() {
  const { slots, summary, emissions, connected, lastUpdate, latency } = useSlots();
  const target = nearestFree(slots);

  return (
    <div className="mx-auto max-w-7xl p-4 md:p-6 space-y-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">ParkSmart</h1>
          <p className="muted text-sm">Live slot status and emissions avoided · Campus lot, camera 1</p>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <a href="/display" className="muted underline-offset-2 hover:underline">Entry display ↗</a>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full"
                  style={{ background: connected ? "var(--status-good)" : "var(--status-critical)" }} />
            {connected ? "Live" : "Offline"}
          </span>
        </div>
      </header>

      {!connected && <ConnectionBanner />}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2"><Counters summary={summary} lastUpdate={lastUpdate} /></div>
        <Guidance target={target} summary={summary} />
      </div>

      <SlotGrid slots={slots} highlight={target?.id} />

      <div className="grid gap-4 lg:grid-cols-2">
        <Sustainability emissions={emissions} />
        <PeakChart total={summary?.total} />
      </div>

      <footer className="muted flex flex-wrap justify-between gap-2 pt-2 text-xs">
        <span>
          Push latency (server → browser):{" "}
          {latency.count
            ? `last ${latency.last.toFixed(1)} ms · avg ${latency.avg.toFixed(1)} ms · n=${latency.count}`
            : "waiting for the first update"}
        </span>
        <span>BMSIT&amp;M CSE · BCSP508 Environmental Science Project</span>
      </footer>
    </div>
  );
}
