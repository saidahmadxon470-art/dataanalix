"use client";

import { useEffect } from "react";

const KEY = "visitor";

/** Says "someone is here" when a page opens and each minute while it stays visible. */
export function VisitPing() {
  useEffect(() => {
    const ping = () => {
      if (document.hidden) return;
      try {
        let id = localStorage.getItem(KEY);
        if (!id) localStorage.setItem(KEY, (id = crypto.randomUUID()));
        navigator.sendBeacon("/api/ping", id);
      } catch {
        // Storage may be blocked; then this visit is not counted.
      }
    };
    ping();
    const timer = setInterval(ping, 60_000);
    return () => clearInterval(timer);
  }, []);
  return null;
}
