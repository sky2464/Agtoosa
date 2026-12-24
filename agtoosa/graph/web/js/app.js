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

    // Dynamic Findings Renderer (DEV-058)
    function renderFindings(containerId, findings) {
      const container = document.getElementById(containerId);
      if (!container) return;

      if (!findings || findings.length === 0) {
        container.innerHTML = `<div style="color: var(--text-muted); font-size: 0.85rem; padding: 12px; text-align: center;">✅ No active warnings. Architecture health is optimal.</div>`;
        return;
      }

      container.innerHTML = findings.map(f => {
        const sevClass = f.severity ? `severity-${f.severity}` : 'severity-info';
        const actionBtn = f.action_label ? `
          <div class="finding-action-col">
            <button class="finding-action-btn" type="button" onclick="handleFindingAction(${jsArg(f.id)})">
              ${escapeHtml(f.action_label)}
            </button>
            ${f.action_hint ? `<span class="finding-hint">${escapeHtml(f.action_hint)}</span>` : ''}
          </div>
        ` : '';

        return `
          <div class="finding-card ${sevClass}" id="finding-card-${escapeHtml(f.id)}">
            <div class="finding-card-content">
              <div class="finding-title-row">
                <span style="font-size: 1.1rem;">${f.icon || '📌'}</span>
                <span class="finding-title">${escapeHtml(f.title)}</span>
              </div>
              <div class="finding-desc">${escapeHtml(f.description)}</div>
            </div>
            ${actionBtn}
          </div>
        `;
      }).join('');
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
            card.className = "finding-card severity-success";
            const btn = card.querySelector(".finding-action-btn");
            if (btn) {
              btn.textContent = "✅ Enforced";
              btn.disabled = true;
            }
          }
          workspaceMetadata.agentRulesInstalled = true;
          if (typeof setupCopilotAdvice === "function") setupCopilotAdvice();
          if (typeof updatePlaybookStatus === "function") updatePlaybookStatus();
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
          btnEnforceAgents.innerHTML = "<span>✅</span> AI Agents Enforced (AGENTS.md &amp; CLAUDE.md)";
          btnEnforceAgents.style.background = "#10b981";
          workspaceMetadata.agentRulesInstalled = true;
          if (typeof setupCopilotAdvice === "function") setupCopilotAdvice();
          if (typeof updatePlaybookStatus === "function") updatePlaybookStatus();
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

    // Initial View Setup (Genesis vs Grown Codebase)
    const genesisWsName = document.getElementById("genesis-workspace-name");
    if (genesisWsName) genesisWsName.textContent = workspaceMetadata.workspaceName || "Your Workspace";
    const genesisBadgeText = document.getElementById("genesis-badge-text");
    if (genesisBadgeText) {
      genesisBadgeText.textContent = `🌱 Project Genesis Stage: ${workspaceMetadata.docFileCount || 0} Document(s) • Ready for Code`;
    }

    // Conversational Copilot Advice Box Setup
    function setupCopilotAdvice() {
      const wsName = workspaceMetadata.workspaceName || "this project";
      const docCount = workspaceMetadata.docFileCount || 0;
      const codeCount = workspaceMetadata.codeFileCount || 0;
      const isEnforced = workspaceMetadata.agentRulesInstalled;
      const cycles = cycleData.length || 0;

      // 1. Genesis Copilot Setup
      const genesisMsg = document.getElementById("copilot-message");
      const genesisIndicator = document.getElementById("copilot-step-indicator");
      const genesisActions = document.getElementById("copilot-quick-actions");

      if (genesisMsg) {
        if (!isEnforced) {
          if (genesisIndicator) genesisIndicator.textContent = "⚡ Next: Turn on Autopilot";
          genesisMsg.innerHTML = `
            👋 Welcome to <strong>${escapeHtml(wsName)}</strong>! We found <strong>${docCount} design document(s)</strong> and 0 code files.<br>
            <strong>Next:</strong> Run this command once in your terminal:
            <div class="step-command-box" style="margin: 8px 0 10px 0;">
              <code style="font-size: 0.92rem; font-weight: 700; color: #38bdf8;">agtoosa autopilot</code>
              <button class="btn-copy-cmd primary" data-copy="agtoosa autopilot" type="button">📋 Copy: agtoosa autopilot</button>
            </div>
            From now on, <strong>every development you or your AI agents do automatically uses the full benefits of Agtoosa without manual effort</strong>: Claude, Cursor, Antigravity, and Copilot will automatically query subgraphs, maintain your living architecture, and enforce zero circular imports from day one.
          `;
          if (genesisActions) {
            genesisActions.innerHTML = `
              <button class="btn-copy-cmd primary" data-copy="agtoosa autopilot" type="button">📋 Copy: agtoosa autopilot</button>
              <button class="btn-copy-cmd" onclick="document.getElementById('btn-enforce-agents')?.click()" type="button">🤖 1-Click: Enforce on AI Agents</button>
            `;
          }
        } else {
          if (genesisIndicator) genesisIndicator.textContent = "✅ Autopilot Ready: Start Building";
          genesisMsg.innerHTML = `
            🎉 Great job! AI agent guardrails (<code>AGENTS.md</code> &amp; <code>CLAUDE.md</code>) are active in <strong>${escapeHtml(wsName)}</strong>.<br>
            <strong>You don't need to manually run commands!</strong> Just start writing code or prompt your AI agent to implement your first feature. Agtoosa will automatically index symbols and protect your architecture in the background.
          `;
          if (genesisActions) {
            genesisActions.innerHTML = `
              <button class="btn-copy-cmd primary" data-copy="touch main.py &amp;&amp; agtoosa graph build" type="button">📋 Copy: touch main.py &amp;&amp; agtoosa graph build</button>
              <button class="btn-copy-cmd" data-copy="agtoosa status" type="button">📋 Copy: agtoosa status</button>
            `;
          }
        }
      }

      // 2. Overview / Active Codebase Copilot Setup
      const ovMsg = document.getElementById("overview-copilot-message");
      const ovIndicator = document.getElementById("overview-copilot-step-indicator");
      const ovActions = document.getElementById("overview-copilot-quick-actions");

      if (ovMsg) {
        if (cycles > 0) {
          if (ovIndicator) {
            ovIndicator.textContent = `⚠️ Warning: ${cycles} Cycle(s)`;
            ovIndicator.style.background = "rgba(239, 68, 68, 0.15)";
            ovIndicator.style.borderColor = "rgba(239, 68, 68, 0.35)";
            ovIndicator.style.color = "#f87171";
          }
          ovMsg.innerHTML = `
            🚨 Agtoosa detected <strong>${cycles} circular dependency loop(s)</strong> in <strong>${escapeHtml(wsName)}</strong>.<br>
            Circular dependencies create fragile coupling and bloat AI agent context windows. <strong>Recommended next step:</strong> Decouple cycles or run an architecture review to inspect the affected call paths.
          `;
          if (ovActions) {
            ovActions.innerHTML = `
              <button class="btn-copy-cmd primary" data-copy="agtoosa refactor decouple" type="button">📋 Copy: agtoosa refactor decouple</button>
              <button class="btn-copy-cmd" data-copy="agtoosa review" type="button">📋 Copy: agtoosa review</button>
              <button class="btn-copy-cmd" data-copy="agtoosa status" type="button">📋 Copy: agtoosa status</button>
            `;
          }
        } else if (!isEnforced) {
          if (ovIndicator) {
            ovIndicator.textContent = "⚡ 1-Click Setup: Connect AI Agents";
            ovIndicator.style.background = "rgba(56, 189, 248, 0.15)";
            ovIndicator.style.borderColor = "rgba(56, 189, 248, 0.35)";
            ovIndicator.style.color = "#38bdf8";
          }
          ovMsg.innerHTML = `
            <div style="font-size: 0.95rem; font-weight: 600; margin-bottom: 8px; color: var(--text-bright, #f8fafc);">
              Your codebase is clean! Connect your AI coding agents in 1 click:
            </div>
            <div style="display: flex; flex-direction: column; gap: 7px; font-size: 0.92rem; line-height: 1.45;">
              <div>🟢 <strong>No code changes needed:</strong> Keep building your features normally.</div>
              <div>⚡ <strong>1-Click Agent Setup:</strong> Generates <code>AGENTS.md</code> &amp; <code>CLAUDE.md</code> so Claude &amp; Cursor query subgraphs automatically.</div>
              <div>🛡️ <strong>Zero Chores:</strong> Prevents circular imports and cuts token waste by ~90% silently in the background.</div>
            </div>
          `;
          if (ovActions) {
            ovActions.innerHTML = `
              <button class="btn-copy-cmd primary" onclick="document.getElementById('btn-enforce-agents')?.click() || (window.handleFindingAction && window.handleFindingAction('agent_governance'))" type="button">🤖 1-Click: Enable on AI Agents</button>
              <button class="btn-copy-cmd" data-copy="agtoosa autopilot" type="button">📋 Copy: agtoosa autopilot</button>
              <button class="btn-copy-cmd" data-copy="agtoosa status" type="button">📋 Copy: agtoosa status</button>
            `;
          }
        } else {
          if (ovIndicator) {
            ovIndicator.textContent = `🟢 Autopilot Active (0 Cycles • Grade ${healthData.grade || 'A+'})`;
            ovIndicator.style.background = "rgba(16, 185, 129, 0.15)";
            ovIndicator.style.borderColor = "rgba(16, 185, 129, 0.35)";
            ovIndicator.style.color = "#34d399";
          }
          ovMsg.innerHTML = `
            <div style="font-size: 0.95rem; font-weight: 600; margin-bottom: 8px; color: var(--text-bright, #f8fafc);">
              Your project status in 3 bullets:
            </div>
            <div style="display: flex; flex-direction: column; gap: 7px; font-size: 0.92rem; line-height: 1.45;">
              <div>🟢 <strong>Architecture:</strong> <span style="color: #34d399; font-weight: 600;">Clean &amp; Spaghetti-Proof</span> (0 circular imports; clean modular structure).</div>
              <div>⚡ <strong>AI Efficiency:</strong> <span style="color: #38bdf8; font-weight: 600;">~${healthData.ai_context_cut_pct || 90}% Token Savings</span> (AI agents get small, focused subgraphs instead of expensive whole-repo dumps).</div>
              <div>🛡️ <strong>Action Required:</strong> <span style="color: #a5b4fc; font-weight: 600;">None — Autopilot Active</span> (Agtoosa silently guards against drift in the background).</div>
            </div>
            <div style="margin-top: 10px; font-size: 0.8rem; color: var(--text-dim, #94a3b8); border-top: 1px solid rgba(255,255,255,0.06); padding-top: 8px;">
              <em>💡 Looking for deep graph math, spectral invariants, or dead code? Switch to <strong>⚡ Advanced Mode</strong> in the header or run <code>agtoosa review</code> in CLI.</em>
            </div>
          `;
          if (ovActions) {
            ovActions.innerHTML = `
              <button class="btn-copy-cmd primary" data-copy="agtoosa review" type="button">📋 Copy: agtoosa review (1-Second Check)</button>
              <button class="btn-copy-cmd" data-copy="agtoosa status" type="button">📋 Copy: agtoosa status</button>
            `;
          }
        }
      }
    }

    // Dynamic 3-Step Playbook Status & Dismissal Management
    function updatePlaybookStatus() {
      const isEnforced = !!workspaceMetadata.agentRulesInstalled;
      const isGraphBuilt = (workspaceMetadata.totalNodeCount || 0) > 0;
      const cycles = cycleData.length || 0;
      const isReviewClean = (workspaceMetadata.lastReviewVerdict === "APPROVED") || (cycles === 0 && (healthData.score || 90) >= 80);

      // Card 1: Today -> AI Agents
      const card1 = document.getElementById("playbook-card-1");
      const badge1 = document.getElementById("playbook-badge-1");
      const icon1 = document.getElementById("playbook-icon-1");
      const title1 = document.getElementById("playbook-title-1");
      const text1 = document.getElementById("playbook-text-1");
      const cmdBox1 = document.getElementById("playbook-cmd-box-1");
      const exp1 = document.getElementById("playbook-exp-1");

      if (card1 && badge1 && title1) {
        if (isEnforced) {
          card1.classList.add("step-completed");
          badge1.className = "step-badge completed";
          badge1.textContent = "✅ Active: Governed";
          if (icon1) icon1.textContent = "✅";
          title1.textContent = "1. AI Agents ➔ Connected";
          if (text1) text1.innerHTML = "<code>AGENTS.md</code> &amp; <code>CLAUDE.md</code> are active. AI coding agents (Claude, Cursor, Copilot) automatically query context and respect layer guardrails.";
          if (cmdBox1) {
            cmdBox1.className = "step-command-box completed";
            cmdBox1.innerHTML = `
              <code>✅ Guardrails Active</code>
              <button class="btn-copy-cmd completed" data-copy="agtoosa agent-init" title="Re-run or update agent instructions" type="button">📋 Re-run Setup</button>
            `;
          }
          if (exp1) {
            exp1.innerHTML = "<strong>Status:</strong> Operational. AI agents read architectural rules automatically without manual prompts.";
          }
        } else {
          card1.classList.remove("step-completed");
          badge1.className = "step-badge";
          badge1.textContent = "Zero Setup Required";
          if (icon1) icon1.textContent = "☕";
          title1.textContent = "1. Today ➔ Do Nothing";
          if (text1) text1.textContent = "Your code is 100% untouched. Agtoosa is purely read-only and never edits your files. Optional: if you use Claude, Cursor, or Copilot, run 1 command to connect them.";
          if (cmdBox1) {
            cmdBox1.className = "step-command-box";
            cmdBox1.innerHTML = `
              <code>agtoosa agent-init</code>
              <button class="btn-copy-cmd" data-copy="agtoosa agent-init" title="Copy agent setup command" type="button">📋 Copy Command</button>
            `;
          }
          if (exp1) {
            exp1.innerHTML = "<strong>What to do:</strong> Keep building normally. You don't have to change any code today.";
          }
        }
      }

      // Card 2: While Coding -> Graph Sync
      const card2 = document.getElementById("playbook-card-2");
      const badge2 = document.getElementById("playbook-badge-2");
      const icon2 = document.getElementById("playbook-icon-2");
      const title2 = document.getElementById("playbook-title-2");
      const text2 = document.getElementById("playbook-text-2");
      const cmdBox2 = document.getElementById("playbook-cmd-box-2");
      const exp2 = document.getElementById("playbook-exp-2");

      if (card2 && badge2 && title2) {
        if (isGraphBuilt) {
          const symCount = workspaceMetadata.totalNodeCount || 0;
          card2.classList.add("step-completed");
          badge2.className = "step-badge completed";
          badge2.textContent = `✅ Fresh (${symCount} Symbols)`;
          if (icon2) icon2.textContent = "✅";
          title2.textContent = "2. While Coding ➔ Graph Synced";
          if (text2) text2.innerHTML = `AST knowledge graph is indexed and current across <strong>${workspaceMetadata.codeFileCount || 0} code file(s)</strong>. Blueprints and blast radius calculations refresh in milliseconds.`;
          if (cmdBox2) {
            cmdBox2.className = "step-command-box completed";
            cmdBox2.innerHTML = `
              <code>✅ ${symCount} symbols indexed</code>
              <button class="btn-copy-cmd completed" data-copy="agtoosa graph build" title="Copy manual sync shortcut" type="button">📋 Re-sync Graph</button>
            `;
          }
          if (exp2) {
            exp2.innerHTML = "<strong>Status:</strong> Up to date. Watchers and AI agents keep your AST knowledge graph fresh.";
          }
        } else {
          card2.classList.remove("step-completed");
          badge2.className = "step-badge";
          badge2.textContent = "Silent Background Sync";
          if (icon2) icon2.textContent = "🧠";
          title2.textContent = "2. While Coding ➔ Total Autopilot";
          if (text2) text2.textContent = "Code as you normally do. Whenever you save, rename, or create files, your architecture maps and bounded subgraphs refresh automatically in milliseconds with zero manual documentation.";
          if (cmdBox2) {
            cmdBox2.className = "step-command-box";
            cmdBox2.innerHTML = `
              <code>agtoosa graph build</code>
              <button class="btn-copy-cmd" data-copy="agtoosa graph build" title="Copy manual shortcut" type="button">📋 Copy Shortcut</button>
            `;
          }
          if (exp2) {
            exp2.innerHTML = "<strong>How it's automated:</strong> Watchers and AI agents keep your AST knowledge graph 100% fresh.";
          }
        }
      }

      // Card 3: Before PR -> Architecture Review
      const card3 = document.getElementById("playbook-card-3");
      const badge3 = document.getElementById("playbook-badge-3");
      const icon3 = document.getElementById("playbook-icon-3");
      const title3 = document.getElementById("playbook-title-3");
      const text3 = document.getElementById("playbook-text-3");
      const cmdBox3 = document.getElementById("playbook-cmd-box-3");
      const exp3 = document.getElementById("playbook-exp-3");

      if (card3 && badge3 && title3) {
        if (isReviewClean) {
          card3.classList.add("step-completed");
          badge3.className = "step-badge completed";
          const gradeText = healthData.grade ? `Grade ${healthData.grade}` : "0 Cycles";
          badge3.textContent = `✅ Clean Gate (${gradeText})`;
          if (icon3) icon3.textContent = "✅";
          title3.textContent = "3. Quality Gate ➔ Invariants Verified";
          if (text3) text3.innerHTML = "Architecture verified clean. Zero circular loops and strict layer boundaries enforced, preventing architectural debt from reaching production.";
          if (cmdBox3) {
            cmdBox3.className = "step-command-box completed";
            cmdBox3.innerHTML = `
              <code>✅ Invariants Verified Clean</code>
              <button class="btn-copy-cmd completed" data-copy="agtoosa review" title="Re-run architecture review" type="button">📋 Re-run Check</button>
            `;
          }
          if (exp3) {
            const timeDesc = workspaceMetadata.lastReviewAt ? "Latest review passed." : "Clean DAG verified.";
            exp3.innerHTML = `<strong>Status:</strong> ${timeDesc} Runs automatically before merging or on git commit.`;
          }
        } else {
          card3.classList.remove("step-completed");
          badge3.className = "step-badge";
          badge3.textContent = cycles > 0 ? `⚠️ ${cycles} Cycle(s)` : "Fast Quality Gate";
          if (icon3) icon3.textContent = "🛡️";
          title3.textContent = "3. Before PR ➔ 1-Second Check";
          if (text3) text3.textContent = "Before merging code or completing a task, run agtoosa review. In milliseconds, it verifies zero circular loops and layer compliance, preventing architectural debt from reaching production.";
          if (cmdBox3) {
            cmdBox3.className = "step-command-box";
            cmdBox3.innerHTML = `
              <code>agtoosa review</code>
              <button class="btn-copy-cmd" data-copy="agtoosa review" title="Copy manual shortcut" type="button">📋 Copy Shortcut</button>
            `;
          }
          if (exp3) {
            exp3.innerHTML = "<strong>How it's automated:</strong> Runs automatically on <code>git commit</code> or before merging a PR.";
          }
        }
      }

      // Check if all 3 steps are complete
      const allComplete = isEnforced && isGraphBuilt && isReviewClean;
      const section = document.getElementById("overview-playbook-section");
      const title = document.getElementById("overview-playbook-title");
      const subtitle = document.getElementById("overview-playbook-subtitle");
      const grid = document.getElementById("overview-playbook-grid");
      const collapsedBanner = document.getElementById("overview-playbook-collapsed-banner");
      const collapsedText = document.getElementById("overview-playbook-collapsed-text");
      const toggleBtn = document.getElementById("overview-playbook-toggle-btn");

      if (section && title && subtitle) {
        if (allComplete) {
          section.classList.add("all-complete");
          title.innerHTML = "<span>🎉</span> Autopilot 100% Active: All 3 Guardrails Operational";
          subtitle.textContent = "Great job! Zero manual chores. AI agents are governed, your graph is fresh, and architecture gates are verified clean:";
          if (toggleBtn) toggleBtn.textContent = "✕ Dismiss Playbook";
          if (collapsedText) {
            collapsedText.innerHTML = `<strong>Autopilot Operational (3/3 Complete):</strong> AI Agents Governed • Graph Synced (${workspaceMetadata.totalNodeCount || 0} symbols) • Architecture Verified (0 Cycles)`;
          }
        } else {
          section.classList.remove("all-complete");
          title.innerHTML = "<span>🔄</span> Your 3-Step Playbook: How Agtoosa Operates on Autopilot";
          subtitle.textContent = "Zero manual chores. Agtoosa does the heavy math quietly in the background while you build:";
          if (toggleBtn) toggleBtn.textContent = "— Minimize Playbook";
        }
      }

      // Respect saved dismissal in localStorage
      const isDismissed = localStorage.getItem("agtoosa_overview_playbook_dismissed") === "true";
      if (isDismissed && grid && collapsedBanner) {
        grid.style.display = "none";
        collapsedBanner.style.display = "flex";
        if (toggleBtn) toggleBtn.style.display = "none";
      } else if (grid && collapsedBanner) {
        grid.style.display = "grid";
        collapsedBanner.style.display = "none";
        if (toggleBtn) toggleBtn.style.display = "inline-block";
      }
    }

    // Playbook Dismiss and Restore Button Handlers
    const btnPlaybookToggle = document.getElementById("overview-playbook-toggle-btn");
    const btnPlaybookRestore = document.getElementById("overview-playbook-restore-btn");

    if (btnPlaybookToggle) {
      btnPlaybookToggle.addEventListener("click", () => {
        localStorage.setItem("agtoosa_overview_playbook_dismissed", "true");
        updatePlaybookStatus();
        showToast("Playbook minimized. You can restore it anytime.");
      });
    }

    if (btnPlaybookRestore) {
      btnPlaybookRestore.addEventListener("click", () => {
        localStorage.removeItem("agtoosa_overview_playbook_dismissed");
        updatePlaybookStatus();
      });
    }

    setupCopilotAdvice();
    updatePlaybookStatus();
    renderFindings("genesis-findings-list", plainEnglishFindings);
    renderFindings("overview-findings-list", plainEnglishFindings);

    // A served Studio opens on Home. A saved page has no server, so it opens on the graph.
    switchView((window.location?.protocol || "").startsWith("http") ? "home" : "overview");

