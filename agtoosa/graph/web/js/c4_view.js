    // 1. Build C4 Architecture Tiers
    const tiersContainer = document.getElementById("c4-tiers");
    const tiers = [
      { id: 1, label: "Where work comes in" },
      { id: 2, label: "What does the work" },
      { id: 3, label: "What stores and checks it" }
    ];

    tiers.forEach(t => {
      const section = document.createElement("div");
      section.className = "tier-section";

      const label = document.createElement("h2");
      label.className = "tier-label";
      label.textContent = t.label;
      section.appendChild(label);

      const grid = document.createElement("div");
      grid.className = "tier-grid";

      Object.values(subsystemsData)
        .filter(sub => sub.tier_num === t.id && sub.total_entities > 0)
        .forEach(sub => {
          const card = document.createElement("div");
          card.className = "c4-card";
          card.id = `card-${sub.name.replace(/\s+/g, '-')}`;
          card.tabIndex = 0;
          card.setAttribute("role", "button");
          card.setAttribute("aria-label", `Show ${sub.name}`);
          const counts = [[sub.files_count, sub.files_count === 1 ? "file" : "files"], [sub.classes_count, sub.classes_count === 1 ? "class" : "classes"], [sub.functions_count, sub.functions_count === 1 ? "function" : "functions"],
            [sub.specs_count, "specs"], [sub.tests_count, "tests"]].filter(([count]) => count > 0);
          card.innerHTML = `
            <div class="c4-card-header">
              <div class="c4-card-title"><span class="dot" style="background: ${sub.color};"></span><span>${escapeHtml(sub.name)}</span></div>
              <span class="runs-meta">${Number(sub.total_entities).toLocaleString()} items</span>
            </div>
            <p class="c4-card-desc">${escapeHtml(sub.desc)}</p>
            <div class="c4-metric-chips">
              ${counts.map(([count, name]) => `<span class="metric-chip"><strong>${Number(count).toLocaleString()}</strong> ${name}</span>`).join('')}
            </div>
            <div class="c4-exports-section"${sub.key_exports.length ? '' : ' hidden'}>
              <div class="c4-exports-title">Main code</div>
              <div class="c4-exports-grid">
                ${sub.key_exports.slice(0, 4).map(exp => `
                  <button type="button" class="export-pill" onclick="event.stopPropagation(); inspectEntity(${jsArg(exp.id)})">${escapeHtml(exp.name)}</button>
                `).join('')}
              </div>
            </div>
            <div class="c4-io-tag">Used by ${Number(sub.inbound_count).toLocaleString()}, uses ${Number(sub.outbound_count).toLocaleString()}</div>
          `;
          card.addEventListener("click", () => inspectSubsystem(sub.name));
          grid.appendChild(card);
        });

      section.appendChild(grid);
      tiersContainer.appendChild(section);
    });

