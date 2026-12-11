import { useEffect, useRef, useState } from "react";
import { WS_URL } from "./api";

/** One WebSocket carries all live data: a snapshot on connect, then only changed slots. */
export function useSlots(url = WS_URL) {
  const [slots, setSlots] = useState({});
  const [summary, setSummary] = useState(null);
  const [emissions, setEmissions] = useState(null);
  const [connected, setConnected] = useState(false);
  const [lastUpdate, setLastUpdate] = useState(null);
  const [latency, setLatency] = useState({ last: null, avg: null, count: 0 });
  const retry = useRef(null);
  const lat = useRef({ sum: 0, count: 0 });

  useEffect(() => {
    let ws;
    let alive = true;
    const connect = () => {
      ws = new WebSocket(url);
      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        if (alive) retry.current = setTimeout(connect, 2000);
      };
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        // End-to-end push latency (server and browser on the same machine).
        const ms = (Date.now() / 1000 - msg.ts) * 1000;
        if (msg.type === "update" && ms >= 0 && ms < 60000) {
          lat.current.sum += ms;
          lat.current.count += 1;
          setLatency({ last: ms, avg: lat.current.sum / lat.current.count, count: lat.current.count });
          if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "latency", ms }));
          console.debug(`[ParkSmart] update latency ${ms.toFixed(1)} ms`);
        }
        setSlots((prev) => {
          const next = msg.type === "snapshot" ? {} : { ...prev };
          msg.slots.forEach((s) => { next[s.id] = s; });
          return next;
        });
        setSummary(msg.summary);
        setEmissions(msg.emissions);
        setLastUpdate(new Date(msg.ts * 1000));
      };
    };
    connect();
    return () => {
      alive = false;
      clearTimeout(retry.current);
      if (ws) { ws.onclose = null; ws.close(); }
    };
  }, [url]);

  return { slots: Object.values(slots), summary, emissions, connected, lastUpdate, latency };
}

/** First free slot in zone order (slots.json order), e.g. {zone: "Row A", id: "S03"}. */
export function nearestFree(slots) {
  return slots.find((s) => !s.occupied) || null;
}
