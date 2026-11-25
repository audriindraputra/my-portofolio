// Forecast accuracy dashboard: accuracy, where the forecast misses and how much it moves
// between runs, drawn from forecast.json.
import {
  chartCard,
  fillSelect,
  fmtInt,
  fmtPct,
  fmtPts,
  lineChart,
  monthLabel,
  monthYearLabel,
  rankedBars,
  stackedBars,
  stackedColumns,
  statTiles,
} from "../viz.js";

const COLOR = "var(--series-1)";
// Status colours are reserved for the forecast status and always ship with their label.
const STATUS = [
  { key: "accurate", label: "Accurate", color: "var(--status-good)", ink: "#0b0b0b" },
  { key: "over_rofo", label: "Over ROFO", color: "var(--status-warning)", ink: "#0b0b0b" },
  { key: "under_rofo", label: "Under ROFO", color: "var(--status-serious)", ink: "#0b0b0b" },
];
const TOP = 10;

const share = (part, whole) => (whole ? part / whole : 0);
const signed = (v) => (v > 0 ? `+${fmtInt(v)}` : v < 0 ? `−${fmtInt(-v)}` : "0");
const fmtRatio = (v) => (v == null ? "–" : `${Math.round(v * 100)}%`);

function selects(page, data, names) {
  const { years, tolerances, channels, abc_classes: abc, categories } = data.meta;
  const options = {
    year: [years.map((y) => [y, y]), years.at(-1)],
    tolerance: [tolerances.map((t) => [t, `±${t}%`]), tolerances[0]],
    channel: [[["All", "All channels"], ...channels.map((c) => [c, c])], "All"],
    abc: [[["All", "All classes"], ...abc.map((a) => [a, `Class ${a}`])], "All"],
    category: [[["All", "All categories"], ...categories.map((c) => [c, c])], "All"],
  };
  const found = {};
  for (const name of names) {
    found[name] = page.querySelector(`[data-filter="${name}"]`);
    fillSelect(found[name], ...options[name]);
  }
  return found;
}

function materialRows(table) {
  return table.rows.map((r) => Object.fromEntries(table.columns.map((c, i) => [c, r[i]])));
}

// ---------- page 1: forecast accuracy ----------
function accuracyPage(page, data) {
  const f = selects(page, data, ["year", "tolerance", "channel", "abc"]);
  const cards = { monthly: chartCard(page.querySelector('[data-chart="status-monthly"]')), abc: chartCard(page.querySelector('[data-chart="status-abc"]')) };

  function render() {
    const y = Number(f.year.value);
    const byChannel = data.slices[y][f.tolerance.value][f.channel.value];
    const k = byChannel[f.abc.value].kpi;
    const acc = share(k.accurate, k.scored);
    const before = k.scored_previous ? share(k.accurate_previous, k.scored_previous) : null;
    const bias = share(k.rofo_qty - k.so_qty, k.so_qty);
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      {
        label: "Accurate",
        value: fmtPct(acc, 0),
        hero: true,
        delta: before == null ? null : { text: `${acc >= before ? "▲" : "▼"} ${fmtPts(acc - before)} vs same period ${y - 1}`, good: acc >= before },
        note: `${fmtInt(k.accurate)} of ${fmtInt(k.scored)} material-months within ±${f.tolerance.value}%`,
      },
      { label: "Over ROFO", value: fmtPct(share(k.over_rofo, k.scored), 0), swatch: STATUS[1].color, note: "Forecast above sales: excess stock" },
      { label: "Under ROFO", value: fmtPct(share(k.under_rofo, k.scored), 0), swatch: STATUS[2].color, note: "Forecast below sales: stock-out risk" },
      { label: "Volume bias", value: `${bias >= 0 ? "+" : "−"}${fmtPct(Math.abs(bias))}`, note: "Total forecast against total sales" },
    ]);

    const months = byChannel[f.abc.value].monthly;
    const totals = months.map((m) => m.accurate + m.over_rofo + m.under_rofo);
    const series = STATUS.map((st) => ({ label: st.label, color: st.color, values: months.map((m, i) => share(m[st.key], totals[i])) }));
    cards.monthly.set({
      legend: STATUS.map((st) => ({ label: st.label, color: st.color })),
      draw: (body) => stackedColumns(body, { labels: months.map((m) => monthLabel(m.month)), titles: months.map((m) => monthYearLabel(m.month)), series, label: "Forecast status by month, share of materials", format: (v) => fmtPct(v, 0), axisFormat: (v) => fmtPct(v, 0) }),
      table: {
        columns: [{ key: "month", label: "Month", format: monthYearLabel }, ...STATUS.map((st) => ({ key: st.key, label: st.label, numeric: true, format: fmtInt })), { key: "rate", label: "Accurate share", numeric: true, format: (v) => fmtPct(v, 0) }],
        rows: months.map((m, i) => ({ ...m, rate: share(m.accurate, totals[i]) })),
      },
    });

    const rows = data.meta.abc_classes.map((a) => ({ label: `Class ${a}`, values: Object.fromEntries(STATUS.map((st) => [st.key, byChannel[a].kpi[st.key]])) }));
    cards.abc.set({
      legend: STATUS.map((st) => ({ label: st.label, color: st.color })),
      draw: (body) => stackedBars(body, { rows, parts: STATUS, label: "Forecast status by ABC class", highlight: f.abc.value === "All" ? null : `Class ${f.abc.value}` }),
      table: {
        columns: [{ key: "label", label: "Class" }, ...STATUS.map((st) => ({ key: st.key, label: st.label, numeric: true, format: fmtInt })), { key: "rate", label: "Accurate share", numeric: true, format: (v) => fmtPct(v, 0) }],
        rows: rows.map((r) => ({ label: r.label, ...r.values, rate: share(r.values.accurate, r.values.accurate + r.values.over_rofo + r.values.under_rofo) })),
      },
    });
  }

  for (const select of Object.values(f)) select.addEventListener("change", render);
  render();
}

// ---------- page 2: where the forecast misses ----------
function missesPage(page, data) {
  const f = selects(page, data, ["year", "tolerance", "channel", "abc", "category"]);
  const card = (name) => chartCard(page.querySelector(`[data-chart="${name}"]`));
  const cards = { over: card("top-over"), under: card("top-under"), detail: card("material-detail") };

  function render() {
    const y = Number(f.year.value);
    const accurateKey = `accurate_${f.tolerance.value}`;
    const pick = (value, chosen) => chosen === "All" || value === chosen;
    const materials = materialRows(data.tables[y][f.channel.value].materials)
      .filter((m) => pick(m.abc_class, f.abc.value) && pick(m.category, f.category.value))
      .map((m) => ({ ...m, label: m.material_name, bias: m.rofo_qty - m.so_qty, accuracy: m.so_qty ? m.rofo_qty / m.so_qty : null, accurate: m[accurateKey] }));

    const detail = (m) => [
      { value: signed(m.bias), label: "Forecast minus sales", color: COLOR },
      { value: fmtInt(m.rofo_qty), label: "Forecast (ROFO)" },
      { value: fmtInt(m.so_qty), label: "Sales orders" },
      { value: fmtRatio(m.accuracy), label: "Accuracy" },
    ];
    const topView = (rows, title) => ({
      draw: (body) => rankedBars(body, { rows, color: COLOR, label: title, format: fmtInt, labelWidth: 130, detail }),
      table: {
        columns: [
          { key: "label", label: "Material" },
          { key: "rofo_qty", label: "ROFO", numeric: true, format: fmtInt },
          { key: "so_qty", label: "Sales orders", numeric: true, format: fmtInt },
          { key: "bias", label: "Difference", numeric: true, format: signed },
        ],
        rows,
      },
    });
    const over = materials.filter((m) => m.bias > 0).sort((a, b) => b.bias - a.bias).slice(0, TOP).map((m) => ({ ...m, value: m.bias }));
    const under = materials.filter((m) => m.bias < 0).sort((a, b) => a.bias - b.bias).slice(0, TOP).map((m) => ({ ...m, value: -m.bias }));
    cards.over.set(topView(over, "Most over-forecast materials"));
    cards.under.set(topView(under, "Most under-forecast materials"));

    cards.detail.set({
      table: {
        limit: 12,
        columns: [
          { key: "material", label: "Material" },
          { key: "material_name", label: "Name" },
          { key: "category", label: "Category" },
          { key: "abc_class", label: "ABC" },
          { key: "rofo_qty", label: "ROFO", numeric: true, format: fmtInt },
          { key: "so_qty", label: "Sales orders", numeric: true, format: fmtInt },
          { key: "accuracy", label: "Accuracy", numeric: true, format: fmtRatio },
          { key: "bias", label: "Difference", numeric: true, format: signed },
          { key: "months", label: "Accurate months", numeric: true, cell: (m) => document.createTextNode(`${m.accurate} of ${m.months_scored}`) },
        ],
        rows: [...materials].sort((a, b) => share(a.accurate, a.months_scored) - share(b.accurate, b.months_scored) || Math.abs(b.bias) - Math.abs(a.bias)),
      },
    });
  }

  for (const select of Object.values(f)) select.addEventListener("change", render);
  render();
}

// ---------- page 3: forecast stability ----------
function stabilityPage(page, data) {
  const f = selects(page, data, ["year", "channel"]);
  const cards = { monthly: chartCard(page.querySelector('[data-chart="revision-monthly"]')), category: chartCard(page.querySelector('[data-chart="revision-category"]')) };

  function render() {
    const t = data.tables[Number(f.year.value)][f.channel.value];
    const months = t.revision_monthly.map((m) => ({ ...m, value: share(m.revision_qty, m.rofo_lm_qty) }));
    const total = months.reduce((acc, m) => ({ revision: acc.revision + m.revision_qty, base: acc.base + m.rofo_lm_qty }), { revision: 0, base: 0 });
    const worst = [...months].sort((a, b) => b.value - a.value)[0];
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Average revision", value: fmtPct(share(total.revision, total.base)), hero: true, note: "How far this month's forecast moved from last month's, for the same month" },
      { label: "Largest monthly revision", value: fmtPct(worst?.value ?? 0), note: worst ? monthYearLabel(worst.month) : "" },
      { label: "Units revised", value: fmtInt(total.revision), note: "Sum of absolute changes between runs" },
    ]);

    cards.monthly.set({
      draw: (body) => lineChart(body, { labels: months.map((m) => monthLabel(m.month)), titles: months.map((m) => monthYearLabel(m.month)), values: months.map((m) => m.value), color: COLOR, label: "Forecast revision by month", format: (v) => fmtPct(v), seriesLabel: "Revision" }),
      table: {
        columns: [
          { key: "month", label: "Month", format: monthYearLabel },
          { key: "rofo_lm_qty", label: "Last month's forecast", numeric: true, format: fmtInt },
          { key: "rofo_qty", label: "This month's forecast", numeric: true, format: fmtInt },
          { key: "value", label: "Revision", numeric: true, format: (v) => fmtPct(v) },
        ],
        rows: months,
      },
    });

    const categories = t.revision_category.map((c) => ({ ...c, label: c.category, value: share(c.revision_qty, c.rofo_lm_qty) })).sort((a, b) => b.value - a.value);
    cards.category.set({
      draw: (body) => rankedBars(body, { rows: categories, color: COLOR, label: "Forecast revision by category", format: (v) => fmtPct(v), labelWidth: 120, detail: (c) => [{ value: fmtPct(c.value), label: "Revision", color: COLOR }, { value: fmtInt(c.revision_qty), label: "Units revised" }] }),
      table: { columns: [{ key: "label", label: "Category" }, { key: "revision_qty", label: "Units revised", numeric: true, format: fmtInt }, { key: "value", label: "Revision", numeric: true, format: (v) => fmtPct(v) }], rows: categories },
    });
  }

  for (const select of Object.values(f)) select.addEventListener("change", render);
  render();
}

export const pages = { accuracy: accuracyPage, misses: missesPage, stability: stabilityPage };
