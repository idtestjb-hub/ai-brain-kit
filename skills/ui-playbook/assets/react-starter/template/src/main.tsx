/* TEST DATA: every figure, item and unit on this page is made up. */
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { FileWarning, Landmark, ReceiptText, TrendingUp, Wallet } from "lucide-react";
import { InsightCard, InsightBars, InsightFigure, InsightLine } from "@/components/mu/system/insight-card/InsightCard";
import { MuGroupedBars } from "@/components/mu/system/mu-grouped-bars/MuGroupedBars";
import { DataTable, type DataTableColumn } from "@/components/mu/system/data-table/DataTable";
import { TableStatus } from "@/components/mu/system/core/table-parts/TableParts";
import type { FilterField } from "@/components/mu/system/core/filter";
import "./theme.css";

// thousands, July to December
const MONTHS = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const INCOME = [1820, 1905, 1870, 1960, 2010, 2140];
const SPENT = [1540, 1610, 1655, 1580, 1720, 1695];
const LAST = [1450, 1490, 1520, 1500, 1610, 1640];
const money = (n: number) => `${n.toLocaleString("en-US")}k`;
const last = <T,>(a: readonly T[], back = 1) => a[a.length - back] as T;

type Row = { id: string; name: string; unit: string; due: string; day: number; amount: number; state: "late" | "soon" | "paid" };
const ROWS: Row[] = [
  { id: "K-201", name: "Management fee, December", unit: "Block A", due: "5 Dec 2026", day: 5, amount: 412, state: "late" },
  { id: "K-202", name: "Electricity collected", unit: "Block B", due: "12 Dec 2026", day: 12, amount: 186, state: "late" },
  { id: "K-203", name: "Lift maintenance", unit: "Block A", due: "31 Dec 2026", day: 31, amount: 95, state: "soon" },
  { id: "K-204", name: "Cleaning service", unit: "Block C", due: "31 Dec 2026", day: 31, amount: 128, state: "soon" },
  { id: "K-205", name: "Shop rent", unit: "Block B", due: "10 Dec 2026", day: 10, amount: 640, state: "paid" },
  { id: "K-206", name: "Parking fees", unit: "Block C", due: "15 Dec 2026", day: 15, amount: 74, state: "paid" },
];
const WORD = { late: "Overdue", soon: "Due soon", paid: "Done" } as const;
const MARK = { late: "failed", soon: "asking", paid: "done" } as const;
const FIELDS: FilterField<Row>[] = [
  { id: "state", label: "Status", kind: "choice", options: Object.entries(WORD).map(([value, label]) => ({ value, label })) },
];
const COLUMNS: DataTableColumn<Row>[] = [
  { id: "name", header: "Item", cell: (r) => r.name, sortBy: (r) => r.name },
  { id: "unit", header: "Unit", cell: (r) => r.unit, sortBy: (r) => r.unit, quiet: true, width: "90px", phone: "hidden" },
  { id: "due", header: "Due", cell: (r) => r.due, sortBy: (r) => r.day, quiet: true, width: "112px" },
  { id: "state", header: "Status", cell: (r) => <TableStatus mark={MARK[r.state]}>{WORD[r.state]}</TableStatus>, sortBy: (r) => WORD[r.state], width: "140px" },
  { id: "amount", header: "Amount", cell: (r) => money(r.amount), sortBy: (r) => r.amount, numeric: true, first: "descending", width: "120px" },
];

function App() {
  const [dark, setDark] = useState(false);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const [done, setDone] = useState<string[]>([]);
  const late = ROWS.filter((r) => r.state === "late" && !done.includes(r.id));
  const soon = ROWS.filter((r) => r.state === "soon");
  const sum = (a: Row[]) => a.reduce((n, r) => n + r.amount, 0);
  const kept = last(INCOME) - last(SPENT);
  const up = Math.round((last(INCOME) / last(INCOME, 2) - 1) * 100);
  const rows = ROWS.map((r) => (done.includes(r.id) ? { ...r, state: "paid" as const } : r));
  const flip = () => { const d = !dark; setDark(d); document.documentElement.dataset.theme = d ? "dark" : "light"; };
  const wait = () => new Promise((r) => setTimeout(r, 700));

  return (
      <div className="app" data-mu-surface="ours" data-mu-light="still">
        <nav className="rail" aria-label="Pages">
          <b>Income and spending</b>
          <a href="#overview" aria-current="page">Overview</a>
          <a href="#items">Items</a>
          <a href="#reports">Reports</a>
        </nav>
        <main>
          <header>
            <div><h1>Income and spending</h1><p>December 2026. Made-up figures to try the layout, in thousands.</p></div>
            <div className="tools">
              <button onClick={() => setLoading(!loading)} aria-pressed={loading}>Loading</button>
              <button onClick={() => setFailed(!failed)} aria-pressed={failed}>Failed</button>
              <button onClick={flip} aria-pressed={dark}>Dark</button>
            </div>
          </header>
          <section className="top">
            <InsightCard icon={TrendingUp} label="This month" kind="lead" loading={loading}>
              Income <b>{money(last(INCOME))}</b>, spending <b>{money(last(SPENT))}</b>. Left over <b>{money(kept)}</b>.
            </InsightCard>
            <InsightCard icon={FileWarning} label="To do" loading={loading}
              rows={[
                ...late.map((r) => ({ id: r.id, title: `${r.name}, ${r.unit}`, hint: `${money(r.amount)}, overdue since ${r.due}`, action: { label: "Received", onAction: async () => { await wait(); setDone((d) => [...d, r.id]); } } })),
                { id: "soon", title: `${soon.length} items due 31 Dec`, hint: `Total ${money(sum(soon))}`, action: { label: "View", onAction: () => document.getElementById("items")?.scrollIntoView() } },
              ]} />
            <InsightCard icon={Landmark} label="Balance" loading={loading}
              visual={<InsightLine points={INCOME.map((t, i) => INCOME.slice(0, i + 1).reduce((a, b) => a + b, 0) - SPENT.slice(0, i + 1).reduce((a, b) => a + b, 0))} label="Running balance from July to December">Running total since July</InsightLine>}>
              The fund grew by <b>{money(INCOME.reduce((a, b) => a + b, 0) - SPENT.reduce((a, b) => a + b, 0))}</b> in six months.
            </InsightCard>
          </section>
          <section className="two">
            <MuGroupedBars title="Income and spending by month" meta="Thousands" categories={MONTHS} height={220}
              series={[{ name: "Income", values: INCOME }, { name: "Spending", values: SPENT }]} format={(v: number) => money(v)} />
            <div className="stack">
              <InsightCard icon={Wallet} label="Spending" loading={loading}
                visual={<InsightBars now={SPENT} was={LAST} names={MONTHS} format={money} caption="July to December, 2025 in grey" />}>
                Spending <b>{money(last(SPENT))}</b>, {last(SPENT) < last(SPENT, 2) ? "down" : "up"} {money(Math.abs(last(SPENT) - last(SPENT, 2)))} from November.
              </InsightCard>
              <InsightCard icon={ReceiptText} label="Income" loading={loading}
                visual={<InsightFigure note={late.length ? `${money(sum(late))} overdue` : "Nothing overdue"} tone={late.length ? "ask" : "ok"}>{money(last(INCOME))}</InsightFigure>}>
                Income is up <b>{up}%</b> from November.
              </InsightCard>
            </div>
          </section>
          <section id="items">
            <DataTable label="Items in December" rows={loading || failed ? [] : rows} loading={loading} failed={failed} onRetry={() => setFailed(false)} columns={COLUMNS} fields={FIELDS} rowKey={(r) => r.id} rowLabel={(r) => r.name} rowKeys defaultSort={{ column: "amount", direction: "descending" }} />
          </section>
        </main>
      </div>
  );
}
createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
