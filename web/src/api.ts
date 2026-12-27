export type Val = string | number;
export type Values = Record<string, Val>;
export type Row = Record<string, Val | boolean | null>;
export type Control = {
  key: string;
  label: string;
  unit?: string;
  type: "select" | "date" | "range";
  min: number | string;
  max: number | string;
  step: number;
  default: Val;
  options: { value: string; label: string }[];
};
export type Catalog = {
  title: string;
  description: string;
  source: string;
  source_url: string;
  snapshot: string;
  methods: string[];
  controls: Control[];
};
export type Metric = {
  label: string;
  unit: string;
  value: number | null;
  detail: string;
};
export type Sample = {
  x: string;
  a: number | null;
  b: number | null;
  lo?: number | null;
  hi?: number | null;
};
export type Series = {
  title: string;
  unit: string;
  a: string;
  b: string;
  points: Sample[];
};
export type Run = {
  params: Values;
  run_id: string;
  metrics: Metric[];
  chart: Series;
  rows: Row[];
  note: string;
  extra: Record<string, any>;
};
export type Context = {
  run: Run;
  catalog: Catalog;
  change: (key: string, value: Val) => void;
};
export const query = (params: Values) =>
  new URLSearchParams(
    Object.entries(params).map(([key, val]) => [key, String(val)]),
  ).toString();
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch("/api/v1/" + path, init);
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(
      typeof e.detail === "string"
        ? e.detail
        : "Those settings could not be applied. Try a different combination.",
    );
  }
  return r.json();
}
export const friendly = (s: string) =>
  s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
export const fmt = (v: unknown, digits?: number): string => {
  if (typeof v !== "number") return v == null || v === "" ? "—" : String(v);
  if (!Number.isFinite(v)) return "—";
  if (v !== 0 && Math.abs(v) < 0.0001) return v.toExponential(2);
  return v.toLocaleString("en-US", {
    maximumFractionDigits:
      digits ?? (Math.abs(v) < 1 ? 5 : Math.abs(v) < 10 ? 4 : 2),
  });
};
export const field = (s: unknown) =>
  String(s ?? "")
    .replace(/\s+\(held-out sample\)/gi, "")
    .replace(
      "Horizontal feature / chart profile feature",
      "Horizontal feature",
    );
export function initial(c: Catalog): Values {
  return Object.fromEntries(c.controls.map((x) => [x.key, x.default]));
}
export function dateIndex(start: Val, d: Val) {
  return Math.round(
    (Date.parse(String(d)) - Date.parse(String(start))) / 86400000,
  );
}
export function dateValue(start: Val, index: number) {
  return new Date(Date.parse(String(start)) + index * 86400000)
    .toISOString()
    .slice(0, 10);
}
