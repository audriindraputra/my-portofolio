// Shared chart library for the dashboards: formatting, DOM helpers, SVG charts, tables.
// Charts are plain SVG. Colours are CSS custom properties applied through `style`, so the
// theme toggle restyles every chart without a redraw. Dashboards receive pre-computed
// measures from their pipeline's JSON and only select and draw slices of it.

const SVG_NS = "http://www.w3.org/2000/svg";
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// ---------- formatting ----------
const intFormat = new Intl.NumberFormat("en-US");
export const fmtInt = (v) => intFormat.format(Math.round(v));
export const fmtPct = (v, digits = 1) => `${(v * 100).toFixed(digits)}%`;
export const fmtPts = (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v * 100).toFixed(1)} pts`;

export function fmtCompact(v) {
  const abs = Math.abs(v);
  const trim = (n) => (Number.isInteger(n) ? String(n) : n.toFixed(1));
  if (abs >= 1e12) return `${trim(v / 1e12)}T`;
  if (abs >= 1e9) return `${trim(+(v / 1e9).toFixed(1))}B`;
  if (abs >= 1e6) return `${trim(+(v / 1e6).toFixed(abs >= 1e7 ? 0 : 1))}M`;
  if (abs >= 1e3) return `${Math.round(v / 1e3)}K`;
  return String(v);
}
export const fmtIdr = (v) => `IDR ${fmtCompact(v)}`;
export const monthLabel = (ym) => MONTHS[Number(ym.slice(5, 7)) - 1];
export const monthYearLabel = (ym) => `${monthLabel(ym)} ${ym.slice(0, 4)}`;
export const dateLabel = (iso) => monthYearLabel(iso.slice(0, 7));

// ---------- DOM helpers ----------
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value == null) continue;
    if (key === "class") el.className = value;
    else if (key === "text") el.textContent = value;
    else el.setAttribute(key, value);
  }
  for (const child of children) if (child != null) el.append(child);
  return el;
}

export function s(tag, attrs = {}, style = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  Object.assign(el.style, style);
  return el;
}

export function text(x, y, content, { anchor = "start", cls = "axis-label", baseline = "middle" } = {}) {
  const el = s("text", { x, y, "text-anchor": anchor, "dominant-baseline": baseline, class: cls });
  el.textContent = content;
  return el;
}

// Bar shapes: 4px rounded data end, square at the baseline.
export function columnPath(x, y, w, hgt, r = 4) {
  r = Math.max(0, Math.min(r, hgt, w / 2));
  return `M${x},${y + hgt}V${y + r}A${r},${r} 0 0 1 ${x + r},${y}H${x + w - r}A${r},${r} 0 0 1 ${x + w},${y + r}V${y + hgt}Z`;
}

export function barPath(x, y, w, hgt, r = 4) {
  r = Math.max(0, Math.min(r, w, hgt / 2));
  return `M${x},${y}H${x + w - r}A${r},${r} 0 0 1 ${x + w},${y + r}V${y + hgt - r}A${r},${r} 0 0 1 ${x + w - r},${y + hgt}H${x}Z`;
}

export function niceTicks(min, max, count = 4) {
  const span = max - min || Math.abs(max) || 1;
  const raw = span / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const norm = raw / mag;
  const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
  const ticks = [];
  for (let v = Math.floor(min / step) * step; v < max + step; v += step) {
    ticks.push(Number(v.toFixed(10)));
    if (v >= max) break;
  }
  return ticks;
}

// ---------- tooltip (one per page; values lead, labels follow) ----------
export const tooltip = (() => {
  const el = h("div", { class: "viz-tooltip", role: "status", "aria-live": "polite" });
  el.hidden = true;
  document.body.append(el);
  function place(x, y) {
    const pad = 12;
    const { width, height } = el.getBoundingClientRect();
    let left = x + pad;
    let top = y + pad;
    if (left + width > window.innerWidth - 8) left = x - width - pad;
    if (top + height > window.innerHeight - 8) top = y - height - pad;
    el.style.left = `${Math.max(8, left) + window.scrollX}px`;
    el.style.top = `${Math.max(8, top) + window.scrollY}px`;
  }
  return {
    show(title, rows, x, y) {
      el.replaceChildren(h("p", { class: "viz-tooltip-title", text: title }));
      for (const row of rows) {
        const key = h("span", { class: "viz-key" });
        key.style.background = row.color || "transparent";
        el.append(h("div", { class: "viz-tooltip-row" }, key, h("strong", { text: row.value }), h("span", { text: row.label })));
      }
      el.hidden = false;
      place(x, y);
    },
    showFor(target, title, rows) {
      const box = target.getBoundingClientRect();
      this.show(title, rows, box.right, box.top);
    },
    hide() {
      el.hidden = true;
    },
  };
})();

// Wire hover and keyboard focus on one hit target to the same tooltip content.
export function hoverable(target, mark, content) {
  target.setAttribute("tabindex", "0");
  const on = (event) => {
    mark?.classList.add("is-active");
    const { title, rows } = content();
    if (event.type === "focus") tooltip.showFor(target, title, rows);
    else tooltip.show(title, rows, event.clientX, event.clientY);
  };
  const off = () => {
    mark?.classList.remove("is-active");
    tooltip.hide();
  };
  target.addEventListener("pointermove", on);
  target.addEventListener("focus", on);
  target.addEventListener("pointerleave", off);
  target.addEventListener("blur", off);
}

// ---------- chart frame & axes ----------
export function frame(body, height, margin, label) {
  const width = Math.max(body.clientWidth, 240);
  const svg = s("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "group", "aria-label": label });
  body.replaceChildren(svg);
  return {
    svg,
    width,
    height,
    x: margin.left,
    y: margin.top,
    w: width - margin.left - margin.right,
    h: height - margin.top - margin.bottom,
  };
}

export function yAxis(f, ticks, scale, format) {
  const g = s("g", { class: "axis", "aria-hidden": "true" });
  ticks.forEach((tick, i) => {
    const y = scale(tick);
    g.append(s("line", { x1: f.x, x2: f.x + f.w, y1: y, y2: y, class: i === 0 ? "baseline" : "gridline" }));
    g.append(text(f.x - 8, y, format(tick), { anchor: "end" }));
  });
  f.svg.append(g);
}

export function xLabels(f, labels, position) {
  const g = s("g", { class: "axis", "aria-hidden": "true" });
  const every = Math.ceil(labels.length / Math.max(1, Math.floor(f.w / 44)));
  labels.forEach((label, i) => {
    if (i % every === 0) g.append(text(position(i), f.y + f.h + 16, label, { anchor: "middle" }));
  });
  f.svg.append(g);
}

// ---------- charts ----------
export function stackedColumns(body, { labels, titles, series, label, format = fmtIdr, axisFormat = fmtCompact, height = 260 }) {
  const f = frame(body, height, { top: 10, right: 8, bottom: 28, left: 52 }, label);
  const totals = labels.map((_, i) => series.reduce((sum, se) => sum + (se.values[i] || 0), 0));
  const ticks = niceTicks(0, Math.max(...totals, 1));
  const top = ticks.at(-1);
  const y = (v) => f.y + f.h - (v / top) * f.h;
  yAxis(f, ticks, y, axisFormat);

  const band = f.w / labels.length;
  const barW = Math.min(24, band * 0.62);
  const center = (i) => f.x + band * (i + 0.5);
  labels.forEach((_, i) => {
    const g = s("g", { class: "mark" });
    const parts = series.filter((se) => (se.values[i] || 0) > 0);
    let acc = 0;
    parts.forEach((se, j) => {
      const v = se.values[i];
      const y0 = y(acc);
      const y1 = y(acc + v);
      acc += v;
      const gap = j > 0 ? 2 : 0; // surface gap between stacked segments
      const segH = Math.max(0, y0 - y1 - gap);
      const isTop = j === parts.length - 1;
      g.append(s("path", { d: columnPath(center(i) - barW / 2, y1, barW, segH, isTop ? 4 : 0) }, { fill: se.color }));
    });
    f.svg.append(g);
    const hit = s("rect", { x: center(i) - band / 2, y: f.y, width: band, height: f.h, class: "hit", role: "img" });
    hit.setAttribute("aria-label", `${titles[i]}: ${format(totals[i])}`);
    hoverable(hit, g, () => ({
      title: titles[i],
      rows: [
        ...series.map((se) => ({ value: format(se.values[i] || 0), label: se.label, color: se.color })),
        ...(series.length > 1 ? [{ value: format(totals[i]), label: "Total" }] : []),
      ],
    }));
    f.svg.append(hit);
  });
  xLabels(f, labels, center);
}

export function lineChart(body, { labels, titles, values, color, label, format, seriesLabel = "Coverage", axisFormat = (v) => fmtPct(v, 0), height = 260 }) {
  const f = frame(body, height, { top: 24, right: 56, bottom: 28, left: 52 }, label);
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const pad = Math.max((hi - lo) * 0.25, 0.01);
  const ticks = niceTicks(Math.max(0, lo - pad), hi + pad);
  const y = (v) => f.y + f.h - ((v - ticks[0]) / (ticks.at(-1) - ticks[0])) * f.h;
  const x = (i) => (labels.length === 1 ? f.x + f.w / 2 : f.x + (i * f.w) / (labels.length - 1));
  yAxis(f, ticks, y, axisFormat);

  const points = values.map((v, i) => `${x(i)},${y(v)}`);
  // A filled area reads as "amount from zero", so it is drawn only when the axis starts
  // there. Otherwise the line stands alone and the chart says where its axis starts.
  if (ticks[0] === 0) f.svg.append(s("path", { d: `M${points.join("L")}L${x(values.length - 1)},${f.y + f.h}L${x(0)},${f.y + f.h}Z`, class: "area" }, { fill: color }));
  else f.svg.append(text(f.x, 8, `Axis starts at ${axisFormat(ticks[0])}, not zero`));
  f.svg.append(s("path", { d: `M${points.join("L")}`, class: "line" }, { stroke: color }));

  const last = values.length - 1;
  f.svg.append(s("circle", { cx: x(last), cy: y(values[last]), r: 4, class: "dot" }, { fill: color }));
  f.svg.append(text(x(last) + 10, y(values[last]), format(values[last]), { cls: "value-label" }));

  // Crosshair: a hairline that snaps to the nearest month, with one tooltip.
  const cross = s("line", { y1: f.y, y2: f.y + f.h, class: "crosshair", visibility: "hidden" });
  const hover = s("circle", { r: 4, class: "dot", visibility: "hidden" }, { fill: color });
  const overlay = s("rect", { x: f.x - 8, y: f.y, width: f.w + 16, height: f.h, class: "hit", role: "img", tabindex: 0 });
  overlay.setAttribute("aria-label", `${label}. Use the arrow keys to read each month.`);
  let index = last;
  const show = (i, event) => {
    index = Math.max(0, Math.min(last, i));
    cross.setAttribute("x1", x(index));
    cross.setAttribute("x2", x(index));
    hover.setAttribute("cx", x(index));
    hover.setAttribute("cy", y(values[index]));
    cross.setAttribute("visibility", "visible");
    hover.setAttribute("visibility", "visible");
    const rows = [{ value: format(values[index]), label: seriesLabel, color }];
    if (event) tooltip.show(titles[index], rows, event.clientX, event.clientY);
    else {
      const box = f.svg.getBoundingClientRect();
      tooltip.show(titles[index], rows, box.left + x(index), box.top + y(values[index]));
    }
  };
  const hide = () => {
    cross.setAttribute("visibility", "hidden");
    hover.setAttribute("visibility", "hidden");
    tooltip.hide();
  };
  overlay.addEventListener("pointermove", (event) => {
    const box = f.svg.getBoundingClientRect();
    const px = event.clientX - box.left;
    show(labels.length === 1 ? 0 : Math.round(((px - f.x) / f.w) * last), event);
  });
  overlay.addEventListener("pointerleave", hide);
  overlay.addEventListener("blur", hide);
  overlay.addEventListener("focus", () => show(index));
  overlay.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      show(index + (event.key === "ArrowRight" ? 1 : -1));
    }
  });
  f.svg.append(cross, hover, overlay);
  xLabels(f, labels, x);
}

// Side-by-side columns per category on one shared axis (e.g. this year vs last year).
export function groupedColumns(body, { labels, series, label, format, height = 260 }) {
  const f = frame(body, height, { top: 10, right: 8, bottom: 28, left: 52 }, label);
  const ticks = niceTicks(0, Math.max(...series.flatMap((se) => se.values), 1));
  const top = ticks.at(-1);
  const y = (v) => f.y + f.h - (v / top) * f.h;
  yAxis(f, ticks, y, fmtCompact);

  const band = f.w / labels.length;
  const barW = Math.min(24, (band * 0.7) / series.length - 2);
  const center = (i) => f.x + band * (i + 0.5);
  const groupW = series.length * barW + (series.length - 1) * 2; // 2px surface gap between bars
  labels.forEach((name, i) => {
    const g = s("g", { class: "mark" });
    series.forEach((se, j) => {
      const v = se.values[i] || 0;
      const x0 = center(i) - groupW / 2 + j * (barW + 2);
      g.append(s("path", { d: columnPath(x0, y(v), barW, f.y + f.h - y(v)) }, { fill: se.color }));
    });
    f.svg.append(g);
    const hit = s("rect", { x: center(i) - band / 2, y: f.y, width: band, height: f.h, class: "hit", role: "img" });
    hit.setAttribute("aria-label", `${name}: ${series.map((se) => `${se.label} ${format(se.values[i] || 0)}`).join(", ")}`);
    hoverable(hit, g, () => ({
      title: name,
      rows: series.map((se) => ({ value: format(se.values[i] || 0), label: se.label, color: se.color })),
    }));
    f.svg.append(hit);
  });
  xLabels(f, labels, center);
}

// Ranked horizontal bars, one hue; `highlight` greys out every other bar (emphasis).
export function rankedBars(body, { rows, color, label, highlight, format, detail, labelWidth = 104 }) {
  const rowH = 34;
  const barH = 16;
  const f = frame(body, rows.length * rowH + 6, { top: 4, right: 56, bottom: 2, left: labelWidth }, label);
  const max = niceTicks(0, Math.max(...rows.map((r) => r.value), 0.01)).at(-1);
  f.svg.append(s("line", { x1: f.x, x2: f.x, y1: f.y, y2: f.y + f.h, class: "baseline" }));
  rows.forEach((row, i) => {
    const cy = f.y + i * rowH + rowH / 2;
    const w = (row.value / max) * f.w;
    const muted = highlight && row.label !== highlight;
    const g = s("g", { class: "mark" });
    g.append(s("path", { d: barPath(f.x, cy - barH / 2, Math.max(w, 1), barH) }, { fill: muted ? "var(--deemph)" : color }));
    f.svg.append(g);
    f.svg.append(text(f.x - 10, cy, row.label, { anchor: "end", cls: "category-label" }));
    f.svg.append(text(f.x + w + 6, cy, format(row.value), { cls: "value-label" }));
    const hit = s("rect", { x: 0, y: cy - rowH / 2, width: f.width, height: rowH, class: "hit", role: "img" });
    hit.setAttribute("aria-label", `${row.label}: ${format(row.value)}`);
    hoverable(hit, g, () => ({ title: row.label, rows: detail(row) }));
    f.svg.append(hit);
  });
}

// Horizontal stacked bars on one shared axis (several wholes compared).
export function stackedBars(body, { rows, parts, label, highlight }) {
  const rowH = 36;
  const barH = 20;
  const f = frame(body, rows.length * rowH + 30, { top: 4, right: 12, bottom: 26, left: 150 }, label);
  const totals = rows.map((row) => parts.reduce((sum, p) => sum + (row.values[p.key] || 0), 0));
  const ticks = niceTicks(0, Math.max(...totals, 1), 4);
  const top = ticks.at(-1);
  const x = (v) => f.x + (v / top) * f.w;
  const axis = s("g", { class: "axis", "aria-hidden": "true" });
  ticks.forEach((tick, i) => {
    axis.append(s("line", { x1: x(tick), x2: x(tick), y1: f.y, y2: f.y + f.h, class: i === 0 ? "baseline" : "gridline" }));
    axis.append(text(x(tick), f.y + f.h + 16, fmtInt(tick), { anchor: "middle" }));
  });
  f.svg.append(axis);

  rows.forEach((row, i) => {
    const cy = f.y + i * rowH + rowH / 2;
    const g = s("g", { class: `mark${highlight && row.label !== highlight ? " is-muted" : ""}` });
    const present = parts.filter((p) => (row.values[p.key] || 0) > 0);
    let acc = 0;
    present.forEach((p, j) => {
      const v = row.values[p.key];
      const x0 = x(acc) + (j > 0 ? 2 : 0);
      acc += v;
      const w = Math.max(0, x(acc) - x0);
      const last = j === present.length - 1;
      g.append(s("path", { d: barPath(x0, cy - barH / 2, w, barH, last ? 4 : 0) }, { fill: p.color }));
      const valueText = String(v);
      // Only label a segment when the number fits inside it with padding.
      if (w >= valueText.length * 7 + 12) {
        g.append(text(x0 + 6, cy, valueText, { cls: "inside-label" }));
        g.lastChild.style.fill = p.ink;
      }
    });
    f.svg.append(g);
    f.svg.append(text(f.x - 10, cy, row.label, { anchor: "end", cls: "category-label" }));
    const hit = s("rect", { x: 0, y: cy - rowH / 2, width: f.width, height: rowH, class: "hit", role: "img" });
    hit.setAttribute("aria-label", `${row.label}: ${parts.map((p) => `${row.values[p.key] || 0} ${p.label}`).join(", ")}`);
    hoverable(hit, g, () => ({
      title: row.label,
      rows: parts.map((p) => ({ value: fmtInt(row.values[p.key] || 0), label: p.label, color: p.color })),
    }));
    f.svg.append(hit);
  });
}

// Bubble map on the projected basemap. Hover finds the nearest city within 24px.
export function bubbleMap(body, { basemap, points, colorOf, label, focus }) {
  let view = { x: 0, y: 0, w: basemap.width, h: basemap.height };
  if (focus?.length) {
    const xs = focus.map((p) => p.x);
    const ys = focus.map((p) => p.y);
    const padX = 40;
    const padY = 30;
    view = { x: Math.min(...xs) - padX, y: Math.min(...ys) - padY, w: Math.max(...xs) - Math.min(...xs) + padX * 2, h: Math.max(...ys) - Math.min(...ys) + padY * 2 };
    // Keep a sensible minimum frame and the container's landscape shape.
    const minW = 160;
    if (view.w < minW) {
      view.x -= (minW - view.w) / 2;
      view.w = minW;
    }
    const ratio = basemap.width / basemap.height;
    if (view.w / view.h > ratio * 1.4) {
      const hNew = view.w / (ratio * 1.4);
      view.y -= (hNew - view.h) / 2;
      view.h = hNew;
    } else if (view.w / view.h < ratio) {
      const wNew = view.h * ratio;
      view.x -= (wNew - view.w) / 2;
      view.w = wNew;
    }
  }
  const width = Math.max(body.clientWidth, 240);
  const height = Math.round(Math.min(Math.max((width * view.h) / view.w, 220), 480));
  const svg = s("svg", { width, height, viewBox: `${view.x} ${view.y} ${view.w} ${view.h}`, preserveAspectRatio: "xMidYMid meet", role: "img", "aria-label": label, class: "map" });
  body.replaceChildren(svg);
  const scale = Math.min(width / view.w, height / view.h);

  svg.append(s("path", { d: basemap.neighbours, class: "land-neighbour" }));
  svg.append(s("path", { d: basemap.indonesia, class: "land" }));

  const maxOutlets = Math.max(...points.map((p) => p.outlets_in_market), 1);
  const radiusPx = (p) => (p.outlets_in_market > 0 ? 4 + 13 * Math.sqrt(p.outlets_in_market / maxOutlets) : 4);
  const circles = [...points]
    .sort((a, b) => radiusPx(b) - radiusPx(a))
    .map((p) => {
      const c = s("circle", { cx: p.x, cy: p.y, r: radiusPx(p) / scale, class: "bubble" }, { fill: colorOf(p) });
      c.style.strokeWidth = `${2 / scale}`;
      svg.append(c);
      return { p, c, r: radiusPx(p) };
    });

  let active = null;
  const clear = () => {
    active?.c.classList.remove("is-active");
    active = null;
    tooltip.hide();
  };
  svg.addEventListener("pointermove", (event) => {
    const pt = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    let best = null;
    let bestDist = Infinity;
    for (const item of circles) {
      const d = Math.hypot(item.p.x - pt.x, item.p.y - pt.y) * scale - item.r;
      if (d < bestDist) {
        best = item;
        bestDist = d;
      }
    }
    if (!best || bestDist > 24) return clear();
    if (active !== best) {
      active?.c.classList.remove("is-active");
      best.c.classList.add("is-active");
      active = best;
    }
    const p = best.p;
    tooltip.show(`${p.city}, ${p.province}`, [
      { value: p.status, label: "Status", color: colorOf(p) },
      { value: fmtInt(p.outlets_in_market), label: "Outlets in market" },
      { value: fmtInt(p.transacting_outlets), label: "Outlets buying this year" },
    ], event.clientX, event.clientY);
  });
  svg.addEventListener("pointerleave", clear);
}

export function dataTable(container, { columns, rows, limit }) {
  const table = h("table", { class: "viz-table" });
  const head = h("tr");
  for (const col of columns) head.append(h("th", { scope: "col", class: col.numeric ? "num" : null, text: col.label }));
  table.append(h("thead", {}, head));
  const tbody = h("tbody");
  const render = (count) => {
    tbody.replaceChildren();
    for (const row of rows.slice(0, count)) {
      const tr = h("tr");
      for (const col of columns) {
        const td = h("td", { class: col.numeric ? "num" : null });
        if (col.cell) td.append(col.cell(row));
        else td.textContent = col.format ? col.format(row[col.key]) : row[col.key];
        tr.append(td);
      }
      tbody.append(tr);
    }
  };
  table.append(tbody);
  const wrap = h("div", { class: "table-scroll" }, table);
  container.replaceChildren(wrap);
  if (limit && rows.length > limit) {
    let expanded = false;
    const button = h("button", { type: "button", class: "show-all" });
    const update = () => {
      render(expanded ? rows.length : limit);
      button.textContent = expanded ? "Show fewer" : `Show all ${rows.length}`;
      button.setAttribute("aria-expanded", String(expanded));
    };
    button.addEventListener("click", () => {
      expanded = !expanded;
      update();
    });
    container.append(button);
    update();
  } else {
    render(rows.length);
  }
}

export function meterCell(value) {
  const track = h("span", { class: "meter" });
  const fill = h("span", { class: "meter-fill" });
  fill.style.width = `${Math.min(100, value * 100)}%`;
  track.append(fill);
  return h("span", { class: "meter-cell" }, track, h("span", { text: fmtPct(value) }));
}

export function statusCell(status, color) {
  const dot = h("span", { class: "status-dot" });
  dot.style.background = color;
  return h("span", { class: "status-cell" }, dot, h("span", { text: status }));
}

export function legend(container, items) {
  container.replaceChildren(
    ...items.map((item) => {
      const key = h("span", { class: `legend-key legend-${item.shape || "rect"}` });
      key.style.background = item.color;
      return h("span", { class: "legend-item" }, key, h("span", { text: item.label }));
    }),
  );
}

export function statTiles(container, tiles) {
  container.replaceChildren(
    ...tiles.map((tile) => {
      const label = h("p", { class: "stat-label" });
      if (tile.swatch) {
        const dot = h("span", { class: "status-dot" });
        dot.style.background = tile.swatch;
        label.append(dot);
      }
      label.append(document.createTextNode(tile.label));
      return h(
        "div",
        { class: `stat${tile.hero ? " stat-hero" : ""}` },
        label,
        h("p", { class: "stat-value", text: tile.value }),
        tile.delta ? h("p", { class: `stat-delta ${tile.delta.good ? "is-good" : "is-bad"}`, text: tile.delta.text }) : null,
        tile.note ? h("p", { class: "stat-note", text: tile.note }) : null,
      );
    }),
  );
}

// A chart card owns one view at a time: its chart, legend and table-view twin.
export function chartCard(figure) {
  const body = figure.querySelector(".chart-body");
  const tableEl = figure.querySelector(".chart-table");
  const legendEl = figure.querySelector(".chart-legend");
  const toggle = figure.querySelector(".table-toggle");
  let view = null;
  let drawnWidth = 0;
  const draw = () => {
    if (!view?.draw || body.hidden) return;
    drawnWidth = body.clientWidth;
    view.draw(body);
  };
  new ResizeObserver(() => {
    if (body.clientWidth !== drawnWidth) draw();
  }).observe(body);
  toggle?.addEventListener("click", () => {
    const showTable = toggle.getAttribute("aria-pressed") !== "true";
    toggle.setAttribute("aria-pressed", String(showTable));
    toggle.textContent = showTable ? "Chart" : "Table";
    body.hidden = showTable;
    tableEl.hidden = !showTable;
    draw();
  });
  if (!toggle && tableEl) {
    tableEl.hidden = false; // table-only cards
    body.hidden = true;
  }
  return {
    set(next) {
      view = next;
      legend(legendEl, next.legend || []);
      legendEl.hidden = !next.legend?.length;
      if (next.table) dataTable(tableEl, next.table);
      draw();
    },
  };
}

export function fillSelect(select, options, selected) {
  select.replaceChildren(...options.map(([value, label]) => h("option", { value, text: label })));
  select.value = selected;
}
