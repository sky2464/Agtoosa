    // Specs (DEV-291): find a story on the left, read its criteria, proof and drift beside it, and Approve.
    const SPECS_SHOWN = 30;
    const specsScreen = { query: "", show: "", chosen: "", limit: SPECS_SHOWN, data: null };

    // Spec text may hold `code` and **bold**. Both are built from text nodes, never from markup.
    function specText(parent, tag, text, className) {
      const node = runsNode(parent, tag, null, className);
      String(text || "").split(/(`[^`]+`|\*\*[^*]+\*\*)/).filter(Boolean).forEach(part => {
        if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) runsNode(node, "code", part.slice(1, -1));
        else if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) runsNode(node, "strong", part.slice(2, -2));
        else runsNode(node, "span", part);
      });
      return node;
    }

    function plainSpecText(text) {
      return String(text || "").replace(/[`*]/g, "");
    }

    function allSpecs(data) {
      const waiting = (data.needs_spec || []).map(s => ({ ...s, criteria: [], drift: [], approval: null, open: true, done: 0, total: 0 }));
      return [...data.stories.filter(s => s.open), ...waiting, ...data.stories.filter(s => !s.open)];
    }

    function specState(spec) {
      if (spec.needs_spec) return "Needs a spec";
      if (!spec.open) return "Done";
      return spec.total ? `${spec.done} of ${spec.total} done` : "Open";
    }

    function matchingSpecs(stories) {
      const words = specsScreen.query.toLowerCase().split(/\s+/).filter(Boolean);
      return stories.filter(s => {
        if (specsScreen.show !== "all" && (specsScreen.show === "open") !== Boolean(s.open)) return false;
        const text = `${s.story} ${plainSpecText(s.title)}`.toLowerCase();
        return words.every(word => text.includes(word));
      });
    }

    function renderSpecs(box, data) {
      specsScreen.data = data;
      const stories = allSpecs(data);
      if (!stories.length) {
        runsNode(studioCard(box), "p", data.empty);
        return;
      }
      const open = stories.filter(s => s.open).length;
      if (!specsScreen.show) specsScreen.show = open ? "open" : "all";

      const tools = runsNode(box, "div", null, "spec-tools");
      const filter = runsNode(tools, "input");
      filter.type = "search";
      filter.placeholder = "Filter by title or ID";
      filter.setAttribute("aria-label", "Filter by title or ID");
      filter.value = specsScreen.query;
      const tabs = runsNode(tools, "div", null, "segmented");
      tabs.setAttribute("role", "group");
      tabs.setAttribute("aria-label", "Which stories to show");

      const columns = runsNode(box, "div", null, "spec-columns");
      const list = runsNode(columns, "div");
      const detail = runsNode(columns, "section", null, "spec-detail");
      detail.tabIndex = -1;
      const draw = () => drawSpecs(list, detail, stories);

      const buttons = [["open", `Open ${open}`], ["done", `Done ${stories.length - open}`], ["all", `All ${stories.length}`]].map(([show, label]) => {
        const button = runsNode(tabs, "button", label);
        button.type = "button";
        button.setAttribute("aria-pressed", String(specsScreen.show === show));
        button.addEventListener("click", () => {
          specsScreen.show = show;
          specsScreen.limit = SPECS_SHOWN;
          buttons.forEach(b => b.setAttribute("aria-pressed", String(b === button)));
          draw();
        });
        return button;
      });
      filter.addEventListener("input", () => {
        specsScreen.query = filter.value;
        specsScreen.limit = SPECS_SHOWN;
        draw();
      });
      draw();
    }

    function drawSpecs(list, detail, stories) {
      list.textContent = "";
      const found = matchingSpecs(stories);
      if (!found.length) {
        detail.textContent = "";
        runsNode(list, "p", specsScreen.query ? "No story matches." : "No stories here.", "studio-lead");
        return;
      }
      if (!found.some(s => s.story === specsScreen.chosen)) specsScreen.chosen = found[0].story;
      const rows = runsNode(list, "div", null, "spec-list");
      const items = found.slice(0, specsScreen.limit).map(spec => {
        const item = runsNode(rows, "button", null, "spec-item");
        item.type = "button";
        item.setAttribute("aria-current", String(spec.story === specsScreen.chosen));
        runsNode(item, "span", spec.story, "spec-id");
        runsNode(item, "span", plainSpecText(spec.title));
        runsNode(item, "span", specState(spec), "runs-meta");
        item.addEventListener("click", () => {
          specsScreen.chosen = spec.story;
          items.forEach(other => other.setAttribute("aria-current", String(other === item)));
          drawSpec(detail, spec);
          // On a narrow screen the details are under the list, so go to them.
          if (window.matchMedia?.("(max-width: 899px)").matches) detail.scrollIntoView();
          detail.focus({ preventScroll: true });
        });
        return item;
      });
      const more = found.length - specsScreen.limit;
      if (more > 0) {
        const button = runsNode(rows, "button", `${more} more. Show ${Math.min(more, SPECS_SHOWN)}`, "spec-item spec-more");
        button.type = "button";
        button.addEventListener("click", () => {
          specsScreen.limit += SPECS_SHOWN;
          drawSpecs(list, detail, stories);
        });
      }
      drawSpec(detail, found.find(s => s.story === specsScreen.chosen));
    }

    function drawSpec(detail, spec) {
      detail.textContent = "";
      const card = studioCard(detail);
      specText(card, "h2", `${spec.story} ${spec.title}`);
      const chips = runsNode(card, "div", null, "chips");
      const status = String(spec.status || "").replace(/^[^A-Za-z]+/, "").trim();
      if (!spec.needs_spec && status) runsNode(chips, "span", status, "badge");
      if (spec.total) runsNode(chips, "span", `${spec.done} of ${spec.total} tasks done`, "badge");

      if (spec.needs_spec) {
        const row = runsNode(card, "div", null, "card-row");
        runsNode(row, "p", "This story is planned but has no spec yet. Ask your coding agent to write it.");
        copyButton(row, "Copy", `/ag-plan ${spec.story}`);
        return;
      }
      spec.drift.forEach(message => {
        const row = runsNode(card, "p", null, "note");
        runsNode(row, "span", null, "icon icon-warn").setAttribute("aria-hidden", "true");
        specText(row, "span", `Code and spec disagree: ${message}`);
      });
      if (spec.approval) {
        const unsigned = spec.approval.required || spec.approval.problem ? `Not approved (${spec.approval.reason})` : "No signature needed";
        runsNode(card, "p", spec.approval.approved ? `Approved by ${spec.approval.approver}` : unsigned, "runs-meta");
      }
      if (spec.approval && !spec.approval.ready && spec.done < spec.total) {
        if (specsScreen.data.can_act) studioAction(card, `Approve ${spec.story}`, "approve", spec.story);
        else {
          const row = runsNode(card, "div", null, "card-row");
          runsNode(row, "p", "This page can only show. A person approves it in a terminal:");
          copyButton(row, "Copy", `agtoosa spec approve ${spec.story}`);
        }
      }

      runsNode(card, "h3", "Acceptance criteria");
      if (!spec.criteria.length) {
        runsNode(card, "p", "None written yet.", "runs-meta");
        return;
      }
      const list = runsNode(card, "ul", null, "criteria-list");
      spec.criteria.forEach(c => {
        const row = runsNode(list, "li");
        runsNode(row, "span", c.id, "criteria-id");
        specText(row, "span", c.text);
        const proof = runsNode(row, "span", null, "runs-meta");
        runsNode(proof, "span", null, `icon icon-${c.proof.length ? "ok" : "none"}`).setAttribute("aria-hidden", "true");
        runsNode(proof, "span", c.proof.length ? `Tested in ${c.proof.join(", ")}` : "No test names it");
      });
    }
