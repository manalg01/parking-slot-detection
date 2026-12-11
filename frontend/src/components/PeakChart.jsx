import { useEffect, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { API_URL } from "../api";

const REFRESH_MS = 10000; // backend records a point every HISTORY_INTERVAL_S (10 s in the demo config)
const fmt = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

function Tip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="card px-3 py-2 text-xs shadow-sm">
      <div className="muted">{fmt(p.t)}</div>
      <div className="font-semibold">{p.occupied} of {p.total} occupied</div>
    </div>
  );
}

export default function PeakChart({ total }) {
  const [data, setData] = useState([]);
  const [showTable, setShowTable] = useState(false);

  useEffect(() => {
    let stop = false;
    const load = () =>
      fetch(`${API_URL}/api/history`).then((r) => r.json())
        .then((d) => !stop && setData(d.map((p) => ({ total, ...p })))).catch(() => {});
    load();
    const id = setInterval(load, REFRESH_MS);
    return () => { stop = true; clearInterval(id); };
  }, [total]);

  const peak = data.reduce((m, p) => (!m || p.occupied > m.occupied ? p : m), null);
  const yMax = total || Math.max(1, ...data.map((p) => p.occupied));

  return (
    <section className="card p-4">
      <div className="mb-1 flex items-baseline justify-between gap-2">
        <h2 className="font-semibold">Occupied slots over time</h2>
        <button className="muted text-xs underline-offset-2 hover:underline" onClick={() => setShowTable((v) => !v)}>
          {showTable ? "Show chart" : "Show table"}
        </button>
      </div>
      <p className="muted mb-2 text-xs">
        {peak ? `Peak ${peak.occupied} of ${yMax} at ${fmt(peak.t)} · ${data.length} samples since backend start` : "Collecting samples…"}
      </p>
      {showTable ? (
        <div className="max-h-56 overflow-auto text-xs">
          <table className="w-full">
            <thead><tr className="muted text-left"><th className="py-1">Time</th><th>Occupied</th><th>Free</th></tr></thead>
            <tbody>
              {[...data].reverse().map((p) => (
                <tr key={p.t} style={{ borderTop: "1px solid var(--border)" }}>
                  <td className="py-1">{fmt(p.t)}</td><td>{p.occupied}</td><td>{(p.total ?? yMax) - p.occupied}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis dataKey="t" tickFormatter={fmt} minTickGap={48} tick={{ fill: "var(--text-secondary)", fontSize: 11 }}
                     axisLine={{ stroke: "var(--border)" }} tickLine={false} />
              <YAxis domain={[0, yMax]} allowDecimals={false} tick={{ fill: "var(--text-secondary)", fontSize: 11 }}
                     axisLine={false} tickLine={false} />
              <Tooltip content={<Tip />} cursor={{ stroke: "var(--text-secondary)", strokeDasharray: "3 3" }} />
              <Area type="stepAfter" dataKey="occupied" stroke="var(--series-1)" strokeWidth={2}
                    fill="var(--series-1)" fillOpacity={0.12} isAnimationActive={false}
                    activeDot={{ r: 4, stroke: "var(--surface-1)", strokeWidth: 2 }} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
