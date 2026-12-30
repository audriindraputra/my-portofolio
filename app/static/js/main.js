// Colour theme toggle. The saved theme is applied before first paint by theme-init.js.
const root = document.documentElement;
const systemDark = window.matchMedia("(prefers-color-scheme: dark)");

function currentTheme() {
  return root.dataset.theme || (systemDark.matches ? "dark" : "light");
}

document.querySelector("[data-theme-toggle]")?.addEventListener("click", () => {
  const next = currentTheme() === "dark" ? "light" : "dark";
  const apply = () => (root.dataset.theme = next);
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Fade between themes where the browser can; otherwise switch at once.
  if (document.startViewTransition && !calm) document.startViewTransition(apply);
  else apply();
  try {
    localStorage.setItem("theme", next);
  } catch (_) {
    // Storage can be blocked (private mode); the toggle still works for this visit.
  }
});

// ---------- Scrollable regions ----------
// Wide tables and diagrams scroll sideways inside their own box. While one overflows it
// can be focused, so the arrow keys scroll it too; when it fits, it is not a tab stop.
const SCROLLERS = ".table-scroll, .diagram-scroll, .sheet-scroll, pre";
const updateScroller = (el) => {
  if (el.scrollWidth > el.clientWidth || el.scrollHeight > el.clientHeight + 1) {
    el.tabIndex = 0;
    el.setAttribute("role", "group");
    el.setAttribute("aria-label", "Scrollable content");
  } else {
    for (const name of ["tabindex", "role", "aria-label"]) el.removeAttribute(name);
  }
};
const main = document.querySelector("main");
if (main && "ResizeObserver" in window) {
  const sizes = new ResizeObserver((entries) => {
    for (const { target } of entries) updateScroller(target.closest(SCROLLERS) ?? target);
  });
  const watch = (root) => {
    const found = [...root.querySelectorAll(SCROLLERS)];
    if (root.matches(SCROLLERS)) found.push(root);
    for (const el of found) {
      sizes.observe(el);
      if (el.firstElementChild) sizes.observe(el.firstElementChild);
    }
  };
  watch(main);
  // Dashboards build their tables after loading data.
  new MutationObserver((changes) => {
    for (const { addedNodes } of changes) {
      for (const node of addedNodes) if (node.nodeType === Node.ELEMENT_NODE) watch(node);
    }
  }).observe(main, { childList: true, subtree: true });
}

// ---------- Copy the email address ----------
// Shown only where the clipboard works; the mailto link beside it always does.
for (const button of document.querySelectorAll("[data-copy]")) {
  if (!navigator.clipboard) continue;
  const label = button.textContent;
  button.hidden = false;
  button.setAttribute("aria-live", "polite");
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      button.textContent = "Address copied";
    } catch (_) {
      button.textContent = "Copy failed, please select it";
    }
    setTimeout(() => (button.textContent = label), 2500);
  });
}

// ---------- Where am I ----------
// Marks the link of the section being read, in the main menu and in a case study's list.
function trackSections(links) {
  const bySection = new Map();
  for (const link of links) {
    if (!link.hash || link.pathname !== window.location.pathname) continue;
    const section = document.getElementById(link.hash.slice(1));
    if (section) bySection.set(section, link);
  }
  if (!bySection.size) return;
  const sections = [...bySection.keys()].sort((a, b) =>
    a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1,
  );
  let queued = false;
  const update = () => {
    queued = false;
    const line = window.innerHeight * 0.35;
    const atEnd = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
    // The last section whose top has passed the reading line, or the last one at the very end.
    const current = atEnd
      ? sections.at(-1)
      : sections.findLast((section) => section.getBoundingClientRect().top <= line);
    for (const [section, link] of bySection) link.classList.toggle("is-active", section === current);
  };
  window.addEventListener(
    "scroll",
    () => {
      if (!queued) requestAnimationFrame(update);
      queued = true;
    },
    { passive: true },
  );
  update();
}
trackSections(document.querySelectorAll(".nav-links a"));
trackSections(document.querySelectorAll(".toc a"));

// ---------- Motion ----------
// Decoration only: with JavaScript off, or "reduce motion" on, everything is simply there.
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

if (!reduceMotion && "IntersectionObserver" in window) {
  // The moving pipelines rest while off screen, and stop for good when the visitor asks.
  const flows = document.querySelector("[data-flows]");
  const pause = flows?.querySelector("[data-flows-pause]");
  if (pause) {
    let stopped = false;
    let visible = true;
    const apply = () => flows.classList.toggle("is-paused", stopped || !visible);
    pause.hidden = false;
    pause.addEventListener("click", () => {
      stopped = !stopped;
      pause.textContent = stopped ? "Play animation" : "Pause animation";
      apply();
    });
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      apply();
    }).observe(flows);
  }

  // Project pictures slide into their tray the first time they are seen.
  const arrivals = new IntersectionObserver(
    (entries) => {
      for (const { isIntersecting, target } of entries) {
        if (!isIntersecting) continue;
        arrivals.unobserve(target);
        target.classList.add("is-arriving");
        target.classList.remove("is-waiting");
        setTimeout(() => target.classList.remove("is-arriving"), 1000);
      }
    },
    { threshold: 0.25 },
  );
  for (const tray of document.querySelectorAll(".feature-preview")) {
    if (tray.getBoundingClientRect().top < window.innerHeight) continue;
    tray.classList.add("is-waiting");
    arrivals.observe(tray);
  }

  // The clicked project's title travels to the heading of the page it opens.
  for (const card of document.querySelectorAll("[data-project-card]")) {
    card.addEventListener("click", () => {
      for (const other of document.querySelectorAll("[data-project-card] h4")) other.style.viewTransitionName = "";
      card.querySelector("h4").style.viewTransitionName = "project-title";
    });
  }
}
