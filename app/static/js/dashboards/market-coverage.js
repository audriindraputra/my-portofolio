// Market coverage dashboard: the two report pages drawn from market-coverage.json.
import {
  bubbleMap,
  chartCard,
  dateLabel,
  fillSelect,
  fmtIdr,
  fmtInt,
  fmtPct,
  fmtPts,
  lineChart,
  meterCell,
  monthLabel,
  monthYearLabel,
  rankedBars,
  stackedBars,
  stackedColumns,
  statTiles,
  statusCell,
} from "../viz.js";

// ---------- page 1: market coverage overview ----------
function overviewPage(page, data) {
  const { years, channels } = data.meta;
  const channelColor = Object.fromEntries(channels.map((ch, i) => [ch, `var(--series-${i + 1})`]));
  const year = page.querySelector('[data-filter="year"]');
  const channel = page.querySelector('[data-filter="channel"]');
  fillSelect(year, years.map((y) => [y, y]), years.at(-1));
  fillSelect(channel, [["All", "All channels"], ...channels.map((c) => [c, c])], "All");
  const card = (name) => chartCard(page.querySelector(`[data-chart="${name}"]`));
  const cards = {
    revenue: card("revenue-trend"),
    coverage: card("coverage-trend"),
    byChannel: card("coverage-channel"),
    bySegment: card("coverage-segment"),
    byPlatform: card("coverage-platform"),
    cities: card("city-opportunity"),
  };

  const coverageDetail = (row) => [
    { value: fmtPct(row.value), label: "Coverage", color: "var(--series-1)" },
    { value: `${fmtInt(row.registered_outlets)} of ${fmtInt(row.outlets_in_market)}`, label: "Outlets registered" },
  ];
  const attributeView = (rows, title, highlight) => {
    const ranked = rows.map((r) => ({ ...r, label: r.category, value: r.coverage })).sort((a, b) => b.value - a.value);
    return {
      draw: (body) => rankedBars(body, { rows: ranked, color: "var(--series-1)", label: title, highlight, format: (v) => fmtPct(v, 0), detail: coverageDetail }),
      table: {
        columns: [
          { key: "label", label: "Category" },
          { key: "outlets_in_market", label: "Outlets in market", numeric: true, format: fmtInt },
          { key: "registered_outlets", label: "Registered", numeric: true, format: fmtInt },
          { key: "value", label: "Coverage", numeric: true, format: (v) => fmtPct(v) },
        ],
        rows: ranked,
      },
    };
  };

  function render() {
    const slice = data.overview[year.value][channel.value];
    const kpi = slice.kpi;
    const asOf = dateLabel(slice.snapshot);
    const change = kpi.coverage - kpi.baseline_coverage;
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Market coverage", value: fmtPct(kpi.coverage), hero: true, delta: { text: `${change >= 0 ? "▲" : "▼"} ${fmtPts(change)} vs ${dateLabel(slice.baseline)}`, good: change >= 0 }, note: `As of ${asOf}` },
      { label: "Outlets in the market", value: fmtInt(kpi.outlets_in_market), note: "Known from market data" },
      { label: "Registered outlets", value: fmtInt(kpi.registered_outlets), note: "Customers in our master data" },
      { label: "Not yet registered", value: fmtInt(kpi.not_registered), note: "The remaining opportunity" },
    ]);

    const months = slice.revenue_trend.map((m) => m.month);
    const shown = channel.value === "All" ? channels : [channel.value];
    const series = shown.map((ch) => ({ label: ch, color: channelColor[ch], values: slice.revenue_trend.map((m) => m.values[ch] || 0) }));
    cards.revenue.set({
      legend: series.map((se) => ({ label: se.label, color: se.color })),
      draw: (body) => stackedColumns(body, { labels: months.map(monthLabel), titles: months.map(monthYearLabel), series, label: "Monthly revenue by channel" }),
      table: {
        columns: [{ key: "month", label: "Month", format: monthYearLabel }, ...shown.map((ch) => ({ key: ch, label: ch, numeric: true, format: fmtIdr }))],
        rows: slice.revenue_trend.map((m) => ({ month: m.month, ...m.values })),
      },
    });

    const trend = slice.coverage_trend;
    cards.coverage.set({
      draw: (body) => lineChart(body, { labels: trend.map((t) => monthLabel(t.month)), titles: trend.map((t) => monthYearLabel(t.month)), values: trend.map((t) => t.coverage), color: "var(--series-1)", label: "Market coverage over time", format: (v) => fmtPct(v) }),
      table: {
        columns: [
          { key: "month", label: "Month", format: monthYearLabel },
          { key: "outlets_in_market", label: "Outlets in market", numeric: true, format: fmtInt },
          { key: "registered_outlets", label: "Registered", numeric: true, format: fmtInt },
          { key: "coverage", label: "Coverage", numeric: true, format: (v) => fmtPct(v) },
        ],
        rows: trend,
      },
    });

    const highlight = channel.value === "All" ? null : channel.value;
    cards.byChannel.set(attributeView(slice.by_attribute.channel, "Coverage by channel", highlight));
    cards.bySegment.set(attributeView(slice.by_attribute.segment, "Coverage by outlet segment"));
    cards.byPlatform.set(attributeView(slice.by_attribute.platform, "Coverage by platform"));

    cards.cities.set({
      table: {
        limit: 10,
        columns: [
          { key: "city", label: "City / regency" },
          { key: "province", label: "Province" },
          { key: "outlets_in_market", label: "Outlets in market", numeric: true, format: fmtInt },
          { key: "registered_outlets", label: "Registered", numeric: true, format: fmtInt },
          { key: "coverage", label: "Coverage", cell: (row) => meterCell(row.coverage) },
          { key: "not_registered", label: "Not yet registered", numeric: true, format: fmtInt },
        ],
        rows: slice.cities,
      },
    });
  }

  year.addEventListener("change", render);
  channel.addEventListener("change", render);
  render();
}

// ---------- page 2: city expansion map ----------
function citiesPage(page, data) {
  const { years, islands, statuses } = data.meta;
  // Penetration is ordered (white space < untapped < tapped), so it takes one-hue ordinal steps.
  const statusColor = { "White space": "var(--rank-1)", Untapped: "var(--rank-2)", Tapped: "var(--rank-3)" };
  const statusInk = { "White space": "var(--rank-ink-1)", Untapped: "var(--rank-ink-2)", Tapped: "var(--rank-ink-3)" };
  const year = page.querySelector('[data-filter="year"]');
  const island = page.querySelector('[data-filter="island"]');
  fillSelect(year, years.map((y) => [y, y]), years.at(-1));
  fillSelect(island, [["All", "All island groups"], ...islands.map((i) => [i, i])], "All");
  const card = (name) => chartCard(page.querySelector(`[data-chart="${name}"]`));
  const cards = { map: card("city-map"), islands: card("island-status"), detail: card("city-detail") };
  const statusLegend = statuses.map((st) => ({ label: st, color: statusColor[st], shape: "dot" }));

  function render() {
    const all = data.cities[year.value];
    const cities = island.value === "All" ? all : all.filter((c) => c.island === island.value);
    const count = (st) => cities.filter((c) => c.status === st).length;
    statTiles(page.querySelector('[data-slot="kpis"]'), [
      { label: "Cities tracked", value: fmtInt(cities.length), note: island.value === "All" ? "Across Indonesia" : island.value },
      ...statuses.map((st) => ({ label: st, value: fmtInt(count(st)), swatch: statusColor[st], note: `${fmtPct(cities.length ? count(st) / cities.length : 0, 0)} of cities` })),
    ]);

    const columns = [
      { key: "city", label: "City / regency" },
      { key: "province", label: "Province" },
      { key: "island", label: "Island group" },
      { key: "status", label: "Status", cell: (row) => statusCell(row.status, statusColor[row.status]) },
      { key: "outlets_in_market", label: "Outlets in market", numeric: true, format: fmtInt },
      { key: "registered_outlets", label: "Registered", numeric: true, format: fmtInt },
      { key: "transacting_outlets", label: "Buying this year", numeric: true, format: fmtInt },
    ];
    const order = { Tapped: 0, Untapped: 1, "White space": 2 };
    const sorted = [...cities].sort((a, b) => order[a.status] - order[b.status] || b.outlets_in_market - a.outlets_in_market);

    cards.map.set({
      legend: statusLegend,
      draw: (body) => bubbleMap(body, { basemap: data.basemap, points: cities, colorOf: (p) => statusColor[p.status], label: "Map of city penetration status", focus: island.value === "All" ? null : cities }),
      table: { columns, rows: sorted },
    });

    const parts = ["Tapped", "Untapped", "White space"].map((st) => ({ key: st, label: st, color: statusColor[st], ink: statusInk[st] }));
    const rows = islands.map((isl) => {
      const values = {};
      for (const c of all.filter((c) => c.island === isl)) values[c.status] = (values[c.status] || 0) + 1;
      return { label: isl, values };
    });
    cards.islands.set({
      legend: parts.map((p) => ({ label: p.label, color: p.color })),
      draw: (body) => stackedBars(body, { rows, parts, label: "Cities by status and island group", highlight: island.value === "All" ? null : island.value }),
      table: {
        columns: [{ key: "label", label: "Island group" }, ...parts.map((p) => ({ key: p.key, label: p.label, numeric: true, format: (v) => fmtInt(v || 0) }))],
        rows: rows.map((r) => ({ label: r.label, ...r.values })),
      },
    });

    cards.detail.set({ table: { columns: columns.filter((c) => c.key !== "island"), rows: sorted, limit: 10 } });
  }

  year.addEventListener("change", render);
  island.addEventListener("change", render);
  render();
}

export const pages = { overview: overviewPage, cities: citiesPage };
