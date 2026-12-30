"use client";

import { useEffect, useRef } from "react";

/** The New Year weeks, by the visitor's own calendar. */
export const snowSeason = (day: Date) =>
  day.getMonth() === 11 || (day.getMonth() === 0 && day.getDate() <= 14);

/**
 * Light snow over the page for New Year. It takes no clicks, stays off the printed page and is
 * not drawn for someone who asked for less motion. Outside the season nothing moves.
 */
export function Snow() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const el = canvas.current;
    if (!el || !snowSeason(new Date())) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const draw = el.getContext("2d");
    if (!draw) return;

    let width = 0;
    let height = 0;
    const fit = () => {
      const scale = Math.min(window.devicePixelRatio || 1, 2);
      width = el.clientWidth;
      height = el.clientHeight;
      el.width = width * scale;
      el.height = height * scale;
      draw.setTransform(scale, 0, 0, scale, 0, 0);
    };
    fit();
    window.addEventListener("resize", fit);

    // Few enough for a cheap phone and for reading what is underneath.
    const flakes = Array.from({ length: Math.min(90, Math.round(width / 12)) }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      size: 1 + Math.random() * 2.2,
      speed: 18 + Math.random() * 34, // pixels a second
      swing: Math.random() * Math.PI * 2,
    }));

    let before = performance.now();
    let frame = requestAnimationFrame(function fall(now: number) {
      const seconds = Math.min((now - before) / 1000, 0.05);
      before = now;
      draw.clearRect(0, 0, width, height);
      draw.fillStyle = "rgba(170, 200, 235, 0.75)"; // seen on the dark page and the light one
      for (const flake of flakes) {
        flake.swing += seconds;
        flake.y += flake.speed * seconds;
        flake.x += Math.sin(flake.swing) * 12 * seconds;
        if (flake.y > height + 4) {
          flake.y = -4;
          flake.x = Math.random() * width;
        }
        draw.beginPath();
        draw.arc(flake.x, flake.y, flake.size, 0, Math.PI * 2);
        draw.fill();
      }
      frame = requestAnimationFrame(fall);
    });

    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", fit);
    };
  }, []);

  return (
    <canvas
      ref={canvas}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-50 h-full w-full print:hidden"
    />
  );
}
