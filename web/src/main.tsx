import {
  Component,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowDownToLine,
  BookOpen,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  ExternalLink,
  FileSpreadsheet,
  FileText,
  LayoutDashboard,
  LoaderCircle,
  Moon,
  RefreshCw,
  Search,
  Sun,
  Table2,
  AlertTriangle,
  ArrowUpDown,
  Info,
  X,
  Link2,
} from "lucide-react";
import {
  api,
  query,
  initial,
  fmt,
  field,
  type Val,
  type Catalog,
  type Run,
  type Values,
  type Row,
  type Metric,
} from "./api";
import { profile, Mark } from "./profile";
import { Controls } from "./Controls";
import { Chart } from "./Chart";
import Experience from "./Experience";
import "@fontsource-variable/manrope";
import "@fontsource-variable/ibm-plex-sans";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./style.css";
import "./special.css";

const root = document.documentElement;
const skey = profile.slug + "-theme";
const nav = [
  ["overview", "Overview", LayoutDashboard],
  ["evidence", "Evidence", Table2],
  ["methods", "Method", BookOpen],
] as const;
class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <div className="empty panel">
        <AlertTriangle />
        This view could not be displayed.
        <button
          className="primary"
          onClick={() => location.replace(location.pathname)}
        >
          Reload defaults
        </button>
      </div>
    ) : (
      this.props.children
    );
  }
}

function Evidence({ rows }: { rows: Row[] }) {
  const [term, search] = useState(""),
    [page, go] = useState(0);
  const [sort, order] = useState({ name: "", dir: 1 });
  const columns = Object.keys(rows[0] || {});
  const matches = useMemo(() => {
    const found = term
      ? rows.filter((r) =>
          Object.values(r).some((v) =>
            String(v ?? "")
              .toLowerCase()
              .includes(term.toLowerCase()),
          ),
        )
      : rows;
    if (!sort.name) return found;
    const collator = new Intl.Collator("en", { numeric: true });
    return [...found].sort((a, b) => {
      const x = a[sort.name],
        y = b[sort.name];
      return (
        (typeof x === "number" && typeof y === "number"
          ? x - y
          : collator.compare(String(x ?? ""), String(y ?? ""))) * sort.dir
      );
    });
  }, [term, sort, rows]);
  const n = 12,
    start = page * n;
  return (
    <section className="panel evidence">
      <div className="sectionhead">
        <div>
          <div className="eyebrow">Scenario evidence</div>
          <h2>
            {fmt(matches.length)} {matches.length === 1 ? "record" : "records"}
          </h2>
        </div>
        <div className="search">
          <Search />
          <input
            type="search"
            value={term}
            onChange={(e) => {
              search(e.target.value);
              go(0);
            }}
            placeholder="Find a record…"
            aria-label="Find a record"
          />
        </div>
      </div>
      <div
        className="scroll"
        tabIndex={0}
        aria-label="Scrollable evidence table"
        data-testid="evidence-table"
      >
        <table>
          <thead>
            <tr>
              {columns.map((c) => (
                <th
                  key={c}
                  aria-sort={
                    sort.name !== c
                      ? "none"
                      : sort.dir > 0
                        ? "ascending"
                        : "descending"
                  }
                >
                  <button
                    onClick={() => {
                      order({ name: c, dir: sort.name === c ? -sort.dir : 1 });
                      go(0);
                    }}
                  >
                    {c}
                    <ArrowUpDown />
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matches.slice(start, start + n).map((r, i) => (
              <tr key={i}>
                {columns.map((c) => (
                  <td key={c} title={String(r[c] ?? "Missing")}>
                    {fmt(r[c], 6)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {!matches.length && (
          <div className="empty">
            No matching records. Try a wider selection.
          </div>
        )}
      </div>
      <div className="pagination">
        <small>
          {matches.length
            ? fmt(start + 1) +
              "–" +
              fmt(Math.min(start + n, matches.length)) +
              " of " +
              fmt(matches.length)
            : "0 records"}{" "}
          · The downloads use the full scenario.
        </small>
        <div className="actions">
          <button
            className="icon"
            disabled={!page}
            onClick={() => go(page - 1)}
            aria-label="Previous page"
          >
            <ChevronLeft />
          </button>
          <button
            className="icon"
            disabled={start + n >= matches.length}
            onClick={() => go(page + 1)}
            aria-label="Next page"
          >
            <ChevronRight />
          </button>
        </div>
      </div>
    </section>
  );
}

function Methods({ meta, run }: { meta: Catalog; run: Run }) {
  return (
    <div className="stack">
      <section className="panel methods">
        <div className="eyebrow">Methodology</div>
        <h2>How the analysis works</h2>
        <p>{meta.description}</p>
        <ol>
          {meta.methods.map((m, i) => (
            <li key={i}>
              <span>{String(i + 1).padStart(2, "0")}</span>
              <p>{m}</p>
            </li>
          ))}
        </ol>
      </section>
      <section className="panel methods">
        <div className="eyebrow">Provenance</div>
        <h2>Data and coverage</h2>
        <p>{meta.source}</p>
        <p>{meta.snapshot}</p>
        <a
          data-testid="source"
          href={meta.source_url}
          target="_blank"
          rel="noreferrer"
        >
          Open source data <ExternalLink />
        </a>
        <p>{run.note}</p>
        <div className="run">Run {run.run_id}</div>
      </section>
    </div>
  );
}

function Kpi({ m, index }: { m: Metric; index: number }) {
  const [open, show] = useState(false);
  const value = m.value;
  const unit = m.unit;
  const currency = ["USD", "EUR", "$"].includes(unit);
  const amount =
    currency && value !== null
      ? (value < 0 ? "−" : "") +
        (unit === "EUR" ? "€" : "$") +
        fmt(Math.abs(value), 2)
      : fmt(value, unit === "%" ? 2 : undefined);
  const shortUnit =
    currency || unit === "score" || unit === "count" ? "" : unit;
  return (
    <div
      className={"metric " + (open ? "show" : "")}
      data-testid="metric"
      data-value={String(value)}
      onMouseLeave={() => show(false)}
    >
      <div className="klabel">
        <span>{m.label}</span>
        <button
          aria-expanded={open}
          aria-label={"About " + m.label}
          onMouseEnter={() => show(true)}
          onClick={() => show(true)}
          onBlur={() => show(false)}
          onKeyDown={(e) => {
            if (e.key === "Escape") show(false);
          }}
        >
          <CircleHelp />
        </button>
      </div>
      <div className="num">
        {amount}
        {shortUnit && (
          <span className={unit === "%" ? "percent" : ""}>
            {unit === "%" ? "%" : shortUnit}
          </span>
        )}
      </div>
      <div className="kdetail">{m.detail}</div>
      {open && (
        <div
          role="tooltip"
          className={"bubble " + (index % 2 ? "alignright" : "")}
        >
          {m.detail}
          <button
            aria-label="Close metric explanation"
            onClick={() => show(false)}
          >
            <X />
          </button>
        </div>
      )}
    </div>
  );
}

function Tools({
  run,
  busy,
  theme,
  toggle,
}: {
  run?: Run;
  busy: boolean;
  theme: string;
  toggle: () => void;
}) {
  const [open, setOpen] = useState(false),
    [copied, copy] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: PointerEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node))
        setOpen(false);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", escape);
    };
  }, []);
  return (
    <div className="actions tools" ref={ref}>
      <button
        data-testid="theme"
        className="icon"
        title="Switch color theme"
        aria-label="Switch color theme"
        onClick={toggle}
      >
        {theme === "light" ? <Moon /> : <Sun />}
      </button>
      <button
        data-testid="export"
        className="primary"
        disabled={!run || busy}
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >
        <ArrowDownToLine />
        Export
        <ChevronDown />
      </button>
      {open && run && !busy && (
        <div className="menu panel">
          {(["csv", "pdf"] as const).map((ext) => (
            <a
              key={ext}
              download
              data-testid={"export-" + ext}
              href={"/api/v1/report." + ext + "?" + query(run.params)}
              onClick={() => setOpen(false)}
            >
              {ext === "pdf" ? <FileText /> : <FileSpreadsheet />}
              {ext === "pdf" ? "Summary PDF" : "Evidence CSV"}
            </a>
          ))}
          <button
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(location.href);
                copy(true);
                setTimeout(() => copy(false), 1800);
              } catch {
                window.prompt("Copy this scenario link", location.href);
              }
            }}
          >
            {copied ? <Check /> : <Link2 />}
            {copied ? "Copied" : "Copy scenario link"}
          </button>
        </div>
      )}
    </div>
  );
}

function App() {
  const [theme, setTheme] = useState(
    localStorage.getItem(skey) || profile.theme,
  );
  root.dataset.theme = theme;
  root.style.setProperty(
    "--primary",
    theme === "light" ? profile.accent : profile.night,
  );
  root.style.setProperty(
    "--alt",
    theme === "light" ? profile.alt : profile.altNight,
  );
  const [tab, choose] = useState("overview");
  const [meta, catalog] = useState<Catalog>();
  const [input, update] = useState<Values>({});
  const [run, receive] = useState<Run>();
  const [failure, fail] = useState(""),
    [busy, setBusy] = useState(true),
    [retry, refresh] = useState(0);
  useEffect(() => {
    if (meta) return;
    const ac = new AbortController();
    setBusy(true);
    fail("");
    api<Catalog>("catalog", { signal: ac.signal })
      .then((c) => {
        const start = initial(c),
          qs = new URLSearchParams(location.search);
        for (const x of c.controls) {
          const v = qs.get(x.key);
          if (v != null) start[x.key] = x.type === "range" ? Number(v) : v;
        }
        update(start);
        catalog(c);
      })
      .catch(() => {
        if (!ac.signal.aborted) {
          fail(
            "The data catalog could not load. Check the service and try again.",
          );
          setBusy(false);
        }
      });
    return () => ac.abort();
  }, [meta, retry]);
  useEffect(() => {
    if (!meta) return;
    const ac = new AbortController();
    setBusy(true);
    fail("");
    const t = setTimeout(
      () => {
        api<Run>("analyze?" + query(input), { signal: ac.signal })
          .then((data) => {
            if (ac.signal.aborted) return;
            receive(data);
            setBusy(false);
            const url = new URL(location.href);
            url.search = query(data.params);
            history.replaceState(null, "", url);
          })
          .catch((e) => {
            if (!ac.signal.aborted) {
              fail(
                e instanceof TypeError
                  ? "The analysis service is unavailable. Check the connection and retry."
                  : e.message,
              );
              setBusy(false);
            }
          });
      },
      run ? 170 : 0,
    );
    return () => {
      clearTimeout(t);
      ac.abort();
    };
  }, [meta, input, retry]);
  function change(key: string, val: Val) {
    update((s) => ({ ...s, [key]: val }));
  }
  const ctx = meta && run ? { catalog: meta, run, change } : undefined;
  return (
    <>
      <header>
        <div className="wrap top">
          <div className="brand">
            <span className="mark">
              <Mark strokeWidth={2.3} />
            </span>
            {profile.name}
          </div>
          <nav aria-label="Workspace">
            {nav.map(([id, txt, Icon]) => (
              <button
                key={id}
                data-testid={id}
                onClick={() => choose(id)}
                aria-current={tab === id ? "page" : undefined}
              >
                <Icon />
                {txt}
              </button>
            ))}
          </nav>
          <Tools
            run={run}
            busy={busy || !!failure}
            theme={theme}
            toggle={() => {
              const next = theme === "light" ? "dark" : "light";
              localStorage.setItem(skey, next);
              setTheme(next);
            }}
          />
        </div>
      </header>
      <main className="wrap">
        <div className="intro">
          <div>
            <div className="eyebrow">
              <span className="dash" />
              {profile.domain}
            </div>
            <h1>{profile.title}</h1>
            <p>{profile.subtitle}</p>
          </div>
          <button
            className="sourceTag"
            onClick={() => choose("methods")}
            title="View data and methodology"
          >
            <i />
            {profile.dataset}
          </button>
        </div>
        <div
          className="grid-layout"
          aria-busy={busy}
          data-run={busy || failure ? undefined : run?.run_id}
        >
          {meta && (
            <Controls
              meta={meta}
              values={input}
              set={change}
              reset={() => update(initial(meta))}
              busy={busy}
            />
          )}
          <div className="workspace stack">
            {failure ? (
              <section className="panel empty" role="alert">
                <AlertTriangle />
                {failure}
                <div className="actions">
                  <button
                    className="primary"
                    data-testid="retry"
                    onClick={() => refresh(retry + 1)}
                  >
                    <RefreshCw />
                    Retry
                  </button>
                  {meta && (
                    <button
                      className="secondary"
                      onClick={() => update(initial(meta))}
                    >
                      Use defaults
                    </button>
                  )}
                </div>
              </section>
            ) : !run || !meta || !ctx ? (
              <div className="stack" role="status">
                <div className="panel skeleton small" />
                <div className="panel skeleton large" />
                <span className="sr-only">Loading analysis</span>
              </div>
            ) : (
              <>
                <div className={"stack " + (busy ? "updating" : "")}>
                  {tab === "overview" ? (
                    <>
                      <div className="panel metrics">
                        {run.metrics.map((m, i) => (
                          <Kpi m={m} key={m.label} index={i} />
                        ))}
                      </div>
                      <Boundary key={"experience-" + run.run_id}>
                        <Experience {...ctx} />
                      </Boundary>
                      <Chart chart={run.chart} key={"chart-" + run.run_id} />
                      <div className="note">
                        <Info />
                        <p>{run.note}</p>
                      </div>
                    </>
                  ) : tab === "evidence" ? (
                    <Evidence key={run.run_id} rows={run.rows} />
                  ) : (
                    <Methods meta={meta} run={run} />
                  )}
                </div>
                {busy && (
                  <div className="working" role="status">
                    <LoaderCircle className="spin" />
                    Updating analysis
                  </div>
                )}
              </>
            )}
          </div>
        </div>
        {run && (
          <footer>
            <span>
              {profile.name} <span> / </span> {profile.domain}
            </span>
            <button
              title="About this result"
              onClick={() => {
                choose("methods");
                scrollTo({ top: 0 });
              }}
            >
              Run {run.run_id}
              <Info />
            </button>
          </footer>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <Boundary>
    <App />
  </Boundary>,
);
