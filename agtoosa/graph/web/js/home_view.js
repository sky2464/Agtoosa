    // Studio's own screens (DEV-291): shared helpers and Home. Project text goes in through
    // textContent only (runsNode), so nothing a spec says can run as markup.
    const STUDIO_POLL_MS = 3000;
    const studioScreen = { view: "", timer: null, seen: "" };
    const STUDIO_SCREENS = { home: "/api/studio/home", specs: "/api/studio/specs", plan: "/api/studio/plan" };

    function studioCard(parent, title) {
      const card = runsNode(parent, "section", null, "runs-card");
      if (title) runsNode(card, "h2", title, "studio-card-title");
      return card;
    }

    // What a review says, in one place (DEV-426). Only "passed" may look good: a review that is blocked,
    // has warnings, is missing, or no longer matches the code never reads as a pass.
    const REVIEW_STATES = {
      passed: { tone: "ok", title: "Review passed", text: "The last review found no problems." },
      warning: { tone: "warn", title: "Review has warnings", text: "Look at these before you merge." },
      blocked: { tone: "bad", title: "Review blocked", text: "Fix this before you merge." },
      outdated: { tone: "warn", title: "Review is out of date", text: "The code changed after the last review." },
      unknown: { tone: "warn", title: "Review needs to run again", text: "Studio cannot tell whether the last review still fits the code." },
      missing: { tone: "none", title: "Not reviewed yet", text: "No review has been saved for this project." }
    };

    function reviewStatus(review) {
      const state = review && Object.hasOwn(REVIEW_STATES, review.state) ? review.state : (review ? "unknown" : "missing");
      return { state, ...REVIEW_STATES[state] };
    }

    function copyButton(parent, label, command) {
      const button = runsNode(parent, "button", null, "btn-copy-cmd");
      button.type = "button";
      button.setAttribute("data-copy", command);
      runsNode(button, "code", command);
      runsNode(button, "span", label || "Copy");
      return button;
    }

    function renderReviewStatus(parent, review) {
      const status = reviewStatus(review);
      const card = runsNode(parent, "section", null, `status-card tone-${status.tone}`);
      card.setAttribute("role", "status");
      runsNode(card, "span", null, `icon icon-${status.tone}`).setAttribute("aria-hidden", "true");
      const body = runsNode(card, "div", null, "status-body");
      runsNode(body, "h2", status.title, "status-title");
      runsNode(body, "p", status.text);
      if (review?.at && status.state !== "missing") {
        runsNode(body, "p", `Last run ${String(review.at).slice(0, 16).replace("T", " at ")}`, "runs-meta");
      }
      if (status.state !== "passed") copyButton(card, "Copy", "agtoosa review");
      return card;
    }

    function renderHome(box, data) {
      workspaceMetadata.review = data.graph?.review;
      renderReviewStatus(box, data.graph?.review);

      const step = studioCard(box, "Next step");
      const next = data.next || {};
      runsNode(step, "p", next.story ? `${next.story} ${next.title || ""}` : "Nothing is being built", "studio-headline");
      runsNode(step, "p", next.reason || "Nothing to do yet.");
      if (next.command) runsCommand(step, "Run:", next.command.join(" "));

      const open = studioCard(box, "Open work");
      const work = data.open || [];
      if (!work.length) runsNode(open, "p", "No open stories.", "runs-meta");
      const list = runsNode(open, "ol", null, "studio-list");
      work.forEach(item => {
        const row = runsNode(list, "li", `${item.story} ${item.title}`);
        runsNode(row, "div", item.needs_spec ? "Needs a spec" : `${item.done} of ${item.total} tasks done`, "runs-meta");
      });

      const forecast = data.forecast || {};
      const when = studioCard(box, "Forecast");
      if (forecast.status === "ready") {
        runsNode(when, "p", `50% by ${forecast.finish_50} · 80% by ${forecast.finish_80}`, "studio-headline");
        runsNode(when, "div", `From ${forecast.samples} finished stories.`, "runs-meta");
      } else {
        runsNode(when, "p", forecast.message || "Not enough history for a forecast yet.", "runs-meta");
      }

      const graph = data.graph || {};
      if (!graph.built) runsNode(studioCard(box, "Code graph"), "p", "The code graph is not built yet. Run: agtoosa graph build", "runs-meta");

      const agents = studioCard(box, "Running agents");
      runsNode(agents, "p", data.running ? `${data.running} running.` : "No agents are running.",
        data.running ? "studio-headline" : "runs-meta");

      const waiting = studioCard(box, "Waiting for you");
      if (!data.waiting) runsNode(waiting, "p", "Nothing is waiting for a decision.", "runs-meta");
      else if (!data.decisions.length) runsNode(waiting, "p", `${data.waiting} waiting. Open Studio's printed link to read them.`);
      data.decisions.forEach(question => runsNode(waiting, "p", question));
    }

    function studioNotice(box, text) {
      box.textContent = "";
      runsNode(box, "p", text, "runs-meta");
      studioScreen.seen = "";
    }

    async function refreshStudio() {
      clearTimeout(studioScreen.timer);
      const view = studioScreen.view;
      const box = document.getElementById(`${view}-content`);
      const panel = document.getElementById(`view-${view}`);
      if (!box || !panel || !panel.classList.contains("active")) return;
      if (!window.location.protocol.startsWith("http")) {
        studioNotice(box, "This screen is live only. Start it with: agtoosa graph view --serve --open");
        return;
      }
      try {
        const res = await studioFetch(STUDIO_SCREENS[view]);
        if (view !== studioScreen.view) return;
        if (!res.ok) {
          studioNotice(box, "Studio could not load this screen.");
        } else {
          const data = await res.json();
          const seen = view + JSON.stringify(data);
          // An unchanged screen is left alone, so keyboard focus and scrolling are not lost.
          if (seen !== studioScreen.seen) {
            studioScreen.seen = seen;
            box.textContent = "";
            ({ home: renderHome, specs: renderSpecs, plan: renderPlan })[view](box, data);
          }
        }
      } catch (err) {
        console.debug("Could not refresh the screen", err);
      }
      clearTimeout(studioScreen.timer);
      studioScreen.timer = setTimeout(refreshStudio, STUDIO_POLL_MS);
    }

    // A scan has a graph but no plan, specs or agents, so its Studio offers only the graph.
    function showGraphOnly() {
      Object.keys(STUDIO_SCREENS).forEach(view => {
        const tab = document.getElementById(`tab-${view}`);
        if (tab) tab.hidden = true;
      });
      if (studioScreen.view) switchView("overview");
    }

    function showStudioScreen(view) {
      studioScreen.view = view;
      studioScreen.seen = "";
      refreshStudio();
    }

    // Approve and Run. The server refuses both without a person's session; the page only asks.
    async function studioAct(action, story, button, message) {
      button.disabled = true;
      message.textContent = "Working…";
      try {
        const res = await studioFetch(`/api/studio/${action}`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ story })
        });
        const data = await res.json();
        message.textContent = res.ok
          ? (action === "approve" ? `${story} approved by ${data.approved_by}.` : `${story} started.`)
          : (data.error || "Refused.");
        if (!res.ok) button.disabled = false;
      } catch (err) {
        message.textContent = "Studio did not answer.";
        button.disabled = false;
      }
    }

    function studioAction(parent, label, action, story) {
      const button = runsNode(parent, "button", label, "studio-button");
      button.type = "button";
      const message = runsNode(parent, "div", "", "runs-meta");
      message.setAttribute("role", "status");
      button.addEventListener("click", () => studioAct(action, story, button, message));
    }
