    // Perspective Tab Switching
    const GRAPH_VIEWS = ["overview", "c4", "network", "radar", "pipeline", "blast"];

    function switchView(viewName) {
      const inGraph = GRAPH_VIEWS.includes(viewName);
      document.querySelectorAll(".section-btn").forEach(btn => {
        const current = inGraph ? btn.dataset.section === "graph" : btn.dataset.view === viewName;
        btn.classList.toggle("active", current);
        btn.setAttribute("aria-current", current ? "page" : "false");
      });
      document.querySelectorAll(".sub-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.view === viewName);
      });
      // The graph's own menus and figures stay with the graph.
      document.body.classList.toggle("studio-screen", !inGraph);

      document.querySelectorAll(".view-panel").forEach(p => p.classList.remove("active"));
      if (viewName === "overview") {
        if (workspaceMetadata.isGenesis && !window.cockpitUnlocked) {
          document.getElementById("view-genesis")?.classList.add("active");
        } else {
          document.getElementById("view-overview")?.classList.add("active");
          refreshReview();
        }
      } else if (viewName === "c4") {
        document.getElementById("view-c4")?.classList.add("active");
      } else if (viewName === "network") {
        document.getElementById("view-network")?.classList.add("active");
        setTimeout(() => {
          resizeNetwork();
          if (netPanX === 0 && netPanY === 0) resetNetView();
        }, 40);
      } else if (viewName === "radar") {
        document.getElementById("view-radar")?.classList.add("active");
      } else if (viewName === "pipeline") {
        document.getElementById("view-pipeline")?.classList.add("active");
      } else if (viewName === "blast") {
        document.getElementById("view-blast")?.classList.add("active");
      } else if (viewName === "runs") {
        document.getElementById("view-runs")?.classList.add("active");
        showRuns();
        refreshAgents();
      } else {
        document.getElementById(`view-${viewName}`)?.classList.add("active");
        showStudioScreen(viewName);
      }
    }
    window.switchView = switchView;

    document.querySelectorAll(".section-btn, .sub-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        switchView(btn.dataset.view);
        btn.closest?.("details")?.removeAttribute("open");
      });
    });

    // Search Interaction & Omni-Dropdown
    const searchInput = document.getElementById("search-input");
    const searchDropdown = document.getElementById("search-dropdown");

    function renderSearchResults(q) {
      if (!q) {
        searchDropdown.classList.remove("show");
        searchDropdown.innerHTML = "";
        return;
      }
      const matches = graphData.nodes
        .filter(n => n.data.name.toLowerCase().includes(q) || (n.data.path && n.data.path.toLowerCase().includes(q)))
        .slice(0, 8);

      if (matches.length === 0) {
        searchDropdown.innerHTML = '<div style="padding: 12px; color: var(--text-muted); font-size: 0.78rem; text-align: center;">No matching symbols or files found.</div>';
        searchDropdown.classList.add("show");
        return;
      }

      searchDropdown.innerHTML = matches.map(m => `
        <div class="search-item" onclick="selectSearchItem(${jsArg(m.data.id)})">
          <div class="search-item-left">
            <span class="search-item-name">${escapeHtml(m.data.name)}</span>
            <span class="search-item-path">${escapeHtml(m.data.path || '')}${m.data.start_line ? ':L' + m.data.start_line : ''}</span>
          </div>
          <span class="badge" style="background: ${m.data.color || '#38bdf8'}25; color: ${m.data.color || '#38bdf8'}; font-size: 0.65rem;">${escapeHtml(m.data.type)}</span>
        </div>
      `).join('');
      searchDropdown.classList.add("show");
    }

    window.selectSearchItem = function(id) {
      searchDropdown.classList.remove("show");
      searchInput.value = "";
      inspectEntity(id);
    };

    searchInput.addEventListener("input", e => {
      renderSearchResults(e.target.value.toLowerCase().trim());
    });

    document.addEventListener("click", e => {
      if (!e.target.closest(".search-wrapper")) {
        searchDropdown.classList.remove("show");
      }
    });

    window.addEventListener("keydown", e => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        searchInput.focus();
        searchInput.select();
      }
      if (e.key === "Escape") {
        searchDropdown.classList.remove("show");
        sidebar.classList.remove("active");
        welcomeModal.classList.remove("show");
      }
    });

    // Header Export Button
    const btnExportHdr = document.getElementById("btn-export-hdr");
    if (btnExportHdr) {
      btnExportHdr.addEventListener("click", () => {
        if (currentSelectedEntity) {
          copyAiContext(currentSelectedEntity.id);
        } else {
          showToast("💡 Click any subsystem or symbol to inspect and export its AI Context Pack!");
        }
      });
    }

    // Guide Modal
    const welcomeModal = document.getElementById("welcome-modal");
    document.getElementById("btn-guide").addEventListener("click", () => welcomeModal.classList.add("show"));
    document.getElementById("modal-close").addEventListener("click", () => welcomeModal.classList.remove("show"));
    document.getElementById("btn-explore-studio").addEventListener("click", () => welcomeModal.classList.remove("show"));
    welcomeModal.addEventListener("click", e => {
      if (e.target === welcomeModal) welcomeModal.classList.remove("show");
    });

    // Mode Switcher (DEV-058)
    const btnModeToggle = document.getElementById("btn-mode-toggle");
    const modeIcon = document.getElementById("mode-icon");
    const modeText = document.getElementById("mode-text");

    function applyMode(mode) {
      currentMode = mode;
      localStorage.setItem("agtoosa_mode", mode);
      if (mode === "advanced") {
        document.body.classList.add("advanced-mode");
        if (modeIcon) modeIcon.textContent = "⚡";
        if (modeText) modeText.textContent = "Advanced Mode";
      } else {
        document.body.classList.remove("advanced-mode");
        if (modeIcon) modeIcon.textContent = "🌿";
        if (modeText) modeText.textContent = "Simple Mode";
      }
    }

    if (btnModeToggle) {
      applyMode(currentMode);
      btnModeToggle.addEventListener("click", () => {
        const nextMode = (currentMode === "simple") ? "advanced" : "simple";
        applyMode(nextMode);
        showToast(nextMode === "advanced" ? "⚡ Advanced Architect Mode enabled" : "🌿 Simple Developer Mode enabled");
      });
    }

    // Only findings that need something are listed; the rest is already on the page as a fact.
    function renderFindings(containerId, findings) {
      const container = document.getElementById(containerId);
      const open = (findings || []).filter(f => f.severity === "warning" || f.severity === "danger");
      if (!container || !open.length) return;
      const card = studioCard(container, "Worth a look");
      open.forEach(f => {
        const row = runsNode(card, "div", null, "finding-row");
        row.id = `finding-card-${f.id}`;
        const text = runsNode(row, "div");
        runsNode(text, "strong", f.title);
        runsNode(text, "div", f.description, "runs-meta");
        if (!f.action_label) return;
        const button = runsNode(row, "button", f.action_label, "finding-action-btn");
        button.type = "button";
        button.addEventListener("click", () => handleFindingAction(f.id));
      });
    }

    window.handleFindingAction = async function(findingId) {
      const finding = plainEnglishFindings.find(f => f.id === findingId);
      if (!finding) return;

      if (finding.action_endpoint) {
        try {
          const res = await studioFetch(finding.action_endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ with_git_hooks: true })
          });
          const data = await res.json();
          if (!res.ok) return showToast("⚠️ " + data.error);
          showToast("🤖 AI Agent instructions successfully generated in AGENTS.md & CLAUDE.md!");
          const card = document.getElementById(`finding-card-${findingId}`);
          if (card) {
            const btn = card.querySelector(".finding-action-btn");
            if (btn) {
              btn.textContent = "Done";
              btn.disabled = true;
            }
          }
          workspaceMetadata.agentRulesInstalled = true;
        } catch (err) {
          showToast("⚠️ Could not contact server: " + err.message);
        }
      } else if (finding.action_command) {
        navigator.clipboard?.writeText(finding.action_command);
        showToast(`📋 Copied command: ${finding.action_command}`);
      }
    };

    // 1-Click Enforce AI Agents Button Handler
    const btnEnforceAgents = document.getElementById("btn-enforce-agents");
    if (btnEnforceAgents) {
      btnEnforceAgents.addEventListener("click", async () => {
        try {
          const res = await studioFetch("/api/agent/enforce", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ with_git_hooks: true })
          });
          const data = await res.json();
          if (!res.ok) return showToast("⚠️ " + data.error);
          showToast("🤖 AI Agent rules installed into AGENTS.md & CLAUDE.md!");
          btnEnforceAgents.textContent = "Agents are set up";
          workspaceMetadata.agentRulesInstalled = true;
        } catch (e) {
          showToast("⚠️ Failed to enforce rules: " + e.message);
        }
      });
    }

    // Genesis Preview Cockpit Button
    const btnPreviewCockpit = document.getElementById("btn-preview-cockpit");
    if (btnPreviewCockpit) {
      btnPreviewCockpit.addEventListener("click", () => {
        window.cockpitUnlocked = true;
        document.querySelectorAll(".view-panel").forEach(p => p.classList.remove("active"));
        document.getElementById("view-overview")?.classList.add("active");
        showToast("👁️ Viewing Full Architecture Cockpit");
      });
    }

    // Global copy button handler for code snippets
    document.addEventListener("click", (e) => {
      const copyBtn = e.target.closest(".btn-copy-cmd");
      if (copyBtn) {
        const cmd = copyBtn.getAttribute("data-copy");
        if (cmd) {
          navigator.clipboard?.writeText(cmd);
          const toastFn = window.showToast || showToast;
          if (toastFn) toastFn(`📋 Copied: ${cmd}`);
        }
      }
    });

    const genesisWsName = document.getElementById("genesis-workspace-name");
    if (genesisWsName) genesisWsName.textContent = workspaceMetadata.workspaceName || "your project";

    // Graph overview (DEV-426). The review comes from reviewStatus, which Home uses too, so the two
    // screens cannot disagree. Everything goes in as text.
    const INDEX_STATES = {
      current: "Up to date when this page opened",
      stale: "Out of date. Run agtoosa graph build",
      unknown: "Not known. Run agtoosa graph build"
    };

    function indexText() {
      return INDEX_STATES[DATA.graphTrust?.freshness?.status] || INDEX_STATES.unknown;
    }

    function criteriaText() {
      const { criteriaTotal: total, criteriaTested: tested } = workspaceMetadata;
      return total ? `${tested || 0} of ${total}` : "No criteria yet";
    }

    function factRow(list, label, value, view, help) {
      const row = runsNode(list, view ? "button" : "div", null, "fact-row");
      if (view) {
        row.type = "button";
        row.addEventListener("click", () => switchView(view));
      }
      const name = runsNode(row, "span", label, "fact-label");
      if (help) runsNode(name, "small", help, "runs-meta");
      runsNode(row, "span", value, "fact-value");
    }

    function renderOverview() {
      const box = document.getElementById("overview-content");
      if (!box) return;
      box.textContent = "";
      renderReviewStatus(box, workspaceMetadata.review);

      const health = studioCard(box, "Code health");
      runsNode(health, "p", gradeText(), "studio-headline");

      const facts = runsNode(box, "div", null, "fact-list");
      factRow(facts, "Circular imports", String(cycleData.length), "radar");
      factRow(facts, "Most connected code", `${topHubsData.length} items`, "radar");
      factRow(facts, "Stories", String(workspaceMetadata.storyCount || 0), "pipeline");
      factRow(facts, "Criteria with a test", criteriaText(), "pipeline");
      factRow(facts, "Code index", indexText());
      renderFindings("overview-content", plainEnglishFindings);
    }

    // The saved page keeps the review it was made with; a served page asks for the newest one.
    async function refreshReview() {
      if (!(window.location?.protocol || "").startsWith("http")) return;
      try {
        const res = await studioFetch(STUDIO_SCREENS.home);
        const review = res.ok ? (await res.json()).graph?.review : null;
        if (review) {
          workspaceMetadata.review = review;
          renderOverview();
        }
      } catch (err) {
        console.debug("Could not refresh the review", err);
      }
    }

    renderFindings("genesis-findings-list", plainEnglishFindings);
    renderOverview();

    // A served Studio opens on Home. A saved page has no server, so it opens on the graph.
    switchView((window.location?.protocol || "").startsWith("http") ? "home" : "overview");

