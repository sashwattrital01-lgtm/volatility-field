import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ChartColumn,
  ChartLine,
  ChartScatter,
  Expand,
  Shrink,
  ScanSearch,
} from "lucide-react";
import { fmt, type Series } from "./api";
import { profile } from "./profile";

export function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(700);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([box]) => {
      if (box.contentRect.width > 0) setW(Math.round(box.contentRect.width));
    });
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export function Chart({
  chart: c,
  initial = profile.chart,
  main = true,
}: {
  chart: Series;
  initial?: string;
  main?: boolean;
}) {
  const [ref, w] = useWidth();
  const [index, focus] = useState<number | null>(null);
  const [mode, setMode] = useState(initial);
  const [expanded, expand] = useState(false);
  const [hide, setHide] = useState("");
  const pts = c.points;
  const size = pts.length;
  const active = index === null ? null : Math.min(size - 1, index);
  const h = expanded ? 460 : w < 460 ? 235 : 273;
  const ids = (["a", "b"] as const).filter((k) => k !== hide);
  const vals = pts
    .flatMap((p) => [
      ...ids.map((k) => p[k]),
      ...(!hide || hide !== "a" ? [p.lo, p.hi] : []),
    ])
    .filter((x): x is number => x != null && Number.isFinite(x));
  const compactPlot = size > Math.max(w / 5, 20);
  const isBar = mode === "bar" && !compactPlot;
  const allBars = isBar;
  const nextMode =
    isBar || mode === "scatter" ? "line" : compactPlot ? "scatter" : "bar";
  const label =
    nextMode === "line"
      ? "Show lines"
      : nextMode === "bar"
        ? "Show bars"
        : "Show points";
  let hi = vals.length ? Math.max(...vals) : 1,
    lo = vals.length ? Math.min(...vals) : 0;
  if (allBars) {
    lo = Math.min(0, lo);
    hi = Math.max(0, hi);
  }
  let pad = hi === lo ? Math.abs(hi) * 0.05 || 1 : (hi - lo) * 0.06;
  if (lo !== 0 || !allBars) lo -= pad;
  if (hi !== 0 || !allBars || lo === 0) hi += pad;
  if (hi <= lo) hi = lo + 1;
  const g = [0, 1, 2, 3, 4].map((t) => lo + ((hi - lo) * t) / 4);
  const decimals = Math.max(
    0,
    Math.min(6, 1 - Math.floor(Math.log10((hi - lo) / 4))),
  );
  const tick = (v: number) =>
    Math.abs(v) >= 10000
      ? new Intl.NumberFormat("en", {
          notation: "compact",
          maximumFractionDigits: 1,
        }).format(v)
      : fmt(v, decimals);
  const left = Math.max(32, ...g.map((x) => tick(x).length * 7.4 + 9));
  const right = 12,
    top = 14,
    base = h - 32,
    pw = Math.max(w - left - right, 1),
    ph = base - top;
  const x = (i: number) =>
    left +
    pw *
      (isBar || size === 1
        ? (i + 0.5) / Math.max(size, 1)
        : i / Math.max(size - 1, 1));
  const y = (n: number) => base - ((n - lo) * ph) / (hi - lo);
  const a = active === null ? undefined : pts[active];
  const path = (k: "a" | "b") =>
    pts
      .map((p, i) =>
        p[k] == null
          ? ""
          : (i > 0 && pts[i - 1][k] != null ? "L" : "M") + x(i) + "," + y(p[k]),
      )
      .join(" ");
  const ticks = Math.max(
    2,
    Math.min(
      size,
      Math.floor(pw / (pts.some((p) => p.x.length > 12) ? 116 : 82)),
    ),
  );
  const selected = size
    ? Array.from(
        new Set(
          Array.from({ length: ticks }, (_, i) =>
            Math.round(((size - 1) * i) / (ticks - 1)),
          ),
        ),
      )
    : [];
  const compact = (s: string) =>
    s.length > (w < 480 ? 11 : 17) ? s.slice(0, w < 480 ? 9 : 15) + "…" : s;
  const pins = (k: "a" | "b") =>
    ids.includes(k)
      ? pts.map((p, i) =>
          p[k] !== null &&
          (size < 15 ||
            mode === "scatter" ||
            (pts[i - 1]?.[k] == null && pts[i + 1]?.[k] == null)) ? (
            <circle
              key={i}
              cx={x(i)}
              cy={y(p[k])}
              r={size > 150 ? 2.1 : 3.4}
              fill={k === "a" ? "var(--primary)" : "var(--alt)"}
              opacity={mode === "scatter" ? 0.73 : 1}
            />
          ) : null,
        )
      : null;
  const id = main ? "primary" : "secondary";
  return (
    <section
      className="panel chart-panel"
      data-testid={main ? "chart" : undefined}
      data-points={size}
    >
      <div className="sectionhead">
        <h2>{c.title}</h2>
        <div className="actions">
          <button
            className="icon"
            aria-label={label}
            title={label}
            onClick={() => setMode(nextMode)}
          >
            {nextMode === "line" ? (
              <ChartLine />
            ) : nextMode === "bar" ? (
              <ChartColumn />
            ) : (
              <ChartScatter />
            )}
          </button>
          <button
            className="icon"
            aria-label={expanded ? "Reduce chart" : "Enlarge chart"}
            title={expanded ? "Reduce chart" : "Enlarge chart"}
            onClick={() => expand(!expanded)}
          >
            {expanded ? <Shrink /> : <Expand />}
          </button>
        </div>
      </div>
      <div className="legend">
        {(["a", "b"] as const).map((k) => (
          <button
            key={k}
            className={hide === k ? "off" : ""}
            aria-pressed={hide !== k}
            onClick={() => setHide(hide === k ? "" : k)}
          >
            <span
              style={{
                background: k === "a" ? "var(--primary)" : "var(--alt)",
              }}
            />
            {c[k].replaceAll("_", " ")}
          </button>
        ))}
        <small>{c.unit}</small>
      </div>
      {!size || !vals.length ? (
        <div className="empty">
          <ScanSearch />
          No observations match this selection.
        </div>
      ) : null}
      <div ref={ref} className="plot" hidden={!size || !vals.length}>
        <svg
          role="img"
          aria-label={
            c.title + ". Use left and right arrow keys to inspect values."
          }
          tabIndex={0}
          width="100%"
          height={h}
          viewBox={"0 0 " + w + " " + h}
          onFocus={() => focus(active ?? Math.floor(size / 2))}
          onBlur={() => focus(null)}
          onPointerMove={(e) => {
            const r = e.currentTarget.getBoundingClientRect();
            focus(
              Math.max(
                0,
                Math.min(
                  size - 1,
                  Math.round(
                    ((((e.clientX - r.left) * w) / r.width - left) / pw) *
                      (isBar ? size : size - 1) -
                      (isBar ? 0.5 : 0),
                  ),
                ),
              ),
            );
          }}
          onPointerLeave={() => focus(null)}
          onKeyDown={(e) => {
            if (e.key === "Escape") focus(null);
            if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
              e.preventDefault();
              focus(
                Math.max(
                  0,
                  Math.min(
                    size - 1,
                    (active ?? 0) + (e.key === "ArrowRight" ? 1 : -1),
                  ),
                ),
              );
            }
          }}
        >
          <defs>
            <linearGradient id={id + "fade"} x1="0" y1="0" x2="0" y2="1">
              <stop stopColor="var(--primary)" stopOpacity=".22" />
              <stop offset="1" stopColor="var(--primary)" stopOpacity=".01" />
            </linearGradient>
          </defs>
          {g.map((v, i) => (
            <g key={i}>
              <line
                x1={left}
                x2={w - right}
                y1={y(v)}
                y2={y(v)}
                stroke="var(--grid)"
                strokeDasharray={i === 0 ? "0" : "3 3"}
              />
              <text x={left - 9} y={y(v) + 4} textAnchor="end">
                {tick(v)}
              </text>
            </g>
          ))}
          {lo < 0 && hi > 0 && (
            <line
              x1={left}
              x2={w - right}
              y1={y(0)}
              y2={y(0)}
              stroke="var(--muted)"
              opacity=".6"
            />
          )}
          {selected.map((i, n) => (
            <text
              key={i}
              x={x(i)}
              y={h - 7}
              textAnchor={
                n === 0 ? "start" : n === selected.length - 1 ? "end" : "middle"
              }
            >
              {compact(pts[i]?.x || "")}
            </text>
          ))}
          {!isBar &&
            hide !== "a" &&
            pts.some((p) => p.lo != null && p.hi != null) &&
            pts.map((p, i) => {
              const q = pts[i + 1];
              return p.lo != null &&
                p.hi != null &&
                q?.lo != null &&
                q.hi != null ? (
                <polygon
                  key={i}
                  points={[
                    [x(i), y(p.lo)],
                    [x(i + 1), y(q.lo)],
                    [x(i + 1), y(q.hi)],
                    [x(i), y(p.hi)],
                  ]
                    .map((v) => v.join(","))
                    .join(" ")}
                  fill="var(--primary)"
                  opacity=".14"
                />
              ) : null;
            })}
          {ids
            .slice()
            .reverse()
            .map((k) => {
              const color = k === "a" ? "var(--primary)" : "var(--alt)";
              const width = Math.min(32, (pw / size) * 0.38);
              if (isBar)
                return (
                  <g key={k}>
                    {pts.map((p, i) =>
                      p[k] == null || p[k] === 0 ? null : (
                        <rect
                          key={i}
                          x={
                            x(i) +
                            (ids.length === 1 ? -0.5 : k === "a" ? -1 : 0.05) *
                              width
                          }
                          y={Math.min(y(p[k]), y(0))}
                          rx={Math.min(width * 0.22, 3)}
                          width={width * 0.95}
                          height={Math.abs(y(p[k]) - y(0))}
                          fill={color}
                          opacity={a && i !== active ? 0.55 : 0.96}
                        />
                      ),
                    )}
                  </g>
                );
              return (
                <g key={k}>
                  {k === "a" &&
                    mode !== "scatter" &&
                    size > 1 &&
                    pts.every((p) => p.a != null) && (
                      <path
                        d={
                          path(k) +
                          " L" +
                          x(size - 1) +
                          "," +
                          base +
                          " L" +
                          x(0) +
                          "," +
                          base +
                          " Z"
                        }
                        fill={"url(#" + id + "fade)"}
                      />
                    )}
                  {mode !== "scatter" && (
                    <path
                      d={path(k)}
                      fill="none"
                      stroke={color}
                      strokeWidth={size > 300 ? 1.5 : 2.35}
                      strokeLinejoin="round"
                      strokeLinecap="round"
                      strokeDasharray={
                        k === "b" && size < 150 ? "6 4" : undefined
                      }
                    />
                  )}
                  {pins(k)}
                </g>
              );
            })}
          {a && active != null && (
            <g>
              <line
                x1={x(active)}
                y1={top}
                x2={x(active)}
                y2={base}
                stroke="var(--muted)"
                strokeDasharray="4 3"
              />
              {ids.map((k) =>
                a[k] !== null && !isBar ? (
                  <circle
                    key={k}
                    cx={x(active)}
                    cy={y(a[k])}
                    r="4.5"
                    stroke="var(--card)"
                    strokeWidth={2}
                    fill={k === "a" ? "var(--primary)" : "var(--alt)"}
                  />
                ) : null,
              )}
            </g>
          )}
        </svg>
        {a && active != null && (
          <div
            role="status"
            className="tip"
            style={{
              [x(active) > w / 2 ? "right" : "left"]: Math.min(
                w * 0.45,
                Math.max(
                  0,
                  (x(active) > w / 2 ? w - x(active) : x(active)) + 10,
                ),
              ),
              top: 10,
            }}
          >
            <strong>{a.x}</strong>
            {ids.map((k) => (
              <div key={k}>
                <i
                  style={{
                    background: k === "a" ? "var(--primary)" : "var(--alt)",
                  }}
                />
                {c[k]}
                <b>{fmt(a[k])}</b>
              </div>
            ))}
            {a.lo != null && a.hi != null && (
              <div>
                Interval{" "}
                <b>
                  {fmt(a.lo)} – {fmt(a.hi)}
                </b>
              </div>
            )}
          </div>
        )}
      </div>
      {size > 0 && (
        <div className="plotfoot">
          <span>
            {fmt(size)} {size === 1 ? "point" : "points"}
            {!isBar &&
              hide !== "a" &&
              pts.some((p) => p.lo != null) &&
              " · Shading shows the interval"}
          </span>
          <div className="actions">
            <button
              aria-label="Previous observation"
              onClick={() =>
                focus(active === null ? size - 1 : Math.max(0, active - 1))
              }
            >
              <ArrowLeft />
            </button>
            <button
              aria-label="Next observation"
              onClick={() =>
                focus(active === null ? 0 : Math.min(size - 1, active + 1))
              }
            >
              <ArrowRight />
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
