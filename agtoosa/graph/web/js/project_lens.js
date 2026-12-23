// ==========================================
// Agtoosa Studio: Project Lens (DEV-278)
// One story's full chain: spec, criteria, tasks, code, tests, runs, PRs, decisions.
// Every line carries its citation number and a current / stale / unknown freshness flag.
// ==========================================

class ProjectLensEngine {
  constructor() {
    this.chains = {};
  }

  init() {
    this.chains = (window.GRAPH_DATA && window.GRAPH_DATA.projectChains) || {};
    const selectEl = document.getElementById("project-lens-select");
    if (!selectEl) return;
    this.populateDropdown(selectEl);
    selectEl.addEventListener("change", (e) => this.showChain(e.target.value));
  }

  populateDropdown(selectEl) {
    selectEl.textContent = "";
    const none = document.createElement("option");
    none.value = "";
    none.textContent = "Project chain: none";
    selectEl.appendChild(none);
    Object.keys(this.chains)
      .sort((a, b) => parseInt((a.match(/\d+/) || [999])[0], 10) - parseInt((b.match(/\d+/) || [999])[0], 10))
      .forEach((code) => {
        const opt = document.createElement("option");
        opt.value = code;
        opt.textContent = this.chains[code].title || code;
        selectEl.appendChild(opt);
      });
  }

  showChain(code) {
    const panel = document.getElementById("project-lens-panel");
    if (!panel) return;
    panel.textContent = "";
    const chain = this.chains[code];
    if (!chain) {
      panel.style.display = "none";
      return;
    }
    const heading = document.createElement("h3");
    heading.textContent = chain.title || code;
    panel.appendChild(heading);

    const fr = chain.freshness || {};
    const summary = document.createElement("div");
    summary.className = "project-lens-summary";
    summary.textContent = `${fr.current || 0} current, ${fr.stale || 0} stale, ${fr.unknown || 0} unknown`;
    panel.appendChild(summary);

    const list = document.createElement("ul");
    (chain.lines || []).forEach((line) => {
      const item = document.createElement("li");
      item.textContent = line;
      if (/\[stale\]/.test(line)) item.className = "project-lens-stale";
      list.appendChild(item);
    });
    panel.appendChild(list);

    const close = document.createElement("button");
    close.type = "button";
    close.className = "graph-btn";
    close.textContent = "Close";
    close.addEventListener("click", () => {
      panel.style.display = "none";
      const selectEl = document.getElementById("project-lens-select");
      if (selectEl) selectEl.value = "";
    });
    panel.appendChild(close);
    panel.style.display = "block";
  }
}

if (typeof window !== "undefined") {
  window.ProjectLensEngine = ProjectLensEngine;
  window.addEventListener("DOMContentLoaded", () => new ProjectLensEngine().init());
}
