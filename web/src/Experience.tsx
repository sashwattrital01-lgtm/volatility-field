import { useState } from "react";
import { fmt, type Context } from "./api";

type Surface = { x: number[]; y: number[]; z: (number | null)[][] };
export default function Experience({ run, change, catalog }: Context) {
  const d = run.extra,
    s: Surface = d.surface,
    t = Number(run.params.maturity);
  const [cell, set] = useState([
    Math.max(0, s.y.indexOf(t)),
    Math.max(0, s.x.indexOf(0)),
  ]);
  const [r, c] = cell;
  const vals = s.z.flat().filter((v): v is number => v !== null);
  const min = Math.min(...vals),
    max = Math.max(...vals);
  const field = catalog.controls
    .find((o) => o.key === "field")
    ?.options.find((o) => o.value === run.params.field)?.label;
  if (!vals.length)
    return (
      <div className="panel feature">This slice has no supported quotes.</div>
    );
  function paint(v: number | null) {
    if (v === null) return "var(--wash)";
    const p = (v - min) / (max - min || 1);
    const a = [22, 62, 138],
      b = [32, 180, 182],
      f = [246, 197, 100];
    return (
      "rgb(" +
      a
        .map((v, i) =>
          Math.round(
            p < 0.5
              ? v + 2 * p * (b[i] - v)
              : b[i] + (p - 0.5) * 2 * (f[i] - b[i]),
          ),
        )
        .join(",") +
      ")"
    );
  }
  return (
    <section className="panel feature">
      <div className="sectionhead">
        <div>
          <div className="eyebrow">
            {d.target} · {field}
          </div>
          <h2>Strike and maturity</h2>
        </div>
        <div className="actions sm">
          {fmt(min, 2)}
          <div className="scaleiv" />
          {fmt(max, 2)} {d.unit}
        </div>
      </div>
      <div className="rail sm">
        <span>Days</span>
        <span>Log moneyness (%)</span>
      </div>
      <div
        className="ivplot"
        style={{
          gridTemplateColumns: "34px repeat(" + s.x.length + ",minmax(0,1fr))",
        }}
      >
        {s.z.map((line, i) => (
          <div key={i} style={{ display: "contents" }}>
            <button
              className={"sm " + (s.y[i] === t ? "em" : "")}
              onClick={() => change("maturity", String(s.y[i]))}
            >
              {s.y[i]}d
            </button>
            {line.map((v, j) => (
              <button
                key={j}
                className={
                  "tile " +
                  (s.y[i] === t ? "chosen " : "") +
                  (v === null ? "na" : "")
                }
                aria-pressed={i === r && c === j}
                style={{ backgroundColor: paint(v) }}
                onPointerEnter={() => set([i, j])}
                onFocus={() => set([i, j])}
                onClick={() => change("maturity", String(s.y[i]))}
                aria-label={
                  s.y[i] +
                  " days, " +
                  s.x[j] +
                  " percent, " +
                  (v === null ? "no quote" : fmt(v, 3) + " " + d.unit)
                }
              />
            ))}
          </div>
        ))}
        <span />
        {s.x.map((n, i) => (
          <span className="sm" key={i}>
            {i % 2 ? "" : n}
          </span>
        ))}
      </div>
      <div className="inspect">
        <div>
          <small>{field}</small>
          <b>
            {s.z[r][c] == null
              ? "Unavailable"
              : fmt(s.z[r][c], 2) + " " + d.unit}
          </b>
        </div>
        <div>
          <small>Maturity</small>
          <b>{s.y[r]} days</b>
        </div>
        <div>
          <small>Log moneyness</small>
          <b>{s.x[c]}%</b>
        </div>
      </div>
      <p className="hint">
        Choose a row to change the smile below. Hatched cells lack coverage. On
        the full holdout, neural net MAE was {fmt(d.holdout.mlp.mae, 3)} pp and
        persistence MAE was {fmt(d.holdout.persistence.mae, 3)} pp. Lower is
        better.
      </p>
    </section>
  );
}
