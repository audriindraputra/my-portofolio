// The review-search explainer: scenario tabs over the sync diagram, and a search playground
// that shows the Query DSL behind every search. Ranking is a simplified stand-in for
// Elasticsearch's scoring, written to show the logic, not to reproduce BM25.
import { initScenarios } from "./scenarios.js";
import { MERCHANTS, OUTLETS, PROMOS, REVIEWS, USERS } from "./review-search-data.js";

// ---------- the "indices" ----------
const outletsOf = (m) => OUTLETS.filter((o) => o.merchant_id === m.id);
const INDICES = {
  merchants: {
    label: "Merchants",
    docs: MERCHANTS.map((m) => ({ ...m, outlets: outletsOf(m).length, popularity: outletsOf(m).reduce((a, o) => a + o.reviews, 0), rating: Math.max(...outletsOf(m).map((o) => o.rating)) })),
    fields: { name: 3, cuisine: 1, dishes: 1 },
  },
  outlets: { label: "Outlets", docs: OUTLETS.map((o) => ({ ...o, popularity: o.reviews })), fields: { name: 3, merchant: 2, area: 1, dishes: 1, cuisine: 1 } },
  reviews: { label: "Reviews", docs: REVIEWS.map((r) => ({ ...r, popularity: r.likes })), fields: { dish: 3, outlet: 2, merchant: 2, caption: 1 } },
  users: { label: "Users", docs: USERS.map((u) => ({ ...u, popularity: u.followers })), fields: { username: 3, name: 2, bio: 0.5 } },
  promos: { label: "Promos & vouchers", docs: PROMOS.map((p) => ({ ...p, popularity: p.claimed, date: p.until })), fields: { title: 2, kind: 2, merchant: 2, code: 3 } },
};
const INDEX_NAMES = Object.keys(INDICES);

// Search-time synonyms, as a synonym token filter would apply them.
const SYNONYMS = { nasgor: "nasi goreng", migor: "mie goreng", kopsu: "kopi susu", geprek: "ayam geprek" };

const tokenize = (text) => String(text).toLowerCase().match(/[a-z0-9]+/g) || [];

// Edits allowed for a term, the way fuzziness: AUTO decides.
const allowedEdits = (term) => (term.length <= 2 ? 0 : term.length <= 5 ? 1 : 2);

function editDistance(a, b, limit) {
  if (Math.abs(a.length - b.length) > limit) return limit + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    prev = row;
  }
  return prev[b.length];
}

// How well one query term matches one document word: exact beats prefix beats fuzzy.
function termMatch(term, word, { isLast, fuzzy }) {
  if (word === term) return { weight: 1, kind: "exact" };
  if (isLast && term.length >= 2 && word.startsWith(term)) return { weight: 0.7, kind: "prefix" };
  const edits = allowedEdits(term);
  if (fuzzy && edits && term[0] === word[0] && editDistance(term, word, edits) <= edits) return { weight: 0.5, kind: "fuzzy" };
  return null;
}

function analyzeQuery(raw) {
  const expanded = [];
  const synonymsUsed = [];
  for (const token of tokenize(raw)) {
    if (SYNONYMS[token]) {
      synonymsUsed.push([token, SYNONYMS[token]]);
      expanded.push(...tokenize(SYNONYMS[token]));
    } else expanded.push(token);
  }
  return { terms: [...new Set(expanded)], synonymsUsed };
}

// Every term must match some field (operator: and); the score adds each term's best field.
function search(terms, { fuzzy }) {
  const hits = [];
  const corrections = new Map();
  for (const [index, def] of Object.entries(INDICES)) {
    for (const doc of def.docs) {
      const matched = new Set();
      let score = 0;
      let ok = true;
      terms.forEach((term, i) => {
        let best = null;
        for (const [field, boost] of Object.entries(def.fields)) {
          for (const word of tokenize(doc[field] ?? "")) {
            const m = termMatch(term, word, { isLast: i === terms.length - 1, fuzzy });
            if (m && (!best || m.weight * boost > best.value)) best = { value: m.weight * boost, word, kind: m.kind };
          }
        }
        if (!best) ok = false;
        else {
          score += best.value;
          matched.add(best.word);
          if (best.kind === "fuzzy") corrections.set(term, best.word);
        }
      });
      if (ok) hits.push({ index, doc, score, matched });
    }
  }
  return { hits, corrections };
}

const SORTS = {
  relevance: { label: "Most relevant", dsl: ["_score"], by: (a, b) => b.score - a.score },
  popular: { label: "Most popular", dsl: [{ popularity: "desc" }, "_score"], by: (a, b) => b.doc.popularity - a.doc.popularity || b.score - a.score },
  rating: { label: "Highest rated", dsl: [{ rating: { order: "desc", missing: "_last" } }, "_score"], by: (a, b) => (b.doc.rating ?? -1) - (a.doc.rating ?? -1) || b.score - a.score },
  newest: { label: "Newest", dsl: [{ date: { order: "desc", missing: "_last" } }, "_score"], by: (a, b) => String(b.doc.date ?? "").localeCompare(String(a.doc.date ?? "")) || b.score - a.score },
};

// The request a client would send for the current controls.
function buildRequest(raw, { scope, fuzzy, sort, synonymsUsed }) {
  // The query always spans every index so the per-tab counts stay right; the post filter
  // alone narrows the hits to the chosen tab.
  const fields = [...new Set(INDEX_NAMES.flatMap((name) => Object.entries(INDICES[name].fields).map(([f, b]) => (b === 1 ? f : `${f}^${b}`))))];
  const query = raw.trim()
    ? {
        bool: {
          must: [
            {
              multi_match: {
                query: raw.trim(),
                type: "bool_prefix",
                fields,
                operator: "and",
                ...(fuzzy ? { fuzziness: "AUTO", prefix_length: 1 } : {}),
                ...(synonymsUsed.length ? { analyzer: "food_synonyms" } : {}),
              },
            },
          ],
          filter: [{ term: { is_active: true } }],
        },
      }
    : { bool: { must: [{ match_all: {} }], filter: [{ term: { is_active: true } }] } };
  const body = {
    query,
    ...(scope === "all" ? {} : { post_filter: { terms: { _index: [scope] } } }),
    sort: SORTS[sort].dsl,
    aggs: { by_type: { terms: { field: "_index" } } },
    highlight: { fields: { "*": {} } },
    size: 20,
  };
  return `GET /${INDEX_NAMES.join(",")}/_search\n${JSON.stringify(body, null, 2)}`;
}

// ---------- rendering ----------
function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") el.className = v;
    else if (k === "style") for (const [name, value] of Object.entries(v)) el.style.setProperty(name, value);
    else el.setAttribute(k, v);
  }
  for (const child of children) if (child != null) el.append(child);
  return el;
}

// Text with the words that matched the query marked, built as nodes (never as HTML).
function marked(text, words) {
  const span = h("span");
  for (const part of String(text).split(/([A-Za-z0-9]+)/)) {
    span.append(words.has(part.toLowerCase()) ? h("mark", {}, part) : part);
  }
  return span;
}

const fmt = new Intl.NumberFormat("en-US");
const compact = (v) => (v >= 1000 ? `${(v / 1000).toFixed(v >= 10000 ? 0 : 1)}k` : String(v));
const stars = (r) => `★ ${r.toFixed(1)}`;

const CARDS = {
  reviews: (d, w) =>
    h("article", { class: "hit hit-post" },
      h("div", { class: "post-photo", style: { "--hue": d.hue }, "aria-hidden": "true" }, d.emoji),
      h("div", { class: "hit-body" },
        h("p", { class: "hit-title" }, marked(d.dish, w)),
        h("p", { class: "hit-meta" }, marked(`@${d.username} at ${d.outlet}`, w)),
        h("p", { class: "hit-caption" }, marked(d.caption, w)),
        h("p", { class: "hit-stats" }, `${"★".repeat(d.rating)} · ♥ ${fmt.format(d.likes)} · ${d.date}`))),
  outlets: (d, w) =>
    h("article", { class: "hit" },
      h("p", { class: "hit-type" }, "📍 Outlet"),
      h("p", { class: "hit-title" }, marked(d.name, w)),
      h("p", { class: "hit-meta" }, marked(`${d.cuisine} · ${d.dishes}`, w)),
      h("p", { class: "hit-stats" }, `${stars(d.rating)} · ${fmt.format(d.reviews)} reviews`)),
  merchants: (d, w) =>
    h("article", { class: "hit" },
      h("p", { class: "hit-type" }, "🏪 Merchant"),
      h("p", { class: "hit-title" }, marked(d.name, w)),
      h("p", { class: "hit-meta" }, marked(`${d.cuisine} · ${d.dishes}`, w)),
      h("p", { class: "hit-stats" }, `${d.outlets} outlet${d.outlets > 1 ? "s" : ""} · ${fmt.format(d.popularity)} reviews`)),
  users: (d, w) =>
    h("article", { class: "hit" },
      h("p", { class: "hit-type" }, "👤 User"),
      h("p", { class: "hit-title" }, marked(`@${d.username}`, w)),
      h("p", { class: "hit-meta" }, marked(`${d.name} · ${d.bio}`, w)),
      h("p", { class: "hit-stats" }, `${compact(d.followers)} followers`)),
  promos: (d, w) =>
    h("article", { class: "hit" },
      h("p", { class: "hit-type" }, d.kind === "Voucher" ? "🎟️ Voucher" : "🏷️ Promo"),
      h("p", { class: "hit-title" }, marked(d.title, w)),
      h("p", { class: "hit-meta" }, marked(`${d.merchant}${d.code ? ` · code ${d.code}` : ""}`, w)),
      h("p", { class: "hit-stats" }, `Until ${d.until} · ${fmt.format(d.claimed)} claimed`)),
};

function initPlayground(root) {
  const input = root.querySelector("[data-query]");
  const fuzzy = root.querySelector("[data-fuzzy]");
  const sort = root.querySelector("[data-sort]");
  const scopes = root.querySelector("[data-scopes]");
  const results = root.querySelector("[data-results]");
  const summary = root.querySelector("[data-summary]");
  const dsl = root.querySelector("[data-dsl]");
  let scope = "all";

  sort.replaceChildren(...Object.entries(SORTS).map(([key, s]) => h("option", { value: key }, s.label)));

  function render() {
    const raw = input.value;
    const { terms, synonymsUsed } = analyzeQuery(raw);
    const { hits, corrections } = terms.length
      ? search(terms, { fuzzy: fuzzy.checked })
      : { hits: INDEX_NAMES.flatMap((index) => INDICES[index].docs.map((doc) => ({ index, doc, score: 1, matched: new Set() }))), corrections: new Map() };

    // Counts per index come from an aggregation, so every tab shows its count whatever the scope.
    const counts = Object.fromEntries(INDEX_NAMES.map((n) => [n, hits.filter((x) => x.index === n).length]));
    scopes.replaceChildren(
      ...[["all", "All", hits.length], ...INDEX_NAMES.map((n) => [n, INDICES[n].label, counts[n]])].map(([key, label, n]) => {
        const button = h("button", { type: "button", "aria-pressed": String(scope === key) }, `${label} `, h("span", { class: "count" }, String(n)));
        button.addEventListener("click", () => {
          scope = key;
          render();
        });
        return button;
      }),
    );

    const shown = hits.filter((x) => scope === "all" || x.index === scope).sort(SORTS[terms.length ? sort.value : sort.value === "relevance" ? "popular" : sort.value].by).slice(0, 20);
    results.replaceChildren(...shown.map((x) => CARDS[x.index](x.doc, x.matched)));
    if (!shown.length) results.append(h("p", { class: "muted no-hits" }, fuzzy.checked ? "No matches. Try one of the examples above." : "No matches. Turn typo tolerance on and try again."));

    const notes = [`${shown.length} of ${hits.length} result${hits.length === 1 ? "" : "s"}`];
    if (!terms.length) notes.push("no query: everything, most popular first");
    for (const [from, to] of synonymsUsed) notes.push(`synonym: “${from}” → “${to}”`);
    for (const [from, to] of corrections) notes.push(`typo: “${from}” matched “${to}”`);
    summary.textContent = notes.join(" · ");

    dsl.textContent = buildRequest(raw, { scope, fuzzy: fuzzy.checked, sort: sort.value, synonymsUsed });
  }

  let timer;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(render, 120);
  });
  fuzzy.addEventListener("change", render);
  sort.addEventListener("change", render);
  for (const chip of root.querySelectorAll("[data-example]")) {
    chip.addEventListener("click", () => {
      input.value = chip.dataset.example;
      render();
      input.focus();
    });
  }
  root.querySelector("form").addEventListener("submit", (event) => {
    event.preventDefault();
    render();
  });
  root.hidden = false;
  render();
}

document.querySelectorAll("[data-scenarios]").forEach((root) => initScenarios(root));
document.querySelectorAll("[data-playground]").forEach(initPlayground);
