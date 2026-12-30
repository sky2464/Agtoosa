    // Agent runs (DEV-297). Much of this data was written by agents, so everything goes in through
    // textContent: nothing here assigns markup. The screen only shows; approving, merging and
    // dispatching stay with a person at a terminal.
    const RUNS_POLL_MS = 3000;
    const runsScreen = { timer: null, openRun: "", listSeen: "", detailSeen: "" };

    function runsNode(parent, tag, text, className) {
      const node = document.createElement(tag);
      if (className) node.className = className;
      if (text !== undefined && text !== null) node.textContent = String(text);
      parent.appendChild(node);
      return node;
    }

    function runsUsage(row) {
      const parts = [row.state, row.agent || "no agent yet", `${row.attempts} attempt(s)`,
        `${Math.round(row.seconds)}s`, `${row.tokens} tokens`];
      return parts.join(" · ");
    }

    function runsSwitches(parent, row) {
      row.switches.forEach(s => runsNode(parent, "div", `Fallback: ${s.from} → ${s.to} (${s.reason})`, "runs-meta"));
    }

    function runsCommand(parent, label, command) {
      if (!command) return;
      const line = runsNode(parent, "div", null, "runs-meta");
      runsNode(line, "span", label + " ");
      runsNode(line, "code", command, "runs-command");
    }

    function renderRunList(data) {
      const list = document.getElementById("runs-list");
      list.textContent = "";
      runsNode(list, "p", data.running ? "A dispatch is running." : "No dispatch is running.", "runs-meta");

      if (data.decisions.length) {
        const card = runsNode(list, "div", null, "runs-card");
        runsNode(card, "h3", "Waiting for you");
        data.decisions.forEach(d => {
          runsNode(card, "p", d.question);
          runsCommand(card, "Run:", d.command);
        });
      }

      data.stories.forEach(story => {
        const card = runsNode(list, "div", null, "runs-card");
        runsNode(card, "h3", `${story.story}: ${story.title}`);
        runsNode(card, "div", `Status: ${story.status}`, "runs-meta");
        const approval = story.approval;
        if (approval) {
          const unsigned = approval.required ? `Spec not approved (${approval.reason})` : "No signature needed";
          runsNode(card, "div", approval.approved ? "Spec approved" : unsigned, "runs-meta");
          runsCommand(card, "Next, in a terminal:", approval.command);
        }
        runsCommand(card, "A dispatch died. Recover with:", story.recover_command);
        story.units.forEach(unit => {
          const button = runsNode(card, "button", null, "runs-unit");
          button.type = "button";
          runsNode(button, "strong", `${unit.unit} ${unit.title}`);
          runsNode(button, "div", runsUsage(unit), "runs-meta");
          runsSwitches(button, unit);
          if (unit.run_id) button.addEventListener("click", () => openRun(unit.run_id));
          else button.disabled = true;
          unit.earlier.forEach(old => {
            const link = runsNode(card, "button", `Earlier run of ${unit.unit}: ${old.state}`, "runs-unit runs-meta");
            link.type = "button";
            link.addEventListener("click", () => openRun(old.run_id));
          });
        });
      });
      if (!data.stories.length) runsNode(list, "p", "No agent runs yet.", "runs-meta");
    }

    function runsBlock(parent, title, file, empty) {
      runsNode(parent, "h3", title + (file.truncated ? " (cut to fit)" : ""));
      runsNode(parent, "pre", file.text || empty, "runs-text");
    }

    function renderRunDetail(run) {
      const box = document.getElementById("runs-detail");
      box.textContent = "";
      const card = runsNode(box, "div", null, "runs-card");
      runsNode(card, "h3", `${run.story} ${run.unit}`);
      runsNode(card, "div", run.run_id, "runs-meta");
      runsNode(card, "div", runsUsage(run), "runs-meta");
      runsNode(card, "div", run.branch, "runs-meta");
      if (run.summary) runsNode(card, "p", run.summary);
      runsSwitches(card, run);

      const pending = run.unfinished ? "Written when the run ends." : "None recorded.";
      runsNode(card, "h3", "Test and gate results");
      if (!run.checks.length) runsNode(card, "div", run.unfinished ? pending : "Not recorded. See the log.", "runs-meta");
      run.checks.forEach(c => {
        const where = c.stage === "merged" ? "after merging" : "in the run";
        runsNode(card, "div", `${c.ok ? "✅" : "❌"} ${c.name}, attempt ${c.attempt}, ${where}: ${c.ok ? "passed" : "failed"}`);
      });
      runsNode(card, "h3", "Changed files");
      if (!run.files.length) runsNode(card, "div", pending, "runs-meta");
      run.files.forEach(f => runsNode(card, "div", f, "runs-meta"));
      runsBlock(card, "Handoff note", run.handoff, run.unfinished ? pending : "No note: only runs that did not pass leave one.");
      runsBlock(card, "Diff", run.diff, pending);
      runsBlock(card, "Log", run.log, pending);
    }

    function runsNotice(text) {
      const list = document.getElementById("runs-list");
      list.textContent = "";
      runsNode(list, "p", text, "runs-meta");
      document.getElementById("runs-detail").textContent = "";
      runsScreen.listSeen = runsScreen.detailSeen = "";
    }

    async function loadRunDetail() {
      const id = runsScreen.openRun;
      if (!id) return;
      const res = await studioFetch(`/api/runs/${encodeURIComponent(id)}`);
      if (!res.ok || id !== runsScreen.openRun) return;
      const run = await res.json();
      // An unchanged run is left alone, so reading and scrolling are not interrupted.
      const seen = JSON.stringify({ ...run, seconds: 0 });
      if (seen !== runsScreen.detailSeen) {
        runsScreen.detailSeen = seen;
        renderRunDetail(run);
      }
    }

    function openRun(id) {
      runsScreen.openRun = id;
      runsScreen.detailSeen = "";
      loadRunDetail().catch(err => console.debug("Could not open the run", err));
    }

    async function refreshRuns() {
      clearTimeout(runsScreen.timer);
      const panel = document.getElementById("view-runs");
      if (!panel || !panel.classList.contains("active")) return;
      try {
        const res = await studioFetch("/api/runs");
        if (res.status === 401) {
          runsNotice("Open the link Studio printed when it started to see agent runs.");
        } else if (res.ok) {
          const data = await res.json();
          const seen = JSON.stringify(data);
          if (seen !== runsScreen.listSeen) {
            runsScreen.listSeen = seen;
            renderRunList(data);
          }
          await loadRunDetail();
        }
      } catch (err) {
        console.debug("Could not refresh agent runs", err);
      }
      clearTimeout(runsScreen.timer);
      runsScreen.timer = setTimeout(refreshRuns, RUNS_POLL_MS);
    }

    // The view is switched first, then asked to fill itself.
    function showRuns() {
      refreshRuns();
    }

    async function offerRunsTab() {
      // A saved page has no server, and a read-only scan Studio has no run endpoints.
      if (!window.location.protocol.startsWith("http")) return;
      try {
        const res = await studioFetch("/api/studio/session");
        if (!res.ok) return;
        const tab = document.getElementById("tab-runs");
        const session = await res.json();
        if (tab) tab.hidden = !session.runs;
        if (session.read_only) showGraphOnly();
      } catch (err) {
        console.debug("Studio session check failed", err);
      }
    }

    offerRunsTab();
