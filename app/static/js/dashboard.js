// Dashboard boot. Each `[data-dashboard]` section names its page module and data file;
// the module exports one render function per `.dash-page` in the section.

async function init(root) {
  const status = root.querySelector("[data-dash-status]");
  try {
    const [{ pages }, response] = await Promise.all([
      import(`./dashboards/${root.dataset.dashboard}.js`),
      fetch(root.dataset.src),
    ]);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    for (const page of root.querySelectorAll(".dash-page")) {
      page.hidden = false;
      pages[page.dataset.page](page, data);
    }
    status.remove();
  } catch (error) {
    status.textContent = `The dashboard data could not be loaded (${error.message}).`;
  }
}

document.querySelectorAll("[data-dashboard]").forEach(init);
