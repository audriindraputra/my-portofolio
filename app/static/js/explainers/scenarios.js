// Scenario tabs for explainer diagrams. Every diagram element lists the scenarios it takes
// part in (data-s); the active scenario lights them up and fades the rest, and its steps
// replace the previous ones above the diagram. Without this script the page still shows the
// diagram and every scenario's steps.

// root holds the tabs, the panels and the diagram; failed maps a scenario to the ids drawn
// in the alert colour.
export function initScenarios(root, { failed = {} } = {}) {
  const tabs = [...root.querySelectorAll("[data-tab]")];
  const panels = [...root.querySelectorAll("[data-panel]")];
  const parts = [...root.querySelectorAll("[data-s]")];
  const diagram = root.querySelector(".diagram");

  function show(name) {
    for (const tab of tabs) {
      const active = tab.dataset.tab === name;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
    }
    for (const panel of panels) {
      const active = panel.dataset.panel === name;
      panel.hidden = !active;
      if (!active) continue;
      // Restart the entrance animation so the change is noticed.
      panel.classList.remove("is-entering");
      void panel.offsetWidth;
      panel.classList.add("is-entering");
    }
    for (const part of parts) {
      part.classList.toggle("is-on", part.dataset.s.split(" ").includes(name));
      part.classList.toggle("is-failed", (failed[name] || []).includes(part.id));
    }
    diagram.classList.add("has-focus");
  }

  root.querySelector("[role=tablist]").hidden = false;
  root.classList.add("is-interactive");
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => show(tab.dataset.tab));
    tab.addEventListener("keydown", (event) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!step) return;
      const next = tabs[(i + step + tabs.length) % tabs.length];
      next.focus();
      show(next.dataset.tab);
    });
  });
  show(tabs[0].dataset.tab);
}
