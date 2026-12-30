// Spreadsheet-triggered workflow demo. A mock sheet, a mock Apps Script button and a mock
// Airflow run, all in the browser, so readers can see what the operations team sees.

// Codes already live in the app database, so a new row may not reuse them.
const EXISTING_CODES = new Set(["NEWUSER25", "FLASH30"]);

const START_ROWS = [
  { code: "NEWUSER25", title: "New user 25% off", discount: "25%", start: "2026-12-01", end: "2026-12-31", quota: 5000, status: "done", message: "Published 18 Nov" },
  { code: "PAYDAY50", title: "Payday Rp50.000 off", discount: "Rp50.000", start: "2026-11-25", end: "2026-11-30", quota: 2000, status: "to do", message: "" },
  { code: "WEEKEND10", title: "Weekend 10% off", discount: "10%", start: "2026-12-10", end: "2026-12-05", quota: 3000, status: "", message: "" },
  { code: "FLASH30", title: "Flash sale 30% off", discount: "30%", start: "2026-12-12", end: "2026-12-12", quota: 800, status: "", message: "" },
  { code: "NGOPI15", title: "Coffee Rp15.000 off", discount: "Rp15.000", start: "2026-11-28", end: "2026-12-28", quota: 1500, status: "", message: "" },
];

const TASKS = [
  ["read_todo_rows", "Read the rows marked to do"],
  ["validate_rows", "Check fields, dates and codes"],
  ["insert_vouchers", "Insert the valid vouchers"],
  ["write_back_status", "Write done or failed back to each row"],
];
const STATUSES = ["", "to do", "running", "done", "failed"];
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, reduced ? 0 : ms));

// The checks validate_rows runs on each row; the first failure is the row's message.
function problems(row, codesInRun) {
  if (!row.code || !row.title || !row.discount || !row.start || !row.end) return "a required field is empty";
  if (row.end < row.start) return "end date is before start date";
  if (EXISTING_CODES.has(row.code)) return `code ${row.code} already exists`;
  if (codesInRun.get(row.code) > 1) return `code ${row.code} appears twice in this run`;
  if (!(row.quota > 0)) return "quota must be above zero";
  return null;
}

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") el.className = v;
    else el.setAttribute(k, v);
  }
  for (const child of children) if (child != null) el.append(child);
  return el;
}

function init(root) {
  const tbody = root.querySelector("[data-rows]");
  const tasksEl = root.querySelector("[data-tasks]");
  const logEl = root.querySelector("[data-log]");
  const run = root.querySelector("[data-run]");
  let rows;
  let runs = 0;

  const log = (who, text, code) => {
    logEl.append(h("li", {}, h("span", { class: "log-who" }, who), " ", text, code ? h("code", { class: "log-code" }, code) : null));
    logEl.scrollTop = logEl.scrollHeight;
  };

  function setTask(name, state) {
    tasksEl.querySelector(`[data-task="${name}"]`).dataset.state = state;
  }

  function renderTasks() {
    tasksEl.replaceChildren(...TASKS.map(([name, label]) => h("li", { "data-task": name, "data-state": "idle" }, h("code", {}, name), h("span", { class: "task-label" }, label))));
  }

  function renderRows() {
    tbody.replaceChildren(
      ...rows.map((row, i) => {
        const select = h("select", { "aria-label": `Job status for ${row.code}` }, ...STATUSES.map((s) => h("option", { value: s }, s || "—")));
        select.value = row.status;
        // A person can only queue a row or clear it; the job sets the other statuses.
        for (const option of select.options) option.disabled = option.value !== "" && option.value !== "to do";
        // A running row is locked until the job has finished with it.
        select.disabled = row.status === "running";
        select.addEventListener("change", () => {
          row.status = select.value;
          row.message = "";
          renderRows();
        });
        return h(
          "tr",
          { "data-status": row.status || "none" },
          h("th", { scope: "row", class: "rownum" }, String(i + 2)),
          h("td", { class: "mono" }, row.code),
          h("td", {}, row.title),
          h("td", {}, row.discount),
          h("td", { class: "mono" }, row.start),
          h("td", { class: "mono" }, row.end),
          h("td", { class: "num" }, String(row.quota)),
          h("td", { class: "status-cell" }, select),
          h("td", { class: "message" }, row.message),
        );
      }),
    );
  }

  async function runJobs() {
    const todo = rows.map((row, i) => ({ row, line: i + 2 })).filter((x) => x.row.status === "to do");
    if (!todo.length) {
      log("Apps Script", "Nothing to run: no row is marked to do.");
      return;
    }
    runs += 1;
    const runId = `manual__2026-11-20T09:${String(29 + runs).padStart(2, "0")}`;
    // Marking rows running first means a second press cannot pick the same rows again.
    for (const { row } of todo) row.status = "running";
    renderRows();
    const lines = todo.map((x) => x.line);
    log("Apps Script", `rows ${lines.join(", ")} marked running, then`, `POST /api/v1/dags/voucher_upload/dagRuns {"conf": {"sheet": "Voucher", "rows": [${lines.join(", ")}]}}`);
    log("Airflow", `run ${runId} started`);
    renderTasks();

    setTask("read_todo_rows", "running");
    await wait(600);
    setTask("read_todo_rows", "success");
    log("read_todo_rows", `${todo.length} row${todo.length > 1 ? "s" : ""} read`);

    setTask("validate_rows", "running");
    await wait(700);
    const codes = new Map();
    for (const { row } of todo) codes.set(row.code, (codes.get(row.code) || 0) + 1);
    const valid = [];
    for (const item of todo) {
      const reason = problems(item.row, codes);
      if (reason) {
        item.row.status = "failed";
        item.row.message = reason;
      } else valid.push(item);
    }
    setTask("validate_rows", "success");
    log("validate_rows", `${valid.length} valid, ${todo.length - valid.length} rejected`);

    setTask("insert_vouchers", "running");
    await wait(700);
    for (const { row } of valid) EXISTING_CODES.add(row.code);
    setTask("insert_vouchers", valid.length ? "success" : "skipped");
    log("insert_vouchers", valid.length ? `${valid.map((x) => x.row.code).join(", ")} inserted` : "nothing to insert");

    setTask("write_back_status", "running");
    await wait(500);
    for (const { row } of valid) {
      row.status = "done";
      row.message = "Published just now";
    }
    renderRows();
    setTask("write_back_status", "success");
    log("write_back_status", todo.map((x) => `row ${x.line} ${x.row.status}`).join(", "));
  }

  function reset() {
    EXISTING_CODES.clear();
    for (const code of ["NEWUSER25", "FLASH30"]) EXISTING_CODES.add(code);
    rows = START_ROWS.map((row) => ({ ...row }));
    logEl.replaceChildren();
    renderRows();
    renderTasks();
    log("Tip", "Row 3 is ready to run. Set rows 4 to 6 to “to do” too, to see the checks reject bad rows.");
  }

  run.addEventListener("click", runJobs);
  root.querySelector("[data-reset]").addEventListener("click", reset);
  root.hidden = false;
  reset();
}

document.querySelectorAll("[data-sheet-demo]").forEach(init);
