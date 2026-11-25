// Manufacturing dashboard: process orders, machines and returns to the warehouse, drawn
// from manufacturing.json.
import {
  MONTHS,
  chartCard,
  fillSelect,
  fmtCompact,
  fmtInt,
  fmtPct,
  fmtPts,
  groupedColumns,
  lineChart,
  monthLabel,
  monthYearLabel,
  rankedBars,
  statTiles,
  statusCell,
} from "../viz.js";

const CURRENT = "var(--series-1)";
const PREVIOUS = "var(--rank-1)";
// Status colours are reserved for order and return states and always ship with a label.
const STATUS_COLOR = {
  Overdue: "var(--status-critical)",
  Delayed: "var(--status-serious)",
  "NOT GOOD": "var(--status-warning)",
  "On time": "var(--status-good)",
  GOOD: "var(--status-good)",
};

const share = (part, whole) => (whole ? part / whole : 0);
const dayMonth = (iso) => (iso ? `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}` : "–");
const asOfLabel = (data) => dayMonth(data.meta.as_of);
const fromColumns = ({ columns, rows }) => rows.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i]])));

function pctDelta(current, previous, year) {
  if (!previous) return null;
  const change = (current - previous) / previous;
  return { text: `${change >= 0 ? "▲" : "▼"} ${Math.abs(change * 100).toFixed(1)}% vs same period ${year - 1}`, good: change >= 0 };
}
function ptsDelta(current, previous, year) {
  if (previous == null) return null;
  return { text: `${current >= previous ? "▲" : "▼"} ${fmtPts(current - previous)} vs same period ${year - 1}`, good: current >= previous };
}

function setup(page, specs, render) {
  const filters = {};
  for (const [name, options, selected] of specs) {
    filters[name] = page.querySelector(`[data-filter="${name}"]`);
    fillSelect(filters[name], options, selected);
    filters[name].addEventListener("change", () => render(filters));
  }
  render(filters);
}
const cardsFor = (page, names) => Object.fromEntries(names.map((n) => [n, chartCard(page.querySelector(`[data-chart="${n}"]`))]));

// ---------- page 1: process orders ----------
function proPage(page, data) {
  const { years, plants, steps, lead_target_days: target, recipe_tolerance: tol } = data.meta;
  const cards = cardsFor(page, ["delivery-monthly", "open-steps", "not-good", "pro-exceptions"]);
  const plantOptions = [["All", "All plants"], ...plants.map((p) => [p, p])];
  setup(page, [["year", years.map((y) => [y, y]), years.at(-1)], ["plant", plantOptions, "All"]], (f) => {
    const y = Number(f.year.value);
    const plant = f.plant.value;
    const slice = data.pro[y][plant];
    const k = slice.kpi;
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Units received", value: fmtCompact(k.delivered_qty), hero: true, delta: pctDelta(k.delivered_qty, k.delivered_previous, y), note: `From ${fmtInt(k.closed)} finished process orders` },
      { label: "On time", value: fmtPct(share(k.on_time, k.closed), 0), delta: ptsDelta(share(k.on_time, k.closed), k.closed_previous ? share(k.on_time_previous, k.closed_previous) : null, y), note: `Released to received within ${target} days` },
      { label: "Recipe GOOD", value: fmtPct(share(k.good, k.closed), 0), delta: ptsDelta(share(k.good, k.closed), k.closed_previous ? share(k.good_previous, k.closed_previous) : null, y), note: `Machine hours within ±${tol * 100}% of standard` },
      { label: "Median lead time", value: `${k.median_lead_days.toFixed(0)} days`, note: `Target: ${target} days or fewer` },
    ]);

    const months = slice.monthly;
    const series = [
      { label: String(y - 1), color: PREVIOUS, values: months.map((m) => m.delivered_previous) },
      { label: String(y), color: CURRENT, values: months.map((m) => m.delivered_qty) },
    ];
    cards["delivery-monthly"].set({
      legend: series.map((se) => ({ label: se.label, color: se.color })),
      draw: (body) => groupedColumns(body, { labels: months.map((m) => monthLabel(m.month)), series, label: "Units received per month, this year against last", format: fmtInt }),
      table: {
        columns: [
          { key: "month", label: "Month", format: monthYearLabel },
          { key: "delivered_previous", label: String(y - 1), numeric: true, format: fmtInt },
          { key: "delivered_qty", label: String(y), numeric: true, format: fmtInt },
          { key: "planned_qty", label: "Planned (released)", numeric: true, format: fmtInt },
          { key: "attainment", label: "Received vs plan", numeric: true, format: (v) => fmtPct(v, 0) },
        ],
        rows: months.map((m) => ({ ...m, attainment: share(m.delivered_qty, m.planned_qty) })),
      },
    });

    // A snapshot: open orders do not belong to a year, only to today.
    const open = steps.map((step) => data.open_steps.find((s) => s.plant === plant && s.current_step === step) ?? { current_step: step, orders: 0, overdue: 0 });
    const openRows = open.map((s) => ({ ...s, label: s.current_step, value: s.orders }));
    cards["open-steps"].set({
      draw: (body) => rankedBars(body, { rows: openRows, color: CURRENT, label: "Open process orders by step", format: fmtInt, labelWidth: 90, detail: (r) => [{ value: fmtInt(r.orders), label: "Open orders", color: CURRENT }, { value: fmtInt(r.overdue), label: `Past ${target} days` }] }),
      table: { columns: [{ key: "label", label: "Step" }, { key: "orders", label: "Open orders", numeric: true, format: fmtInt }, { key: "overdue", label: `Past ${target} days`, numeric: true, format: fmtInt }], rows: openRows },
    });
    page.querySelector('[data-chart="open-steps"] .chart-sub').textContent = `Where unfinished orders are on ${asOfLabel(data)}, whatever the year`;

    const materials = slice.materials.map((m) => ({ ...m, label: m.material_name, value: m.not_good }));
    cards["not-good"].set({
      draw: (body) => rankedBars(body, { rows: materials, color: CURRENT, label: "Materials with the most NOT GOOD orders", format: fmtInt, labelWidth: 130, detail: (m) => [{ value: fmtInt(m.not_good), label: "NOT GOOD orders", color: CURRENT }, { value: fmtPct(share(m.not_good, m.closed), 0), label: `of ${fmtInt(m.closed)} finished` }] }),
      table: { columns: [{ key: "label", label: "Material" }, { key: "closed", label: "Finished orders", numeric: true, format: fmtInt }, { key: "not_good", label: "NOT GOOD", numeric: true, format: fmtInt }], rows: materials },
    });

    const exceptions = fromColumns(data.exceptions[y]).filter((r) => plant === "All" || r.plant === plant);
    const status = (r) => statusCell(r.delivery_status, STATUS_COLOR[r.delivery_status]);
    cards["pro-exceptions"].set({
      table: {
        limit: 12,
        columns: [
          { key: "process_order", label: "Process order" },
          { key: "batch", label: "Batch" },
          { key: "material_name", label: "Material" },
          { key: "plant", label: "Plant" },
          { key: "release_date", label: "Released", format: dayMonth },
          { key: "last_gr_date", label: "Received", format: dayMonth },
          { key: "lead_days", label: "Lead days", numeric: true, format: fmtInt },
          { key: "delivery_status", label: "Delivery", cell: status },
          { key: "recipe_status", label: "Recipe", cell: (r) => (r.recipe_status ? statusCell(r.recipe_status, STATUS_COLOR[r.recipe_status]) : document.createTextNode(`At ${r.current_step}`)) },
          { key: "hours_vs_standard", label: "Hours vs standard", numeric: true, format: (v) => (v == null ? "–" : `${v >= 0 ? "+" : "−"}${fmtPct(Math.abs(v), 0)}`) },
        ],
        rows: exceptions,
      },
    });
  });
}

// ---------- page 2: machines ----------
function machinesPage(page, data) {
  const { years, plants, stages } = data.meta;
  const cards = cardsFor(page, ["utilization", "queue", "utilization-monthly"]);
  const specs = [
    ["year", years.map((y) => [y, y]), years.at(-1)],
    ["stage", [["All", "All stages"], ...stages.map((s) => [s, s])], "All"],
    ["plant", [["All", "All plants"], ...plants.map((p) => [p, p])], "All"],
  ];
  setup(page, specs, (f) => {
    const keep = (r) => (f.stage.value === "All" || r.stage === f.stage.value) && (f.plant.value === "All" || r.plant === f.plant.value);
    const monthsRows = fromColumns(data.machines[f.year.value]).filter(keep);
    const sum = (rows) => rows.reduce((a, r) => ({ run: a.run + r.run_hours, planned: a.planned + r.planned_hours, calendar: a.calendar + r.calendar_hours, std: a.std + r.std_hours }), { run: 0, planned: 0, calendar: 0, std: 0 });
    const total = sum(monthsRows);
    const queue = data.queue.filter(keep);
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Planned utilization", value: fmtPct(share(total.run, total.planned), 0), hero: true, note: "Hours run against the machines' shift hours" },
      { label: "Theoretical utilization", value: fmtPct(share(total.run, total.calendar), 0), note: "Hours run against every hour of the month" },
      { label: "Performance", value: fmtPct(share(total.std, total.run), 0), note: "Standard hours for the work done, per hour run" },
      { label: "Orders queued", value: fmtInt(queue.reduce((a, q) => a + q.queued, 0)), note: `Waiting for a machine on ${asOfLabel(data)}` },
    ]);

    const byMachine = Object.values(Object.groupBy(monthsRows, (r) => r.machine)).map((rows) => {
      const t = sum(rows);
      return { label: rows[0].machine, stage: rows[0].stage, plant: rows[0].plant, shifts: rows[0].shifts, run_hours: t.run, value: share(t.run, t.planned), theoretical: share(t.run, t.calendar), performance: share(t.std, t.run) };
    }).sort((a, b) => b.value - a.value);
    cards.utilization.set({
      draw: (body) => rankedBars(body, { rows: byMachine, color: CURRENT, label: "Planned utilization by machine", format: (v) => fmtPct(v, 0), labelWidth: 60, detail: (m) => [{ value: fmtPct(m.value, 0), label: "Planned utilization", color: CURRENT }, { value: fmtPct(m.theoretical, 0), label: "Theoretical" }, { value: fmtPct(m.performance, 0), label: "Performance" }, { value: `${m.shifts} shifts, ${m.plant}`, label: "" }] }),
      table: {
        columns: [
          { key: "label", label: "Machine" },
          { key: "stage", label: "Stage" },
          { key: "plant", label: "Plant" },
          { key: "shifts", label: "Shifts", numeric: true, format: fmtInt },
          { key: "run_hours", label: "Hours run", numeric: true, format: fmtInt },
          { key: "value", label: "Planned util.", numeric: true, format: (v) => fmtPct(v, 0) },
          { key: "theoretical", label: "Theoretical util.", numeric: true, format: (v) => fmtPct(v, 0) },
          { key: "performance", label: "Performance", numeric: true, format: (v) => fmtPct(v, 0) },
        ],
        rows: byMachine,
      },
    });

    const queued = queue.filter((q) => q.queued + q.running > 0).map((q) => ({ ...q, label: q.machine, value: q.queued })).sort((a, b) => b.value - a.value || b.running - a.running);
    cards.queue.set({
      draw: (body) => rankedBars(body, { rows: queued, color: CURRENT, label: "Orders waiting per machine", format: fmtInt, labelWidth: 60, detail: (q) => [{ value: fmtInt(q.queued), label: "Waiting", color: CURRENT }, { value: fmtInt(q.running), label: "Running now" }, { value: q.stage, label: q.plant }] }),
      table: { columns: [{ key: "label", label: "Machine" }, { key: "stage", label: "Stage" }, { key: "queued", label: "Waiting", numeric: true, format: fmtInt }, { key: "running", label: "Running", numeric: true, format: fmtInt }], rows: queued },
    });

    const months = Object.entries(Object.groupBy(monthsRows, (r) => r.month)).sort(([a], [b]) => a.localeCompare(b)).map(([month, rows]) => {
      const t = sum(rows);
      return { month, value: share(t.run, t.planned), theoretical: share(t.run, t.calendar), run_hours: t.run };
    });
    cards["utilization-monthly"].set({
      draw: (body) => lineChart(body, { labels: months.map((m) => monthLabel(m.month)), titles: months.map((m) => monthYearLabel(m.month)), values: months.map((m) => m.value), color: CURRENT, label: "Planned utilization by month", format: (v) => fmtPct(v, 0), seriesLabel: "Planned utilization" }),
      table: {
        columns: [
          { key: "month", label: "Month", format: monthYearLabel },
          { key: "run_hours", label: "Hours run", numeric: true, format: fmtInt },
          { key: "value", label: "Planned util.", numeric: true, format: (v) => fmtPct(v, 0) },
          { key: "theoretical", label: "Theoretical util.", numeric: true, format: (v) => fmtPct(v, 0) },
        ],
        rows: months,
      },
    });
  });
}

// ---------- page 3: returns to the warehouse ----------
function returnsPage(page, data) {
  const { storage_areas: areas, pending_buckets: buckets } = data.meta;
  const cards = cardsFor(page, ["pending-age", "planners", "pending-lines"]);
  const options = [["All", "All storage areas"], ...Object.entries(areas).map(([code, name]) => [code, `${code} ${name}`])];
  setup(page, [["area", options, "All"]], (f) => {
    const area = f.area.value;
    const k = data.returns.areas.find((a) => a.storage_area === area);
    const year = data.meta.as_of.slice(0, 4);
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Waiting for an IDN", value: fmtInt(k.pending), hero: true, note: `Lines recorded for return, no document yet, on ${asOfLabel(data)}` },
      { label: "Quantity to return", value: fmtInt(k.pending_qty), note: "Withdrawn beyond what the orders needed" },
      { label: "Held in quality inspection", value: fmtInt(k.pending_in_qi), note: "Cannot go back until released" },
      { label: "Median days to IDN", value: k.median_days_to_idn == null ? "–" : `${k.median_days_to_idn} days`, note: `${fmtInt(k.created_this_year)} IDNs created in ${year}` },
    ]);

    const age = buckets.map((b) => ({ label: b, value: data.returns.age.find((a) => a.storage_area === area && a.pending_bucket === b)?.lines ?? 0 }));
    cards["pending-age"].set({
      draw: (body) => rankedBars(body, { rows: age, color: CURRENT, label: "Lines waiting for an IDN, by age", format: fmtInt, labelWidth: 100, detail: (r) => [{ value: fmtInt(r.value), label: "Lines waiting", color: CURRENT }] }),
      table: { columns: [{ key: "label", label: "Waiting" }, { key: "value", label: "Lines", numeric: true, format: fmtInt }], rows: age },
    });

    const planners = data.returns.planners.filter((p) => p.storage_area === area).map((p) => ({ ...p, label: p.created_by, value: p.lines })).sort((a, b) => b.value - a.value);
    cards.planners.set({
      draw: (body) => rankedBars(body, { rows: planners, color: CURRENT, label: "IDNs created by planner", format: fmtInt, labelWidth: 80, detail: (p) => [{ value: fmtInt(p.lines), label: "IDNs created", color: CURRENT }, { value: `${p.median_days_to_idn} days`, label: "Median time to create" }] }),
      table: { columns: [{ key: "label", label: "Planner" }, { key: "lines", label: "IDNs created", numeric: true, format: fmtInt }, { key: "median_days_to_idn", label: "Median days", numeric: true, format: fmtInt }], rows: planners },
    });

    const pending = fromColumns(data.returns.pending).filter((r) => area === "All" || r.storage_area === area);
    cards["pending-lines"].set({
      table: {
        limit: 12,
        columns: [
          { key: "return_line", label: "Line" },
          { key: "process_order", label: "Process order" },
          { key: "material_name", label: "Product" },
          { key: "component", label: "Component" },
          { key: "component_type", label: "Type" },
          { key: "storage_area", label: "Area" },
          { key: "return_qty", label: "Qty to return", numeric: true, format: fmtInt },
          { key: "stock_type", label: "Stock" },
          { key: "recorded_date", label: "Recorded", format: dayMonth },
          { key: "months_pending", label: "Months waiting", numeric: true, format: fmtInt },
        ],
        rows: pending,
      },
    });
  });
}

export const pages = { pro: proPage, machines: machinesPage, returns: returnsPage };
