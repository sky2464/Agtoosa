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
        const current = btn.dataset.view === viewName;
        btn.classList.toggle("active", current);
        btn.setAttribute("aria-current", current ? "page" : "false");
      });
      // The Graph title and its tabs stay with the graph.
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
        searchDropdown.innerHTML = '<div class="search-empty">Nothing matches.</div>';
        searchDropdown.classList.add("show");
        return;
      }

      searchDropdown.innerHTML = matches.map(m => `
        <button type="button" class="search-item" onclick="selectSearchItem(${jsArg(m.data.id)})">
          <span class="search-item-left">
            <span>${escapeHtml(m.data.name)}</span>
            <span class="search-item-path">${escapeHtml(m.data.path || '')}${m.data.start_line ? ':L' + m.data.start_line : ''}</span>
          </span>
          <span class="badge">${escapeHtml(m.data.type)}</span>
        </button>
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
        closeDetails();
        closeHelp();
      }
      // Rows and cards that open something work with Enter and Space, like buttons.
      if ((e.key === "Enter" || e.key === " ") && e.target?.matches?.('[role="button"], tr[tabindex]')) {
        e.preventDefault();
        e.target.click();
      }
    });

    // Header Export Button
    const btnExportHdr = document.getElementById("btn-export-hdr");
    if (btnExportHdr) {
      btnExportHdr.addEventListener("click", () => {
        if (currentSelectedEntity) {
          copyAiContext(currentSelectedEntity.id);
        } else {
          showToast("Choose some code first, then Export copies a summary of it for your coding agent.");
        }
      });
    }

    // Help
    const welcomeModal = document.getElementById("welcome-modal");
    const helpButton = document.getElementById("btn-guide");
    const helpClose = document.getElementById("modal-close");

    function closeHelp() {
      if (!welcomeModal.classList.contains("show")) return;
      welcomeModal.classList.remove("show");
      helpButton.focus();
    }

    helpButton.addEventListener("click", () => {
      welcomeModal.classList.add("show");
      helpClose.focus();
    });
    helpClose.addEventListener("click", closeHelp);
    welcomeModal.addEventListener("click", e => {
      if (e.target === welcomeModal) closeHelp();
    });
    // Close is the only control in the dialog, so Tab stays on it.
    welcomeModal.addEventListener("keydown", e => {
      if (e.key === "Tab") e.preventDefault();
    });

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
          if (!res.ok) return showToast(data.error);
          showToast("Wrote AGENTS.md and CLAUDE.md.");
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
          showToast("Studio did not answer: " + err.message);
        }
      } else if (finding.action_command) {
        navigator.clipboard?.writeText(finding.action_command);
        showToast(`Copied: ${finding.action_command}`);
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
          if (!res.ok) return showToast(data.error);
          showToast("Wrote AGENTS.md and CLAUDE.md.");
          btnEnforceAgents.textContent = "Agents are set up";
          workspaceMetadata.agentRulesInstalled = true;
        } catch (e) {
          showToast("Could not set up agents: " + e.message);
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
          if (toastFn) toastFn(`Copied: ${cmd}`);
        }
      }
    });

    const brandWorkspace = document.getElementById("brand-workspace");
    if (brandWorkspace) brandWorkspace.textContent = workspaceMetadata.workspaceName || "";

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
      return total ? `${(tested || 0).toLocaleString()} of ${total.toLocaleString()}` : "No criteria yet";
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

    // Why the grade is not 100: each reason and its points. They add up to the difference.
    function renderGrade(card) {
      const lost = healthData.deductions || [];
      if (!healthData.grade || !lost.length) return;
      runsNode(card, "h3", "What lowered the grade");
      lost.forEach(item => {
        const row = runsNode(card, "div", null, "finding-row");
        const text = runsNode(row, "div");
        runsNode(text, "div", `${item.reason}: ${item.points} ${item.points === 1 ? "point" : "points"}`);
        if (item.fix) runsNode(text, "div", item.fix, "runs-meta");
      });
    }

    function unmatchedText(unmatched) {
      if (!unmatched) return "How many are library calls is not known.";
      return `${unmatched.outside.toLocaleString()} are names this project does not define, such as library calls. `
        + `${unmatched.unclear.toLocaleString()} share a name with project code but could not be linked.`;
    }

    function renderOverview() {
      const box = document.getElementById("overview-content");
      if (!box) return;
      box.textContent = "";
      renderReviewStatus(box, workspaceMetadata.review);

      const health = studioCard(box, "Code health");
      runsNode(health, "p", gradeText(), "studio-headline");
      if (gradeChangeText()) runsNode(health, "p", gradeChangeText(), "runs-meta");
      renderGrade(health);

      const facts = runsNode(box, "div", null, "fact-list");
      factRow(facts, "Circular imports", String(cycleData.length), "radar");
      factRow(facts, "Most connected code", topHubsData.slice(0, 3).map(h => h.name).join(", ") || "None", "radar");
      factRow(facts, "Stories and epics", String(workspaceMetadata.storyCount || 0), "pipeline");
      factRow(facts, "Criteria with a test", criteriaText(), "pipeline");
      const unresolved = DATA.graphTrust?.unresolved;
      if (unresolved) {
        factRow(facts, "References not matched to project code", unresolved.toLocaleString(), "", unmatchedText(workspaceMetadata.unmatched));
      }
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

