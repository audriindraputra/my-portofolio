// Warehouse dashboard: inventory health, batches, operations and production reservations,
// drawn from warehouse.json.
import {
  MONTHS,
  chartCard,
  fillSelect,
  fmtCompact,
  fmtIdr,
  fmtInt,
  fmtPct,
  lineChart,
  monthLabel,
  monthYearLabel,
  rankedBars,
  stackedColumns,
  statTiles,
  statusCell,
} from "../viz.js";

const COLOR = "var(--series-1)";
// Movement is ordered (fast < slow < dead), so it takes one-hue ordinal steps.
const MOVEMENT_COLOR = { Fast: "var(--rank-1)", Slow: "var(--rank-2)", Dead: "var(--rank-3)" };
const GROUP_COLOR = { Receiving: "var(--series-1)", Issuing: "var(--series-2)", Returns: "var(--series-3)", Cancelled: "var(--deemph)" };
// Status colours are reserved for states and always ship with their label.
const SLA_COLOR = { "On time": "var(--status-good)", Delayed: "var(--status-critical)", Open: "var(--status-warning)" };
const PAST = "var(--status-critical)";
const AGE_BUCKETS = ["0-3 months", "3-6 months", "6-12 months", "1-2 years", "Over 2 years"];
const BLOCKED_BUCKETS = ["Under 1 month", "1-3 months", "3-6 months", "Over 6 months"];

const share = (part, whole) => (whole ? part / whole : 0);
const fmtHours = (v) => (v == null ? "–" : `${v.toFixed(1)} h`);
const dayMonth = (iso) => (iso ? `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}` : "–");
const fromColumns = ({ columns, rows }) => rows.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i]])));
const sumBy = (rows, key) => rows.reduce((a, r) => a + (r[key] || 0), 0);
const cardsFor = (page, names) => Object.fromEntries(names.map((n) => [n, chartCard(page.querySelector(`[data-chart="${n}"]`))]));

function setup(page, specs, render) {
  const filters = {};
  for (const [name, options, selected] of specs) {
    filters[name] = page.querySelector(`[data-filter="${name}"]`);
    fillSelect(filters[name], options, selected);
    filters[name].addEventListener("change", () => render(filters));
  }
  render(filters);
}

// ---------- page 1: inventory health ----------
function inventoryPage(page, data) {
  const { material_types: types, movements, fast_months: fast, dead_months: dead, overstock_months: over } = data.meta;
  const cards = cardsFor(page, ["value-monthly", "stale-categories", "out-of-stock"]);
  const now = fromColumns(data.inventory.now);
  const outOfStock = fromColumns(data.out_of_stock);
  setup(page, [["type", [["All", "All material types"], ...types.map((t) => [t, t])], "All"]], (f) => {
    const type = f.type.value;
    const pick = (r) => type === "All" || r.material_type === type;
    const months = data.inventory.monthly.filter((m) => m.material_type === type);
    const last = months.at(-1);
    const total = movements.reduce((a, mv) => a + (last[`${mv.toLowerCase()}_value`] || 0), 0);
    const stale = (last.slow_value || 0) + (last.dead_value || 0);
    const year = data.meta.as_of.slice(0, 4);
    const ranOut = outOfStock.filter((r) => pick(r) && String(r.year) === year);
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Stock value", value: fmtIdr(total), hero: true, note: `At ${monthYearLabel(last.month)} month end` },
      { label: "Slow and dead stock", value: fmtPct(share(stale, total), 0), swatch: MOVEMENT_COLOR.Dead, note: `${fmtIdr(stale)} not consumed for ${fast}+ months` },
      { label: "Over stock", value: fmtIdr(last.over_stock_value || 0), note: `Above ${over} months of consumption` },
      { label: "Stock-outs this year", value: fmtInt(ranOut.length), note: `Month ends with no stock and open demand, ${year}` },
    ]);

    const series = movements.map((mv) => ({ label: mv, color: MOVEMENT_COLOR[mv], values: months.map((m) => m[`${mv.toLowerCase()}_value`] || 0) }));
    cards["value-monthly"].set({
      legend: series.map((s) => ({ label: s.label, color: s.color })),
      draw: (body) => stackedColumns(body, { labels: months.map((m) => monthLabel(m.month)), titles: months.map((m) => monthYearLabel(m.month)), series, label: "Stock value by movement status at each month end", format: fmtIdr }),
      table: {
        columns: [{ key: "month", label: "Month end", format: monthYearLabel }, ...movements.map((mv) => ({ key: `${mv.toLowerCase()}_value`, label: mv, numeric: true, format: (v) => fmtIdr(v || 0) }))],
        rows: months,
      },
    });
    page.querySelector('[data-chart="value-monthly"] .chart-sub').textContent = `Fast: consumed in the last ${fast} months. Slow: in the last ${dead}. Dead: not for longer.`;

    const byCategory = Object.values(Object.groupBy(now.filter((r) => pick(r) && r.movement !== "Fast"), (r) => r.category))
      .map((rows) => ({ label: rows[0].category, type: rows[0].material_type, value: sumBy(rows, "stock_value"), dead: sumBy(rows.filter((r) => r.movement === "Dead"), "stock_value"), items: rows.length }))
      .sort((a, b) => b.value - a.value)
      .slice(0, 10);
    cards["stale-categories"].set({
      draw: (body) => rankedBars(body, { rows: byCategory, color: MOVEMENT_COLOR.Dead, label: "Categories holding the most slow and dead stock", format: fmtIdr, labelWidth: 110, detail: (r) => [{ value: fmtIdr(r.value), label: "Slow and dead", color: MOVEMENT_COLOR.Dead }, { value: fmtIdr(r.dead), label: "of it dead" }, { value: fmtInt(r.items), label: "Materials" }] }),
      table: { columns: [{ key: "label", label: "Category" }, { key: "type", label: "Type" }, { key: "items", label: "Materials", numeric: true, format: fmtInt }, { key: "value", label: "Slow and dead", numeric: true, format: fmtIdr }, { key: "dead", label: "Dead", numeric: true, format: fmtIdr }], rows: byCategory },
    });

    cards["out-of-stock"].set({
      table: {
        limit: 8,
        columns: [
          { key: "month", label: "Month end", format: monthYearLabel },
          { key: "material", label: "Material" },
          { key: "material_name", label: "Name" },
          { key: "material_type", label: "Type" },
          { key: "demand_next_month", label: "Demand next month", numeric: true, format: fmtInt },
        ],
        rows: ranOut,
      },
    });
  });
}

// ---------- page 2: batches ----------
function batchesPage(page, data) {
  const batches = fromColumns(data.batches);
  const cards = cardsFor(page, ["due-pipeline", "batch-age", "blocked", "due-batches"]);
  const asOf = data.meta.as_of;
  const monthName = (offset) => {
    const m = (Number(asOf.slice(5, 7)) - 1 + offset) % 12;
    return MONTHS[m];
  };
  const specs = [
    ["date", [["expiry", "Expiry date"], ["retest", "Retest date (raw material)"]], "expiry"],
    ["measure", [["value", "Stock value"], ["batches", "Number of batches"]], "value"],
  ];
  setup(page, specs, (f) => {
    const key = `${f.date.value}_month`;
    const measure = f.measure.value === "value" ? (rows) => sumBy(rows, "stock_value") : (rows) => rows.length;
    const format = f.measure.value === "value" ? fmtIdr : fmtInt;
    const dated = batches.filter((b) => b[key] != null);
    const past = dated.filter((b) => b[key] < 0);
    const soon = dated.filter((b) => b[key] >= 0 && b[key] <= 2);
    const pastLabel = f.date.value === "expiry" ? "Already expired" : "Retest overdue";
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: f.date.value === "expiry" ? "Expired, still in stock" : "Retest overdue", value: format(measure(past)), hero: true, swatch: PAST, note: `${fmtInt(past.length)} batches past the date` },
      { label: "Due in the next 3 months", value: format(measure(soon)), note: `${fmtInt(soon.length)} batches, this month included` },
      { label: "Blocked", value: fmtIdr(sumBy(batches.filter((b) => b.stock_type === "Blocked"), "stock_value")), note: `${fmtInt(batches.filter((b) => b.stock_type === "Blocked").length)} batches held back` },
      { label: "In quality inspection", value: fmtInt(batches.filter((b) => b.stock_type === "Quality inspection").length), note: "Batches waiting for release" },
    ]);

    const labels = ["Past due", ...Array.from({ length: 13 }, (_, i) => monthName(i))];
    const values = [measure(past), ...Array.from({ length: 13 }, (_, i) => measure(dated.filter((b) => b[key] === i)))];
    const series = [
      { label: pastLabel, color: PAST, values: values.map((v, i) => (i === 0 ? v : 0)) },
      { label: "Coming due", color: COLOR, values: values.map((v, i) => (i === 0 ? 0 : v)) },
    ];
    cards["due-pipeline"].set({
      legend: series.map((s) => ({ label: s.label, color: s.color })),
      draw: (body) => stackedColumns(body, { labels, titles: ["Already past", ...labels.slice(1).map((l, i) => `${l} (in ${i} months)`)], series, label: `Stock by ${f.date.value} month`, format, axisFormat: fmtCompact }),
      table: { columns: [{ key: "label", label: "Month" }, { key: "value", label: f.measure.value === "value" ? "Stock value" : "Batches", numeric: true, format }], rows: labels.map((label, i) => ({ label, value: values[i] })) },
    });

    const bucketView = (buckets, keyName, rows, title) => {
      const ranked = buckets.map((b) => {
        const inBucket = rows.filter((r) => r[keyName] === b);
        return { label: b, value: measure(inBucket), batches: inBucket.length, stock_value: sumBy(inBucket, "stock_value") };
      });
      return {
        draw: (body) => rankedBars(body, { rows: ranked, color: COLOR, label: title, format, labelWidth: 100, detail: (r) => [{ value: fmtIdr(r.stock_value), label: "Stock value", color: COLOR }, { value: fmtInt(r.batches), label: "Batches" }] }),
        table: { columns: [{ key: "label", label: "Bucket" }, { key: "batches", label: "Batches", numeric: true, format: fmtInt }, { key: "stock_value", label: "Stock value", numeric: true, format: fmtIdr }], rows: ranked },
      };
    };
    cards["batch-age"].set(bucketView(AGE_BUCKETS, "age_bucket", batches, "Stock by batch age"));
    cards.blocked.set(bucketView(BLOCKED_BUCKETS, "blocked_bucket", batches.filter((b) => b.stock_type === "Blocked"), "Blocked stock by time held"));

    const dateKey = `${f.date.value}_date`;
    cards["due-batches"].set({
      table: {
        limit: 10,
        columns: [
          { key: "batch", label: "Batch" },
          { key: "material_name", label: "Material" },
          { key: "material_type", label: "Type" },
          { key: dateKey, label: f.date.value === "expiry" ? "Expiry date" : "Retest date", format: dayMonth },
          { key: "stock_value", label: "Stock value", numeric: true, format: fmtIdr },
          { key: "stock_type", label: "Stock" },
          { key: "state", label: "State", cell: (b) => statusCell(b[key] < 0 ? pastLabel : "Due within 3 months", b[key] < 0 ? PAST : "var(--status-warning)") },
        ],
        rows: [...past, ...soon].sort((a, b) => a[key] - b[key] || b.stock_value - a.stock_value),
      },
    });
  });
}

// ---------- page 3: warehouse operations ----------
function operationsPage(page, data) {
  const { years, activity_groups: groups } = data.meta;
  const cards = cardsFor(page, ["activity-monthly", "confirm-time", "bins"]);
  setup(page, [["year", years.map((y) => [y, y]), years.at(-1)]], (f) => {
    const y = Number(f.year.value);
    const total = data.activities.years.find((a) => a.year === y && a.activity_group === "All");
    const issuing = data.activities.years.find((a) => a.year === y && a.activity_group === "Issuing");
    const binsAll = data.bins.find((b) => b.storage_area === "All");
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Warehouse tasks", value: fmtInt(total.activities), hero: true, note: `Transfer-order items created in ${y}` },
      { label: "TO create to confirm", value: fmtHours(total.create_to_confirm_hours), note: "Average, in work hours" },
      { label: "Confirm to goods issue", value: fmtHours(issuing.confirm_to_gi_hours), note: "Average for issuing tasks, work hours" },
      { label: "Bins occupied", value: fmtPct(share(binsAll.occupied, binsAll.bins), 0), note: `${fmtInt(binsAll.occupied)} of ${fmtInt(binsAll.bins)} bins today` },
    ]);

    const monthly = data.activities.monthly.filter((m) => m.year === y);
    const months = [...new Set(monthly.map((m) => m.month))];
    const series = groups.map((g) => ({ label: g, color: GROUP_COLOR[g], values: months.map((mo) => monthly.find((m) => m.month === mo && m.activity_group === g)?.activities ?? 0) }));
    cards["activity-monthly"].set({
      legend: series.map((s) => ({ label: s.label, color: s.color })),
      draw: (body) => stackedColumns(body, { labels: months.map(monthLabel), titles: months.map(monthYearLabel), series, label: "Warehouse tasks per month by type", format: fmtInt }),
      table: { columns: [{ key: "month", label: "Month", format: monthYearLabel }, ...groups.map((g) => ({ key: g, label: g, numeric: true, format: fmtInt }))], rows: months.map((mo, i) => ({ month: mo, ...Object.fromEntries(series.map((s) => [s.label, s.values[i]])) })) },
    });

    const all = monthly.filter((m) => m.activity_group === "All");
    cards["confirm-time"].set({
      draw: (body) => lineChart(body, { labels: all.map((m) => monthLabel(m.month)), titles: all.map((m) => monthYearLabel(m.month)), values: all.map((m) => m.create_to_confirm_hours), color: COLOR, label: "Average transfer-order create to confirm, work hours", format: fmtHours, seriesLabel: "Create to confirm", axisFormat: (v) => `${v.toFixed(2)} h` }),
      table: {
        columns: [
          { key: "month", label: "Month", format: monthYearLabel },
          { key: "gr_to_create_hours", label: "GR to create", numeric: true, format: fmtHours },
          { key: "create_to_confirm_hours", label: "Create to confirm", numeric: true, format: fmtHours },
          { key: "confirm_to_gi_hours", label: "Confirm to GI", numeric: true, format: fmtHours },
        ],
        rows: all,
      },
    });

    const areas = data.bins.filter((b) => b.storage_area !== "All").map((b) => ({ ...b, label: b.storage_area, value: share(b.occupied, b.bins) })).sort((a, b) => b.value - a.value);
    cards.bins.set({
      draw: (body) => rankedBars(body, { rows: areas, color: COLOR, label: "Bin occupancy by storage area", format: (v) => fmtPct(v, 0), labelWidth: 140, detail: (b) => [{ value: fmtPct(b.value, 0), label: "Occupied", color: COLOR }, { value: `${fmtInt(b.occupied)} of ${fmtInt(b.bins)}`, label: "Bins" }, { value: fmtInt(b.bins - b.occupied), label: "Empty" }] }),
      table: { columns: [{ key: "label", label: "Storage area" }, { key: "bins", label: "Bins", numeric: true, format: fmtInt }, { key: "occupied", label: "Occupied", numeric: true, format: fmtInt }, { key: "value", label: "Occupancy", numeric: true, format: (v) => fmtPct(v, 0) }], rows: areas },
    });
  });
}

// ---------- page 4: production reservations ----------
function reservationsPage(page, data) {
  const { years, sla_days: sla, reservation_statuses: statuses } = data.meta;
  const cards = cardsFor(page, ["on-time-monthly", "open-status", "open-reservations"]);
  const open = fromColumns(data.reservations.open);
  setup(page, [["year", years.map((y) => [y, y]), years.at(-1)]], (f) => {
    const y = Number(f.year.value);
    const months = data.reservations.monthly.filter((m) => m.year === y);
    const decided = sumBy(months, "on_time") + sumBy(months, "delayed");
    const completedDays = months.reduce((a, m) => a + (m.avg_sla_days || 0) * (m.on_time + m.delayed), 0);
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "On time", value: fmtPct(share(sumBy(months, "on_time"), decided), 0), hero: true, note: `Fully issued within ${sla} working days` },
      { label: "Reservations", value: fmtInt(sumBy(months, "reservations")), note: `For process orders, ${y}` },
      { label: "Average SLA", value: `${(completedDays / (decided || 1)).toFixed(1)} days`, note: "Working days to fully issued, weekends excluded" },
      { label: "Open now", value: fmtInt(open.length), swatch: SLA_COLOR.Open, note: `${fmtInt(open.filter((r) => r.sla_status === "Delayed").length)} already past ${sla} days` },
    ]);

    const rates = months.map((m) => ({ ...m, rate: share(m.on_time, m.on_time + m.delayed) }));
    cards["on-time-monthly"].set({
      draw: (body) => lineChart(body, { labels: rates.map((m) => monthLabel(m.month)), titles: rates.map((m) => monthYearLabel(m.month)), values: rates.map((m) => m.rate), color: COLOR, label: "Share of reservations issued on time, by month created", format: (v) => fmtPct(v, 0), seriesLabel: "On time" }),
      table: {
        columns: [
          { key: "month", label: "Month", format: monthYearLabel },
          { key: "reservations", label: "Reservations", numeric: true, format: fmtInt },
          { key: "on_time", label: "On time", numeric: true, format: fmtInt },
          { key: "delayed", label: "Delayed", numeric: true, format: fmtInt },
          { key: "rate", label: "On-time share", numeric: true, format: (v) => fmtPct(v, 0) },
        ],
        rows: rates,
      },
    });

    const status = statuses.filter((s) => s !== "Completed").map((s) => ({ label: s, value: data.reservations.status_now.find((r) => r.reservation_status === s)?.reservations ?? 0 }));
    cards["open-status"].set({
      draw: (body) => rankedBars(body, { rows: status, color: COLOR, label: "Open reservations by status", format: fmtInt, labelWidth: 100, detail: (r) => [{ value: fmtInt(r.value), label: "Reservations", color: COLOR }] }),
      table: { columns: [{ key: "label", label: "Status" }, { key: "value", label: "Reservations", numeric: true, format: fmtInt }], rows: status },
    });

    const progress = (required, state) => (required ? state ?? "Complete" : "Not needed");
    cards["open-reservations"].set({
      table: {
        limit: 10,
        columns: [
          { key: "reservation", label: "Reservation" },
          { key: "process_order", label: "Process order" },
          { key: "created_date", label: "Created", format: dayMonth },
          { key: "rm", label: "Raw material", cell: (r) => document.createTextNode(progress(r.rm_required, r.rm_progress)) },
          { key: "pm", label: "Packaging", cell: (r) => document.createTextNode(progress(r.pm_required, r.pm_progress)) },
          { key: "reservation_status", label: "Status" },
          { key: "sla_days", label: "Working days", numeric: true, format: fmtInt },
          { key: "sla_status", label: "SLA", cell: (r) => statusCell(r.sla_status, SLA_COLOR[r.sla_status]) },
        ],
        rows: open,
      },
    });
  });
}

export const pages = { inventory: inventoryPage, batches: batchesPage, operations: operationsPage, reservations: reservationsPage };
