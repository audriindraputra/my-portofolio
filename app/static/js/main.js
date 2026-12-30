// Colour theme toggle. The saved theme is applied before first paint by theme-init.js.
const root = document.documentElement;
const systemDark = window.matchMedia("(prefers-color-scheme: dark)");

function currentTheme() {
  return root.dataset.theme || (systemDark.matches ? "dark" : "light");
}

document.querySelector("[data-theme-toggle]")?.addEventListener("click", () => {
  const next = currentTheme() === "dark" ? "light" : "dark";
  root.dataset.theme = next;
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

// ---------- Motion ----------
// Everything below is decoration: with JavaScript off, or with "reduce motion" on,
// the page simply shows all content at once.
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// The header gets a shadow once the page scrolls under it.
const header = document.querySelector(".site-header");
if (header) {
  const onScroll = () => header.classList.toggle("is-scrolled", window.scrollY > 8);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
}

// Blocks fade up as they scroll into view. Anything already on screen when the page
// loads is never hidden, so nothing flickers and a failed script hides nothing.
const REVEAL = [
  ".section > h2",
  ".section > p",
  ".section .cards > *",
  ".timeline-item",
  ".project-group-title",
  ".skills > div",
  ".entry",
  ".contact .actions",
  ".part-divider",
  ".project-end",
  ".prose > *",
  ".explainer",
  ".dash-page",
].join(", ");

if (!reduceMotion && "IntersectionObserver" in window) {
  const observer = new IntersectionObserver(
    (entries) => {
      let order = 0;
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const el = entry.target;
        observer.unobserve(el);
        // Blocks that arrive together appear one after another.
        el.style.setProperty("--reveal-delay", `${Math.min(order++, 5) * 80}ms`);
        el.classList.add("is-revealed");
        // Hand control back to the element's own transitions (e.g. card hover).
        // transitionend bubbles, so ignore the ones from child elements.
        const done = (event) => {
          if (event.target !== el || event.propertyName !== "opacity") return;
          el.removeEventListener("transitionend", done);
          el.classList.remove("reveal", "is-revealed");
          el.style.removeProperty("--reveal-delay");
        };
        el.addEventListener("transitionend", done);
      }
    },
    { rootMargin: "0px 0px -8% 0px", threshold: 0.08 },
  );
  for (const el of document.querySelectorAll(REVEAL)) {
    if (el.getBoundingClientRect().top < window.innerHeight) continue;
    el.classList.add("reveal");
    observer.observe(el);
  }
}

// On the home page, the menu marks the section being read.
const navLinks = new Map();
for (const link of document.querySelectorAll(".nav-links a")) {
  const id = link.hash.slice(1);
  const section = id && link.pathname === window.location.pathname && document.getElementById(id);
  if (section) navLinks.set(section, link);
}
if (navLinks.size && "IntersectionObserver" in window) {
  const links = [...navLinks.values()];
  const mark = (active) => {
    for (const link of links) link.classList.toggle("is-active", link === active);
  };
  const atBottom = () =>
    window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
  const spy = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting && !atBottom()) mark(navLinks.get(entry.target));
      }
    },
    // A section counts as "being read" when it crosses the upper middle of the screen.
    { rootMargin: "-35% 0px -60% 0px" },
  );
  for (const section of navLinks.keys()) spy.observe(section);
  // The last section is too short to reach that band, so the page bottom marks it.
  window.addEventListener("scroll", () => atBottom() && mark(links.at(-1)), { passive: true });
}
