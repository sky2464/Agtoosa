    // Agents (DEV-291): budget used, stop reasons and Run, above the live runs of runs_view.js.
    const agentsScreen = { timer: null, seen: "" };

    function renderAgents(box, data) {
      const used = studioCard(box, "Budget used");
      runsNode(used, "p", `${data.used.tokens} tokens · ${data.used.seconds}s of agent time`);

      const stopped = studioCard(box, "Stopped");
      if (!data.stopped.length) runsNode(stopped, "p", "No run has stopped short.", "runs-meta");
      data.stopped.forEach(s => runsNode(stopped, "p", `${s.story} ${s.unit}: ${s.state}. ${s.reason}`));

      const start = studioCard(box, "Ready to run");
      if (!data.runnable.length) runsNode(start, "p", "No build-ready story has open tasks.", "runs-meta");
      data.runnable.forEach(item => {
        runsNode(start, "p", `${item.story} ${item.title}`);
        if (data.running) runsNode(start, "div", "A dispatch is running.", "runs-meta");
        else if (data.can_act) studioAction(start, `Run ${item.story}`, "run", item.story);
        else runsNode(start, "div", `View only. A person can run: agtoosa next auto --story ${item.story}`, "runs-meta");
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
        }
      } catch (err) {
        console.debug("Could not refresh agents", err);
      }
      clearTimeout(agentsScreen.timer);
      agentsScreen.timer = setTimeout(refreshAgents, STUDIO_POLL_MS);
    }
