import { useEffect, useState } from "react";
import { API_URL } from "../api";

const DEFAULTS = { t_baseline_min: 4.5, t_guided_min: 0.5, burn_l_per_h: 0.6, ef_kg_per_l: { petrol: 2.31, diesel: 2.68 } };

function Stat({ label, value, unit }) {
  return (
    <div>
      <div className="muted text-xs font-medium uppercase tracking-wide">{label}</div>
      <div className="mt-0.5 text-3xl font-bold">
        {value ?? "–"}<span className="muted ml-1 text-sm font-normal">{unit}</span>
      </div>
    </div>
  );
}

export default function Sustainability({ emissions }) {
  const [cfg, setCfg] = useState(DEFAULTS);
  const [fuel, setFuel] = useState("petrol");

  useEffect(() => {
    fetch(`${API_URL}/api/config`).then((r) => (r.ok ? r.json() : null)).then((c) => c && setCfg(c)).catch(() => {});
  }, []);

  const ef = cfg.ef_kg_per_l;
  const factors = { petrol: ef.petrol, diesel: ef.diesel, mix: 0.7 * ef.petrol + 0.3 * ef.diesel };
  const fuelL = emissions?.fuel_l_saved;
  const co2 = fuelL == null ? null : (fuelL * factors[fuel]).toFixed(2);
  const saved = (cfg.t_baseline_min - cfg.t_guided_min).toFixed(1);

  return (
    <section className="card p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Emissions avoided</h2>
        <div role="radiogroup" aria-label="Fuel type" className="flex overflow-hidden rounded-lg text-xs"
             style={{ border: "1px solid var(--border)" }}>
          {[["petrol", "Petrol"], ["diesel", "Diesel"], ["mix", "Fleet mix 70/30"]].map(([k, label]) => (
            <button key={k} role="radio" aria-checked={fuel === k} onClick={() => setFuel(k)}
                    className="px-2.5 py-1 font-medium"
                    style={fuel === k ? { background: "var(--series-1)", color: "#fff" } : { color: "var(--text-secondary)" }}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <Stat label="Cars guided" value={emissions?.cars_guided} />
        <Stat label="Search time avoided" value={emissions?.idle_min_saved} unit="min" />
        <Stat label="Fuel saved" value={fuelL} unit="L" />
        <Stat label="CO₂ avoided" value={co2} unit="kg" />
      </div>
      <p className="muted mt-4 text-xs leading-relaxed">
        Modelled estimate, not measured at the tailpipe: cars parked × {saved} min saved each
        ({cfg.t_baseline_min} min unguided search − {cfg.t_guided_min} min guided) × {cfg.burn_l_per_h} L/h idle
        burn × {factors[fuel].toFixed(2)} kg CO₂/L ({fuel === "mix" ? "70% petrol, 30% diesel" : fuel}).
        Counts cars that parked since the backend started.
      </p>
    </section>
  );
}
