    // Agents (DEV-291): budget used, stop reasons and Run, above the live runs of runs_view.js.
    const agentsScreen = { timer: null, seen: "" };

    // One line says whether anything runs; each run's own state and reason are in the list below it.
    function renderAgents(box, data) {
      const state = runsNode(studioCard(box), "div", null, "card-row");
      const text = runsNode(state, "div");
      runsNode(text, "p", data.running ? "Agents are running." : "No agents are running.", "studio-headline");
      if (data.used.tokens || data.used.seconds) {
        runsNode(text, "p", `Used so far: ${data.used.tokens.toLocaleString()} tokens, ${Math.round(data.used.seconds)} seconds of agent time.`, "runs-meta");
      }
      if (!data.runnable.length) {
        if (data.running) return;
        runsNode(text, "p", "No approved story has open tasks. Plan one with your coding agent first.");
        copyButton(state, "Copy", "/ag-plan");
        return;
      }
      if (data.running) return;

      const list = runsNode(studioSection(box, "Ready to run"), "ul", null, "fact-list");
      data.runnable.forEach(item => {
        const row = studioRow(list, `${item.story} ${item.title}`);
        if (data.can_act) studioAction(row, `Run ${item.story}`, "run", item.story);
        else copyButton(row, "Copy", `agtoosa next auto --story ${item.story}`);
      });
    }

    async function refreshAgents() {
      clearTimeout(agentsScreen.timer);
      const panel = document.getElementById("view-runs");
      const box = document.getElementById("agents-content");
      if (!box || !panel || !panel.classList.contains("active") || !window.location.protocol.startsWith("http")) return;
      try {
        const res = await studioFetch("/api/studio/agents");
        if (res.ok) {
          const data = await res.json();
          const seen = JSON.stringify(data);
          if (seen !== agentsScreen.seen) {
            agentsScreen.seen = seen;
            box.textContent = "";
            renderAgents(box, data);
          }
        } else {
          // The runs list below says what to do when this page may not read agent data.
          box.textContent = "";
          agentsScreen.seen = "";
        }
      } catch (err) {
        console.debug("Could not refresh agents", err);
      }
      clearTimeout(agentsScreen.timer);
      agentsScreen.timer = setTimeout(refreshAgents, STUDIO_POLL_MS);
    }
