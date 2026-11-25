// Internal audit dashboard: coverage, findings and resolution, drawn from internal-audit.json.
import {
  MONTHS,
  chartCard,
  fillSelect,
  fmtIdr,
  fmtInt,
  fmtPct,
  groupedColumns,
  rankedBars,
  stackedColumns,
  statTiles,
  statusCell,
} from "../viz.js";

// Status colours are reserved for resolution state and always ship with their label.
const STATUS_COLOR = {
  "On time": "var(--status-good)",
  Late: "var(--status-serious)",
  "Open, within SLA": "var(--status-warning)",
  "Open, overdue": "var(--status-critical)",
};
const CURRENT = "var(--series-1)";
const PREVIOUS = "var(--rank-1)";
const AREA_LABEL_WIDTH = 150;

const fmtDec = (v) => v.toFixed(1);
const fmtDays = (v) => (v == null ? "–" : `${fmtDec(v)} days`);
const perAudit = (row) => (row.audits ? row.findings / row.audits : 0);
const dayMonth = (iso) => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;

// Year-over-year delta for a stat tile; `lowerIsBetter` decides which way is good news.
function delta(current, previous, year, lowerIsBetter = false) {
  if (!previous) return null;
  const change = (current - previous) / previous;
  return {
    text: `${change >= 0 ? "▲" : "▼"} ${Math.abs(change * 100).toFixed(0)}% vs same period ${year - 1}`,
    good: lowerIsBetter ? change <= 0 : change >= 0,
  };
}

// Each page owns a Year and an Area filter and redraws its cards when either changes.
function setupPage(page, data, names, render) {
  const { years, areas } = data.meta;
  const year = page.querySelector('[data-filter="year"]');
  const area = page.querySelector('[data-filter="area"]');
  fillSelect(year, years.map((y) => [y, y]), years.at(-1));
  fillSelect(area, [["All", "All areas"], ...areas.map((a) => [a, a])], "All");
  const cards = Object.fromEntries(names.map((name) => [name, chartCard(page.querySelector(`[data-chart="${name}"]`))]));
  const draw = () => {
    const y = Number(year.value);
    const a = area.value;
    render({
      year: y,
      area: a,
      highlight: a === "All" ? null : a,
      slice: data.slices[y][a],
      tables: data.years[y],
      kpis: page.querySelector('[data-slot="kpis"]'),
      cards,
    });
  };
  year.addEventListener("change", draw);
  area.addEventListener("change", draw);
  draw();
}

// ---------- page 1: audit coverage ----------
function coveragePage(page, data) {
  const types = data.meta.clinic_types;
  setupPage(page, data, ["audits-quarter", "audits-area"], ({ year, highlight, slice, tables, kpis, cards }) => {
    const k = slice.kpi;
    statTiles(kpis, [
      { label: "Audits completed", value: fmtInt(k.audits), hero: true, delta: delta(k.audits, k.audits_previous, year), note: "Scheduled and follow-up visits" },
      { label: "Clinics audited", value: `${fmtInt(k.clinics_audited)} of ${fmtInt(k.clinics_active)}`, note: "Open clinics in the period" },
      { label: "Audit coverage", value: fmtPct(k.clinics_active ? k.clinics_audited / k.clinics_active : 0, 0), note: "Clinics audited at least once" },
      { label: "Not yet audited", value: fmtInt(k.clinics_active - k.clinics_audited), note: year < Number(data.meta.as_of.slice(0, 4)) ? "Not visited that year" : "Still on this year's plan" },
    ]);

    const quarters = slice.audits_by_quarter.map((q) => q.quarter);
    const series = types.map((t, i) => ({ label: t, color: `var(--series-${i + 1})`, values: slice.audits_by_quarter.map((q) => q.values[t] || 0) }));
    cards["audits-quarter"].set({
      legend: series.map((se) => ({ label: se.label, color: se.color })),
      draw: (body) => stackedColumns(body, { labels: quarters, titles: quarters.map((q) => `${q} ${year}`), series, label: "Audits per quarter by clinic type", format: fmtInt }),
      table: {
        columns: [{ key: "quarter", label: "Quarter" }, ...types.map((t) => ({ key: t, label: t, numeric: true, format: (v) => fmtInt(v || 0) }))],
        rows: slice.audits_by_quarter.map((q) => ({ quarter: q.quarter, ...q.values })),
      },
    });

    const ranked = tables.findings_by_area.map((r) => ({ ...r, label: r.category, value: r.audits })).sort((a, b) => b.value - a.value);
    cards["audits-area"].set({
      draw: (body) => rankedBars(body, { rows: ranked, color: CURRENT, label: "Audits per area", highlight, format: fmtInt, labelWidth: AREA_LABEL_WIDTH, detail: (r) => [{ value: fmtInt(r.audits), label: "Audits", color: CURRENT }] }),
      table: { columns: [{ key: "label", label: "Area" }, { key: "value", label: "Audits", numeric: true, format: fmtInt }], rows: ranked },
    });
  });
}

// ---------- page 2: findings ----------
function findingsPage(page, data) {
  const names = ["findings-quarter", "findings-type", "findings-area", "findings-clinic-type", "cash-quarter", "clinic-comparison"];
  setupPage(page, data, names, ({ year, area, highlight, slice, tables, kpis, cards }) => {
    const k = slice.kpi;
    const top = [...slice.findings_by_type].sort((a, b) => b.findings - a.findings)[0];
    statTiles(kpis, [
      { label: "Findings", value: fmtInt(k.findings), hero: true, delta: delta(k.findings, k.findings_previous, year, true), note: `From ${fmtInt(k.audits)} audits` },
      { label: "Findings per audit", value: fmtDec(k.audits ? k.findings / k.audits : 0), delta: delta(k.audits ? k.findings / k.audits : 0, k.audits_previous ? k.findings_previous / k.audits_previous : 0, year, true) },
      { label: "Most frequent type", value: top.category, note: `${fmtInt(top.findings)} findings, ${fmtPct(k.findings ? top.findings / k.findings : 0, 0)} of all` },
      { label: "Cash difference", value: fmtIdr(k.cash_difference), delta: delta(k.cash_difference, k.cash_difference_previous, year, true), note: "Sum of rounded cash-count gaps" },
    ]);

    const yoy = (key, title, format) => {
      const rows = slice.findings_by_quarter;
      const series = [
        { label: String(year - 1), color: PREVIOUS, values: rows.map((r) => r[`${key}_previous`]) },
        { label: String(year), color: CURRENT, values: rows.map((r) => r[key]) },
      ];
      return {
        legend: series.map((se) => ({ label: se.label, color: se.color })),
        draw: (body) => groupedColumns(body, { labels: rows.map((r) => r.quarter), series, label: title, format }),
        table: {
          columns: [
            { key: "quarter", label: "Quarter" },
            { key: `${key}_previous`, label: String(year - 1), numeric: true, format },
            { key, label: String(year), numeric: true, format },
          ],
          rows,
        },
      };
    };
    cards["findings-quarter"].set(yoy("findings", "Findings per quarter, this year against last", fmtInt));
    cards["cash-quarter"].set(yoy("cash_difference", "Cash difference per quarter, this year against last", fmtIdr));

    const byType = slice.findings_by_type.map((r) => ({ ...r, label: r.category, value: r.findings })).sort((a, b) => b.value - a.value);
    cards["findings-type"].set({
      draw: (body) => rankedBars(body, { rows: byType, color: CURRENT, label: "Findings by type", format: fmtInt, labelWidth: 120, detail: (r) => [{ value: fmtInt(r.findings), label: String(year), color: CURRENT }, { value: fmtInt(r.findings_previous), label: String(year - 1), color: PREVIOUS }] }),
      table: {
        columns: [
          { key: "label", label: "Finding type" },
          { key: "findings_previous", label: String(year - 1), numeric: true, format: fmtInt },
          { key: "findings", label: String(year), numeric: true, format: fmtInt },
        ],
        rows: byType,
      },
    });

    const rateView = (rows, title, labelWidth, emphasis) => {
      const ranked = rows.map((r) => ({ ...r, label: r.category, value: perAudit(r) })).sort((a, b) => b.value - a.value);
      return {
        draw: (body) => rankedBars(body, { rows: ranked, color: CURRENT, label: title, highlight: emphasis, format: fmtDec, labelWidth, detail: (r) => [{ value: fmtDec(r.value), label: "Findings per audit", color: CURRENT }, { value: `${fmtInt(r.findings)} in ${fmtInt(r.audits)} audits`, label: "" }] }),
        table: {
          columns: [
            { key: "label", label: "Group" },
            { key: "audits", label: "Audits", numeric: true, format: fmtInt },
            { key: "findings", label: "Findings", numeric: true, format: fmtInt },
            { key: "value", label: "Per audit", numeric: true, format: fmtDec },
          ],
          rows: ranked,
        },
      };
    };
    cards["findings-area"].set(rateView(tables.findings_by_area, "Findings per audit by area", AREA_LABEL_WIDTH, highlight));
    cards["findings-clinic-type"].set(rateView(slice.findings_by_clinic_type, "Findings per audit by clinic type", 90));

    const clinics = tables.clinics.filter((c) => area === "All" || c.area === area).map((c) => ({ ...c, change: c.findings - c.findings_previous }));
    const signed = (v) => (v > 0 ? `+${fmtInt(v)}` : v < 0 ? `−${fmtInt(-v)}` : "0");
    cards["clinic-comparison"].set({
      table: {
        limit: 10,
        columns: [
          { key: "clinic_name", label: "Clinic" },
          { key: "area", label: "Area" },
          { key: "clinic_type", label: "Type" },
          { key: "findings_previous", label: `Findings ${year - 1}`, numeric: true, format: fmtInt },
          { key: "findings", label: `Findings ${year}`, numeric: true, format: fmtInt },
          { key: "change", label: "Change", numeric: true, format: signed },
          { key: "cash_difference_previous", label: `Cash diff. ${year - 1}`, numeric: true, format: fmtIdr },
          { key: "cash_difference", label: `Cash diff. ${year}`, numeric: true, format: fmtIdr },
        ],
        rows: clinics,
      },
    });
  });
}

// ---------- page 3: resolution ----------
function resolutionPage(page, data) {
  const { statuses, sla_days: sla } = data.meta;
  setupPage(page, data, ["resolution-quarter", "resolution-area", "resolution-detail"], ({ year, area, highlight, slice, tables, kpis, cards }) => {
    const k = slice.kpi;
    const resolved = k.on_time + k.late;
    statTiles(kpis, [
      { label: "Resolved on time", value: fmtPct(resolved ? k.on_time / resolved : 0, 0), hero: true, note: `${fmtInt(k.on_time)} of ${fmtInt(resolved)} resolved audits, within ${sla} days` },
      { label: "Resolved late", value: fmtInt(k.late), swatch: STATUS_COLOR.Late, note: `Last finding closed after day ${sla}` },
      { label: "Open, overdue", value: fmtInt(k.open_overdue), swatch: STATUS_COLOR["Open, overdue"], note: `Past ${sla} days with findings open` },
      { label: "Median days to resolve", value: fmtDays(k.median_days_to_close), note: `Target: ${sla} days or fewer` },
    ]);

    const quarters = slice.resolution_by_quarter.map((q) => q.quarter);
    const series = statuses.map((st) => ({ label: st, color: STATUS_COLOR[st], values: slice.resolution_by_quarter.map((q) => q.values[st] || 0) }));
    cards["resolution-quarter"].set({
      legend: series.map((se) => ({ label: se.label, color: se.color })),
      draw: (body) => stackedColumns(body, { labels: quarters, titles: quarters.map((q) => `${q} ${year}`), series, label: "Audits with findings per quarter, by resolution status", format: fmtInt }),
      table: {
        columns: [{ key: "quarter", label: "Quarter" }, ...statuses.map((st) => ({ key: st, label: st, numeric: true, format: (v) => fmtInt(v || 0) }))],
        rows: slice.resolution_by_quarter.map((q) => ({ quarter: q.quarter, ...q.values })),
      },
    });

    const ranked = tables.resolution_by_area.map((r) => ({ ...r, label: r.category, value: r.resolved ? r.on_time / r.resolved : 0 })).sort((a, b) => b.value - a.value);
    cards["resolution-area"].set({
      draw: (body) => rankedBars(body, { rows: ranked, color: CURRENT, label: "On-time resolution by area", highlight, format: (v) => fmtPct(v, 0), labelWidth: AREA_LABEL_WIDTH, detail: (r) => [{ value: fmtPct(r.value, 0), label: "Resolved on time", color: CURRENT }, { value: `${fmtInt(r.on_time)} of ${fmtInt(r.resolved)}`, label: "Audits" }, { value: fmtDays(r.median_days_to_close), label: "Median to resolve" }] }),
      table: {
        columns: [
          { key: "label", label: "Area" },
          { key: "resolved", label: "Resolved audits", numeric: true, format: fmtInt },
          { key: "on_time", label: "On time", numeric: true, format: fmtInt },
          { key: "value", label: "On-time rate", numeric: true, format: (v) => fmtPct(v, 0) },
          { key: "median_days_to_close", label: "Median days", numeric: true, format: fmtDays },
        ],
        rows: ranked,
      },
    });

    // Most urgent first: overdue, still open, late; newest reports first within each.
    const order = { "Open, overdue": 0, "Open, within SLA": 1, Late: 2, "On time": 3 };
    const audits = tables.audits
      .filter((a) => area === "All" || a.area === area)
      .sort((a, b) => order[a.resolution_status] - order[b.resolution_status] || b.report_date.localeCompare(a.report_date));
    cards["resolution-detail"].set({
      table: {
        limit: 10,
        columns: [
          { key: "clinic_name", label: "Clinic" },
          { key: "area", label: "Area" },
          { key: "audit_type", label: "Audit" },
          { key: "report_date", label: "Report sent", format: dayMonth },
          { key: "findings", label: "Findings", numeric: true, format: fmtInt },
          { key: "open_findings", label: "Still open", numeric: true, format: fmtInt },
          { key: "days_to_close", label: "Days to resolve", numeric: true, format: (v) => (v == null ? "–" : fmtInt(v)) },
          { key: "resolution_status", label: "Status", cell: (row) => statusCell(row.resolution_status, STATUS_COLOR[row.resolution_status]) },
        ],
        rows: audits,
      },
    });
  });
}

export const pages = { coverage: coveragePage, findings: findingsPage, resolution: resolutionPage };
