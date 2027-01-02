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

    // The command that helps with each kind of finding; anything else is checked by reviewing again.
    const REVIEW_HELP = { STALE_GRAPH: "agtoosa graph build", CYCLE: "agtoosa refactor decouple" };
    const REASONS_SHOWN = 5;

    function reviewReasons(review) {
      const worst = (review?.reasons || []).filter(r => r.severity !== "INFO");
      return worst.sort((a, b) => (b.severity === "ERROR") - (a.severity === "ERROR"));
    }

    function renderReviewStatus(parent, review) {
      const status = reviewStatus(review);
      const card = runsNode(parent, "section", null, `status-card tone-${status.tone}`);
      card.setAttribute("role", "status");
      runsNode(card, "span", null, `icon icon-${status.tone}`).setAttribute("aria-hidden", "true");
      const body = runsNode(card, "div", null, "status-body");
      runsNode(body, "h2", status.title, "status-title");
      runsNode(body, "p", status.text);

      const commands = new Set();
      if (status.state === "blocked" || status.state === "warning") {
        const reasons = reviewReasons(review);
        const list = reasons.length ? runsNode(body, "ul", null, "studio-list") : null;
        reasons.slice(0, REASONS_SHOWN).forEach(reason => {
          const item = runsNode(list, "li", reason.message);
          if (reason.path && !String(reason.message).includes(reason.path)) runsNode(item, "div", reason.path, "runs-meta");
          if (Object.hasOwn(REVIEW_HELP, reason.category)) commands.add(REVIEW_HELP[reason.category]);
        });
        if (reasons.length > REASONS_SHOWN) runsNode(body, "p", `${reasons.length - REASONS_SHOWN} more. Run the review to see them all.`, "runs-meta");
        if (!reasons.length) runsNode(body, "p", "This review did not save its reasons. Run it again to see them.");
      }
      if (review?.at && status.state !== "missing") {
        runsNode(body, "p", `Last run ${String(review.at).slice(0, 16).replace("T", " at ")}`, "runs-meta");
      }
      if (status.state !== "passed") {
        commands.add("agtoosa review");
        const actions = runsNode(card, "div", null, "status-actions");
        commands.forEach(command => copyButton(actions, "Copy", command));
      }
      return card;
    }

    function studioSection(parent, title) {
      const section = runsNode(parent, "section", null, "studio-section");
      runsNode(section, "h2", title);
      return section;
    }

    function studioRow(list, label, note, value) {
      const row = runsNode(list, "li", null, "fact-row");
      const name = runsNode(row, "span", label, "fact-label");
      if (note) runsNode(name, "small", note, "runs-meta");
      if (value) runsNode(row, "span", value, "fact-value");
      return row;
    }

    // One next action: a terminal command when there is one, otherwise the command for the coding agent.
    function nextAction(next) {
      if (next.command?.length) return { where: "Run this in a terminal.", command: next.command.join(" ") };
      return { where: "Give this to your coding agent.", command: next.skill || "/ag-plan" };
    }

    function taskText(item) {
      if (item.needs_spec) return "Needs a spec";
      if (item.total && item.done === item.total) return "All tasks done, not shipped yet";
      return item.total ? `${item.done} of ${item.total} tasks done` : "No tasks yet";
    }

    // The reason is shared with the command line, where it also tells an agent which box to tick.
    function homeReason(reason) {
      return String(reason)
        .replace(/^Ready with the longest remaining dependent chain \([^)]*\): [^.]*\. /, "")
        .replace(/ Tick it in \S+ when it lands\./, "")
        .replace("the last review was APPROVED", "the review passed")
        .replace(/\b1 (task|finding)\(s\)/, "1 $1").replace(/(task|finding)\(s\)/g, "$1s");
    }

    // Shipping is only the next step while the review still holds, so Home never argues with its own status.
    function homeStep(next, review) {
      if (next.command?.[1] !== "ship" || reviewStatus(review).state === "passed") return next;
      return { ...next, command: ["agtoosa", "review"], reason: "All tasks are done. It needs a review that passes before you ship it." };
    }

    function renderHome(box, data) {
      workspaceMetadata.review = data.graph?.review;
      renderReviewStatus(box, data.graph?.review);

      const next = homeStep(data.next || {}, data.graph?.review);
      const step = studioCard(studioSection(box, "Next step"));
      const row = runsNode(step, "div", null, "card-row");
      const what = runsNode(row, "div");
      runsNode(what, "p", next.story ? `${next.story} ${next.title || ""}` : "Nothing is being built. Plan your next story.", "studio-headline");
      const action = nextAction(next);
      if (next.story && next.reason) runsNode(what, "p", homeReason(next.reason));
      runsNode(what, "p", action.where, "runs-meta");
      copyButton(row, "Copy", action.command);

      const graph = data.graph || {};
      if (!graph.built) {
        const build = runsNode(studioCard(box), "div", null, "card-row");
        runsNode(build, "p", "The code graph is not built yet.");
        copyButton(build, "Copy", "agtoosa graph build");
      }

      const work = data.open || [];
      if (work.length) {
        const list = runsNode(studioSection(box, "Open stories"), "ol", null, "fact-list");
        work.forEach(item => studioRow(list, `${item.story} ${item.title}`, "", taskText(item)));
      }

      if (data.decisions?.length) {
        const waiting = runsNode(studioSection(box, "Waiting for you"), "ul", null, "fact-list");
        data.decisions.forEach(question => studioRow(waiting, question));
      }

      if (data.recent?.length) {
        const list = runsNode(studioSection(box, "Recently shipped"), "ul", null, "fact-list");
        data.recent.forEach(item => studioRow(list, `${item.story} ${item.title}`, "", item.day));
      }

      const agents = data.running ? `${data.running} agents running.` : "No agents running.";
      const held = data.waiting ? `${data.waiting} decisions are waiting for you. Open Studio's printed link to read them.` : "Nothing is waiting for you.";
      runsNode(box, "p", data.decisions?.length ? agents : `${agents} ${held}`, "studio-lead");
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
