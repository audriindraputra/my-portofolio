// Coffee chat NLP demo. Replays a customer chat with the fine-tuned model's real outputs,
// then lets the reader browse every held-out test message. Nothing is inferred here: the
// site is static, so ml/coffee-chat ran the model and stored its answers in the data module.
import { CHAT, SUMMARY, TEST } from "./coffee-chat-data.js";

const INTENTS = {
  greeting: ["Greeting", "sapaan"],
  order: ["Order", "memesan"],
  question: ["Question", "bertanya"],
  complaint: ["Complaint", "keluhan"],
  thanks: ["Thanks", "terima kasih"],
};
const ENTITIES = { PRODUCT: "product", QTY: "quantity", VARIANT: "variant", TIME: "time" };

// English meaning of each replayed message, for readers who do not read Indonesian.
const GLOSS = {
  "halo kak, selamat pagi": "Hi there, good morning",
  "bolehkah saya memesan?": "May I place an order?",
  "mau 2 gelas kopi aren less sugar ya, diambil jam 3": "Two glasses of palm-sugar coffee, less sugar, picked up at 3",
  "kalau ukuran besar nambah berapa": "How much extra for a large size?",
  "kak tolong cold brew 1 sama pisang goreng 2 porsi": "One cold brew and two portions of fried banana, please",
  "affogato harganya berapa kak?": "How much is the affogato?",
  "kok es kopi susunya kemanisan banget": "Why is my iced milk coffee so sweet?",
  "makasih banyak kak 🙏": "Thank you so much",
};

// Below this confidence the app hands the message to a person (set in ml/coffee-chat).
const REVIEW = SUMMARY.review;
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const pct = (x) => `${Math.round(x * 100)}%`;

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === false || v == null) continue;
    if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

const intentChip = (intent, extra = "") =>
  h("span", { class: `intent-chip ${extra}`.trim(), "data-intent": intent }, INTENTS[intent][0], h("span", { class: "intent-gloss" }, ` · ${INTENTS[intent][1]}`));

// The message with each entity wrapped in a labelled mark (colour plus a text tag).
function marked(rec, entities = rec.entities) {
  const out = h("span", { class: "msg-text" });
  let pos = 0;
  for (const ent of [...entities].sort((a, b) => a.start - b.start)) {
    out.append(rec.text.slice(pos, ent.start));
    const isNew = ent.label === "PRODUCT" && rec.newItems.some((n) => ent.start < n.end && n.start < ent.end);
    out.append(
      h("mark", { class: ent.score < REVIEW.threshold ? "ent is-unsure" : "ent", "data-label": ent.label },
        rec.text.slice(ent.start, ent.end),
        h("span", { class: "ent-tag" }, ENTITIES[ent.label] + (isNew ? " · new" : ""))),
    );
    pos = ent.end;
  }
  out.append(rec.text.slice(pos));
  return out;
}

// ---------- the inspector: everything the model returned for one message ----------
function inspect(panel, rec, { withGold = false } = {}) {
  const probs = Object.entries(rec.probs).sort((a, b) => b[1] - a[1]);
  const bars = h("ul", { class: "prob-bars", "aria-label": "Intent probabilities" });
  for (const [intent, p] of probs) {
    const fill = h("span", { class: "prob-fill", "data-intent": intent });
    fill.style.width = pct(p);
    bars.append(h("li", {}, h("span", { class: "prob-name" }, INTENTS[intent][0]), h("span", { class: "prob-track" }, fill), h("span", { class: "prob-value" }, pct(p))));
  }

  const ents = rec.entities.length
    ? h("table", { class: "ent-table" },
        h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Entity"), h("th", { scope: "col" }, "Text"), h("th", { scope: "col", class: "num" }, "Sure"))),
        h("tbody", {}, rec.entities.map((e) =>
          h("tr", {}, h("td", {}, h("span", { class: "ent-swatch", "data-label": e.label }), ENTITIES[e.label]), h("td", {}, e.text), h("td", { class: e.score < REVIEW.threshold ? "num is-low" : "num" }, pct(e.score))))))
    : h("p", { class: "muted" }, "No entities: nothing in this message needs extracting.");

  const parts = [
    h("p", { class: "dsl-label" }, "Model output"),
    h("p", { class: "inspect-msg" }, marked(rec)),
    GLOSS[rec.text] ? h("p", { class: "inspect-gloss muted" }, `“${GLOSS[rec.text]}”`) : null,
    h("div", { class: "inspect-intent" }, intentChip(rec.intent, "is-large"), h("span", { class: "muted" }, `${pct(rec.confidence)} sure`)),
    bars,
    reviewBox(rec),
    withGold ? goldCheck(rec) : null,
    h("p", { class: "dsl-label" }, "Entities"),
    ents,
    h("p", { class: "dsl-label" }, "Structured record"),
    h("pre", {}, h("code", {}, JSON.stringify(rec.record, null, 2))),
  ];
  panel.replaceChildren(...parts.filter(Boolean));
}

// Would an app act on this message alone, or hand it to a person?
function reviewBox(rec) {
  if (!rec.review.length) {
    return h("p", { class: "review-flag is-auto" }, h("strong", {}, "✓ Safe to automate. "), `The intent and every entity are at least ${pct(REVIEW.threshold)} sure.`);
  }
  return h("div", { class: "review-flag is-flagged" },
    h("p", {}, h("strong", {}, "⚑ Send to a person. "), `Something is under ${pct(REVIEW.threshold)} sure, so the app should not act on it alone:`),
    h("ul", {}, rec.review.map((reason) => h("li", {}, reason))));
}

const reviewTag = () => h("span", { class: "review-tag" }, "⚑ check");

// What the hand-written label says, and where the model differs from it.
function goldCheck(rec) {
  const key = (e) => `${e.start}:${e.end}:${e.label}`;
  const predicted = new Set(rec.entities.map(key));
  const expected = new Set(rec.gold.entities.map(key));
  const missed = rec.gold.entities.filter((e) => !predicted.has(key(e)));
  const extra = rec.entities.filter((e) => !expected.has(key(e)));
  const quote = (e) => `“${rec.text.slice(e.start, e.end)}” (${ENTITIES[e.label]})`;
  return h("div", { class: `gold-check ${rec.intentCorrect && rec.entitiesCorrect ? "is-right" : "is-wrong"}` },
    h("p", {}, h("strong", {}, "Expected: "), intentChip(rec.gold.intent), rec.intentCorrect ? " ✓ intent right" : " ✗ intent wrong"),
    rec.gold.entities.length ? h("p", {}, h("strong", {}, "Expected entities: "), marked(rec, rec.gold.entities)) : null,
    missed.length ? h("p", {}, "Missed: ", missed.map(quote).join(", ")) : null,
    extra.length ? h("p", {}, "Not in the label: ", extra.map(quote).join(", ")) : null,
    rec.entitiesCorrect && rec.gold.entities.length ? h("p", {}, "✓ every entity right") : null,
  );
}

// ---------- the chat replay ----------
function initChat() {
  const root = document.querySelector("[data-chat-demo]");
  if (!root) return;
  const log = root.querySelector("[data-chat-log]");
  const panel = root.querySelector("[data-inspector=chat]");
  const playBtn = root.querySelector("[data-play]");
  const replayBtn = root.querySelector("[data-replay]");
  let run = 0;
  let paused = false;
  let resume = null;
  let done = false;

  function select(li, rec) {
    for (const other of log.querySelectorAll(".bubble")) other.setAttribute("aria-pressed", "false");
    li.querySelector(".bubble").setAttribute("aria-pressed", "true");
    inspect(panel, rec);
  }

  function bubble(rec, state) {
    const btn = h("button", { type: "button", class: "bubble", "aria-pressed": "false" });
    const li = h("li", { class: "chat-msg" }, btn);
    if (state === "typing") {
      btn.disabled = true;
      btn.append(h("span", { class: "typing", "aria-label": "Customer is typing" }, h("span"), h("span"), h("span")));
      return li;
    }
    btn.append(state === "read" ? marked(rec) : rec.text);
    if (state === "read") {
      const tags = h("p", { class: "msg-result" }, intentChip(rec.intent), h("span", { class: "muted" }, pct(rec.confidence)));
      if (rec.newItems.length) tags.append(h("span", { class: "new-tag" }, "new menu item"));
      if (rec.review.length) tags.append(reviewTag());
      li.append(tags);
      btn.addEventListener("click", () => {
        select(li, rec);
        if (!done && !paused) togglePause();
      });
    } else {
      btn.disabled = true;
      li.append(h("p", { class: "msg-result muted" }, "reading…"));
    }
    return li;
  }

  // Wait, unless a replay started meanwhile; while paused, wait for the reader to resume.
  async function hold(ms, token) {
    await new Promise((r) => setTimeout(r, ms));
    while (paused && token === run) await new Promise((r) => (resume = r));
    return token === run;
  }

  function setPlayButton() {
    playBtn.textContent = done ? "Play" : paused ? "Play" : "Pause";
    playBtn.setAttribute("aria-pressed", String(paused));
    playBtn.disabled = done;
  }

  function togglePause() {
    paused = !paused;
    if (!paused && resume) {
      resume();
      resume = null;
    }
    setPlayButton();
  }

  async function play() {
    const token = ++run;
    paused = false;
    done = false;
    if (resume) resume();
    log.replaceChildren();
    setPlayButton();
    if (reduced) {
      for (const rec of CHAT) log.append(bubble(rec, "read"));
      select(log.children[2], CHAT[2]);
      done = true;
      setPlayButton();
      return;
    }
    for (const rec of CHAT) {
      let li = bubble(rec, "typing");
      log.append(li);
      // Scroll the chat itself, never the page, so the reader keeps their place.
      log.scrollTop = log.scrollHeight;
      if (!(await hold(900, token))) return;
      const sent = bubble(rec, "sent");
      li.replaceWith(sent);
      if (!(await hold(500, token))) return;
      li = bubble(rec, "read");
      sent.replaceWith(li);
      select(li, rec);
      log.scrollTop = log.scrollHeight;
      if (!(await hold(2600, token))) return;
    }
    done = true;
    setPlayButton();
  }

  playBtn.addEventListener("click", togglePause);
  replayBtn.addEventListener("click", play);
  root.hidden = false;
  if (reduced) playBtn.hidden = true;

  // Start when the chat scrolls into view, so the reader sees it from the first message.
  const io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) {
      io.disconnect();
      play();
    }
  }, { threshold: 0.35 });
  io.observe(root);
}

// ---------- scores ----------
function initScores() {
  const row = document.querySelector("[data-scores]");
  if (!row) return;
  const stat = (label, value, note, hero = false) =>
    h("div", { class: `stat${hero ? " stat-hero" : ""}` }, h("p", { class: "stat-label" }, label), h("p", { class: "stat-value" }, value), h("p", { class: "stat-note" }, note));
  row.replaceChildren(
    stat("Intent accuracy", pct(SUMMARY.intentAccuracy), `of ${SUMMARY.testMessages} held-out messages`, true),
    stat("Entity F1 score", pct(SUMMARY.entityF1), "exact words and label must match"),
    stat("New menu items found", pct(SUMMARY.unseenProductRecall), `${SUMMARY.unseenProductSpans} mentions of items never seen in training`),
    stat("Fully correct", `${SUMMARY.fullyCorrect} / ${SUMMARY.testMessages}`, "intent and every entity right"),
  );
  row.hidden = false;
  for (const el of document.querySelectorAll("[data-test-count]")) el.textContent = `${SUMMARY.testMessages} hand-written`;
}

// ---------- the test-set browser ----------
function initBrowser() {
  const root = document.querySelector("[data-test-browser]");
  if (!root) return;
  const list = root.querySelector("[data-test-list]");
  const panel = root.querySelector("[data-inspector=test]");
  const filterRow = root.querySelector("[data-intent-filter]");
  const onlyMisses = root.querySelector("[data-only-misses]");
  const onlyNew = root.querySelector("[data-only-new]");
  const onlyReview = root.querySelector("[data-only-review]");
  const summary = root.querySelector("[data-test-summary]");
  const clearCell = h("button", { type: "button", class: "clear-cell", hidden: true }, "Show all");
  summary.after(clearCell);
  let intent = "all";
  let cell = null; // { gold, pred } when a confusion-matrix cell is selected

  const isRight = (r) => r.intentCorrect && r.entitiesCorrect;
  const options = [["all", "All", TEST.length], ...Object.keys(INTENTS).map((k) => [k, INTENTS[k][0], TEST.filter((r) => r.gold.intent === k).length])];
  for (const [key, label, count] of options) {
    const btn = h("button", { type: "button", "aria-pressed": String(key === intent) }, `${label} `, h("span", { class: "count" }, count));
    btn.addEventListener("click", () => {
      intent = key;
      cell = null;
      for (const b of filterRow.children) b.setAttribute("aria-pressed", String(b === btn));
      render();
    });
    filterRow.append(btn);
  }

  function render() {
    const rows = TEST.filter((r) =>
      cell
        ? r.gold.intent === cell.gold && r.intent === cell.pred
        : (intent === "all" || r.gold.intent === intent) && (!onlyMisses.checked || !isRight(r)) && (!onlyNew.checked || r.newItems.length) && (!onlyReview.checked || r.review.length));
    const wrong = rows.filter((r) => !isRight(r)).length;
    const counts = `${rows.length} message${rows.length === 1 ? "" : "s"} · ${rows.length - wrong} fully correct · ${wrong} with a mistake`;
    summary.textContent = cell ? `${INTENTS[cell.gold][0]} read as ${INTENTS[cell.pred][0].toLowerCase()}: ${counts}` : counts;
    clearCell.hidden = !cell;
    for (const b of document.querySelectorAll("[data-cell]")) b.setAttribute("aria-pressed", String(!!cell && b.dataset.cell === `${cell.gold}:${cell.pred}`));
    list.replaceChildren(
      ...rows.map((rec) => {
        const btn = h("button", { type: "button", class: "test-item", "aria-pressed": "false" },
          h("span", { class: `verdict ${isRight(rec) ? "is-right" : "is-wrong"}`, "aria-label": isRight(rec) ? "correct" : "has a mistake" }, isRight(rec) ? "✓" : "✗"),
          marked(rec),
          h("span", { class: "item-tags" }, intentChip(rec.intent), rec.review.length ? reviewTag() : null));
        btn.addEventListener("click", () => {
          for (const b of list.querySelectorAll(".test-item")) b.setAttribute("aria-pressed", "false");
          btn.setAttribute("aria-pressed", "true");
          inspect(panel, rec, { withGold: true });
        });
        return h("li", {}, btn);
      }),
    );
    if (rows.length) list.querySelector(".test-item").click();
    else panel.replaceChildren(h("p", { class: "muted" }, "No messages match these filters."));
  }

  function reset() {
    cell = null;
    intent = "all";
    for (const b of filterRow.children) b.setAttribute("aria-pressed", String(b === filterRow.firstChild));
    for (const box of [onlyMisses, onlyNew, onlyReview]) box.checked = false;
  }
  for (const box of [onlyMisses, onlyNew, onlyReview]) {
    box.addEventListener("change", () => {
      cell = null;
      render();
    });
  }
  clearCell.addEventListener("click", () => {
    reset();
    render();
  });
  root.hidden = false;
  render();

  return {
    showCell(gold, pred) {
      reset();
      cell = { gold, pred };
      render();
    },
    showFlagged() {
      reset();
      onlyReview.checked = true;
      render();
    },
  };
}

// ---------- which intents get confused, and the human-review safety net ----------
function initQuality(browser) {
  const root = document.querySelector("[data-quality]");
  if (!root || !browser) return;
  const names = Object.keys(INTENTS);
  const table = root.querySelector("[data-confusion-table]");
  // Narrow screens show short column labels; screen readers always get the full name.
  const SHORT = { greeting: "Greet", order: "Order", question: "Ask", complaint: "Compl.", thanks: "Thanks" };
  const label = (n) => [h("span", { class: "label-long" }, INTENTS[n][0]), h("span", { class: "label-short", "aria-hidden": "true" }, SHORT[n])];
  const head = h("tr", {}, h("th", { scope: "col", class: "corner" }, h("span", { class: "label-long" }, "Right ↓ · Model →")), names.map((n) => h("th", { scope: "col" }, label(n))));
  const body = names.map((gold) =>
    h("tr", {}, h("th", { scope: "row" }, INTENTS[gold][0]),
      names.map((pred) => {
        const n = SUMMARY.confusion[gold][pred];
        if (gold === pred) return h("td", { class: "is-diag" }, n);
        if (!n) return h("td", { class: "is-zero" }, "0");
        const btn = h("button", { type: "button", "data-cell": `${gold}:${pred}`, "aria-pressed": "false", title: `${n} ${INTENTS[gold][0].toLowerCase()} message${n === 1 ? "" : "s"} read as ${INTENTS[pred][0].toLowerCase()}` }, n);
        btn.addEventListener("click", () => browser.showCell(gold, pred));
        return h("td", { class: "is-miss" }, btn);
      })));
  table.replaceChildren(h("thead", {}, head), h("tbody", {}, body));

  const r = REVIEW;
  const share = (a, b) => `${Math.round((a / b) * 100)}%`;
  const showBtn = h("button", { type: "button", class: "review-show" }, `Show the ${r.flagged} flagged messages`);
  showBtn.addEventListener("click", () => browser.showFlagged());
  root.querySelector("[data-review-card]").replaceChildren(
    h("p", { class: "dsl-label" }, "Safety net: unsure means ask a person"),
    h("p", {}, `When the intent or any entity is under ${pct(r.threshold)} sure, the app hands the message to a person instead of acting on it.`),
    h("dl", { class: "review-figures" },
      h("div", {}, h("dt", {}, "Flagged for a person"), h("dd", {}, `${r.flagged} of ${SUMMARY.testMessages}`)),
      h("div", {}, h("dt", {}, "Mistakes caught"), h("dd", {}, `${r.wrongFlagged} of ${r.wrong}`)),
      h("div", {}, h("dt", {}, "Correct when automated"), h("dd", {}, share(r.autoCorrect, r.autoMessages), h("span", { class: "muted" }, ` vs ${share(SUMMARY.fullyCorrect, SUMMARY.testMessages)} with no review`)))),
    h("p", { class: "muted review-note" }, `${r.rightFlagged} flagged message${r.rightFlagged === 1 ? " was" : "s were"} right anyway: the price of playing safe. The rest of the mistakes were confidently wrong, which is why a test set like this one matters.`),
    showBtn,
  );
  root.hidden = false;
}

initChat();
initScores();
initQuality(initBrowser());
