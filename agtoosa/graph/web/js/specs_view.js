    // Specs (DEV-291): criteria, proof and drift for each story, and Approve.
    function renderSpecs(box, data) {
      if (!data.stories.length) {
        runsNode(box, "p", data.empty, "runs-meta");
        return;
      }
      data.stories.forEach(spec => {
        const card = studioCard(box, `${spec.story}: ${spec.title}`);
        runsNode(card, "div", `Status: ${spec.status || "unmarked"} · ${spec.done}/${spec.total} tasks done`, "runs-meta");
        if (spec.approval) {
          const unsigned = spec.approval.required || spec.approval.problem ?
            `Not approved (${spec.approval.reason})` : "No signature needed";
          runsNode(card, "div", spec.approval.approved ? `Approved by ${spec.approval.approver}` : unsigned, "runs-meta");
        }
        const list = runsNode(card, "ul", null, "studio-list");
        spec.criteria.forEach(c => {
          const row = runsNode(list, "li", `${c.id}: ${c.text}`);
          runsNode(row, "div", c.proof.length ? `Proof: ${c.proof.join(", ")}` : "No test cites this yet.", "runs-meta");
        });
        if (!spec.criteria.length) runsNode(card, "div", "No acceptance criteria written yet.", "runs-meta");
        if (spec.drift.length) spec.drift.forEach(d => runsNode(card, "p", `Drift: ${d}`, "studio-warning"));
        else runsNode(card, "div", "No drift found.", "runs-meta");
        if (spec.approval && !spec.approval.ready && spec.done < spec.total) {
          if (data.can_act) studioAction(card, `Approve ${spec.story}`, "approve", spec.story);
          else runsNode(card, "div", `View only. Approve with: agtoosa spec approve ${spec.story}`, "runs-meta");
        }
      });
    }
