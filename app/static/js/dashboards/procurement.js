// Procurement dashboard: supplier delivery performance and the PO lines to chase,
// drawn from procurement.json.
import {
  MONTHS,
  chartCard,
  fillSelect,
  fmtInt,
  fmtPct,
  fmtPts,
  lineChart,
  monthLabel,
  monthYearLabel,
  rankedBars,
  statTiles,
  statusCell,
} from "../viz.js";

const COLOR = "var(--series-1)";
// Status colours are reserved for delivery issues and always ship with their label.
const ISSUE_COLOR = {
  "Not delivered": "var(--status-critical)",
  "Late and short": "var(--status-critical)",
  Late: "var(--status-serious)",
  Short: "var(--status-warning)",
  "Rejected at inspection": "var(--status-warning)",
};
const MIN_SUPPLIER_LINES = 20; // fewer lines than this make a supplier's rate noise
const RANKED_SUPPLIERS = 10;

const rate = (part, whole) => (whole ? part / whole : 0);
const quality = (inspected, rejected) => (inspected ? 1 - rejected / inspected : 0);
const fmtQuality = (v) => fmtPct(v, 2);
const dayMonth = (iso) => (iso ? `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}` : "–");

// Rates for one group of due lines: the four measures of the original report.
function rates(r) {
  return {
    on_time_rate: rate(r.on_time, r.lines),
    in_full_rate: rate(r.in_full, r.lines),
    otif_rate: rate(r.otif, r.lines),
    quality_rate: quality(r.inspected_qty, r.rejected_qty),
  };
}

function ptsDelta(current, previous, year) {
  if (previous == null) return null;
  const change = current - previous;
  return { text: `${change >= 0 ? "▲" : "▼"} ${fmtPts(change)} vs same period ${year - 1}`, good: change >= 0 };
}

const rateColumns = [
  { key: "lines", label: "Due lines", numeric: true, format: fmtInt },
  { key: "on_time_rate", label: "On time", numeric: true, format: (v) => fmtPct(v) },
  { key: "in_full_rate", label: "In full", numeric: true, format: (v) => fmtPct(v) },
  { key: "otif_rate", label: "OTIF", numeric: true, format: (v) => fmtPct(v) },
  { key: "quality_rate", label: "Quality", numeric: true, format: fmtQuality },
];
const rateDetail = (r) => [
  { value: fmtPct(r.otif_rate), label: "OTIF", color: COLOR },
  { value: fmtPct(r.on_time_rate), label: "On time" },
  { value: fmtPct(r.in_full_rate), label: "In full" },
  { value: fmtInt(r.lines), label: "Due lines" },
];

// ---------- page 1: supplier performance ----------
function performancePage(page, data) {
  const { years, categories } = data.meta;
  const names = Object.keys(categories);
  const year = page.querySelector('[data-filter="year"]');
  const category = page.querySelector('[data-filter="category"]');
  fillSelect(year, years.map((y) => [y, y]), years.at(-1));
  fillSelect(category, [["All", "All categories"], ...names.map((n) => [n, `${n} (${categories[n]})`])], "All");
  const card = (name) => chartCard(page.querySelector(`[data-chart="${name}"]`));
  const cards = { trend: card("otif-trend"), byCategory: card("otif-category"), suppliers: card("supplier-ranking") };

  function render() {
    const y = Number(year.value);
    const slice = data.slices[y][category.value];
    const k = slice.kpi;
    const now = rates(k);
    const before = k.lines_previous
      ? rates({ lines: k.lines_previous, on_time: k.on_time_previous, in_full: k.in_full_previous, otif: k.otif_previous, inspected_qty: k.inspected_qty_previous, rejected_qty: k.rejected_qty_previous })
      : {};
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "OTIF", value: fmtPct(now.otif_rate), hero: true, delta: ptsDelta(now.otif_rate, before.otif_rate, y), note: `${fmtInt(k.otif)} of ${fmtInt(k.lines)} due lines on time and in full` },
      { label: "On time", value: fmtPct(now.on_time_rate), delta: ptsDelta(now.on_time_rate, before.on_time_rate, y), note: "Last receipt by the delivery date" },
      { label: "In full", value: fmtPct(now.in_full_rate), delta: ptsDelta(now.in_full_rate, before.in_full_rate, y), note: "Received quantity covers the order" },
      { label: "Quality", value: fmtQuality(now.quality_rate), delta: ptsDelta(now.quality_rate, before.quality_rate, y), note: "Inspected quantity accepted" },
    ]);

    const months = slice.monthly.map((m) => ({ ...m, ...rates({ ...m, inspected_qty: 0, rejected_qty: 0 }) }));
    cards.trend.set({
      draw: (body) => lineChart(body, { labels: months.map((m) => monthLabel(m.month)), titles: months.map((m) => monthYearLabel(m.month)), values: months.map((m) => m.otif_rate), color: COLOR, label: "OTIF by month of delivery date", format: (v) => fmtPct(v), seriesLabel: "OTIF" }),
      table: { columns: [{ key: "month", label: "Month", format: monthYearLabel }, ...rateColumns.slice(0, 4)], rows: months },
    });

    const byCategory = names.map((n) => ({ label: n, ...data.slices[y][n].kpi, ...rates(data.slices[y][n].kpi) })).map((r) => ({ ...r, value: r.otif_rate })).sort((a, b) => b.value - a.value);
    cards.byCategory.set({
      draw: (body) => rankedBars(body, { rows: byCategory, color: COLOR, label: "OTIF by material category", highlight: category.value === "All" ? null : category.value, format: (v) => fmtPct(v, 0), labelWidth: 160, detail: rateDetail }),
      table: { columns: [{ key: "label", label: "Category" }, ...rateColumns], rows: byCategory },
    });

    const suppliers = slice.suppliers.map((r) => ({ ...r, ...rates(r), label: r.supplier_name })).map((r) => ({ ...r, value: r.otif_rate }));
    const worst = suppliers.filter((r) => r.lines >= MIN_SUPPLIER_LINES).sort((a, b) => a.value - b.value).slice(0, RANKED_SUPPLIERS);
    cards.suppliers.set({
      draw: (body) => rankedBars(body, { rows: worst, color: COLOR, label: "Suppliers with the lowest OTIF", format: (v) => fmtPct(v, 0), labelWidth: 100, detail: rateDetail }),
      table: { columns: [{ key: "label", label: "Supplier" }, ...rateColumns], rows: [...suppliers].sort((a, b) => a.value - b.value) },
    });
  }

  year.addEventListener("change", render);
  category.addEventListener("change", render);
  render();
}

// ---------- page 2: PO lines to chase ----------
function exceptionsPage(page, data) {
  const { years, categories, issues } = data.meta;
  const filters = Object.fromEntries(["year", "category", "supplier", "issue"].map((f) => [f, page.querySelector(`[data-filter="${f}"]`)]));
  fillSelect(filters.year, years.map((y) => [y, y]), years.at(-1));
  fillSelect(filters.category, [["All", "All categories"], ...Object.keys(categories).map((n) => [n, n])], "All");
  fillSelect(filters.issue, [["All", "All issues"], ...issues.map((i) => [i, i])], "All");
  const table = chartCard(page.querySelector('[data-chart="exception-lines"]'));

  // Supplier options follow the year and category, so a choice never yields an empty list.
  const rowsFor = (y) => {
    const { columns, rows } = data.exceptions[y];
    return rows.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i]])));
  };
  function refreshSuppliers(all) {
    const keep = filters.supplier.value || "All";
    const names = [...new Set(all.filter((r) => filters.category.value === "All" || r.category === filters.category.value).map((r) => r.supplier_name))].sort();
    fillSelect(filters.supplier, [["All", "All suppliers"], ...names.map((n) => [n, n])], names.includes(keep) ? keep : "All");
  }

  function render(event) {
    const all = rowsFor(filters.year.value);
    if (event?.target !== filters.supplier && event?.target !== filters.issue) refreshSuppliers(all);
    const pick = (key, value) => value === "All" || key === value;
    const lines = all.filter((r) => pick(r.category, filters.category.value) && pick(r.supplier_name, filters.supplier.value));
    const shown = lines.filter((r) => pick(r.issue, filters.issue.value));
    const count = (issue) => lines.filter((r) => r.issue === issue).length;

    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Lines to chase", value: fmtInt(lines.length), hero: true, note: "Missed OTIF or had stock rejected" },
      { label: "Not delivered", value: fmtInt(count("Not delivered")), swatch: ISSUE_COLOR["Not delivered"], note: "Past the delivery date, nothing received" },
      { label: "Late", value: fmtInt(count("Late") + count("Late and short")), swatch: ISSUE_COLOR.Late, note: `${fmtInt(count("Late and short"))} of them also short` },
      { label: "Short or rejected", value: fmtInt(count("Short") + count("Rejected at inspection")), swatch: ISSUE_COLOR.Short, note: `${fmtInt(count("Rejected at inspection"))} on time and in full but rejected` },
    ]);

    // Most urgent first: nothing received, then late and short, late, short, rejected.
    const order = Object.fromEntries(issues.map((issue, i) => [issue, i]));
    const sorted = [...shown].sort((a, b) => order[a.issue] - order[b.issue] || b.delivery_date.localeCompare(a.delivery_date));
    table.set({
      table: {
        limit: 15,
        columns: [
          { key: "po", label: "PO / item", cell: (r) => document.createTextNode(`${r.po_document} / ${r.po_item}`) },
          { key: "supplier_name", label: "Supplier" },
          { key: "category", label: "Category" },
          { key: "delivery_date", label: "Due", format: dayMonth },
          { key: "last_gr_date", label: "Last receipt", format: dayMonth },
          { key: "ordered_qty", label: "Ordered", numeric: true, format: fmtInt },
          { key: "received_qty", label: "Received", numeric: true, format: fmtInt },
          { key: "rejected_qty", label: "Rejected", numeric: true, format: fmtInt },
          { key: "complete_status", label: "Status" },
          { key: "issue", label: "Issue", cell: (r) => statusCell(r.issue, ISSUE_COLOR[r.issue]) },
        ],
        rows: sorted,
      },
    });
  }

  for (const select of Object.values(filters)) select.addEventListener("change", render);
  render();
}

export const pages = { performance: performancePage, exceptions: exceptionsPage };
