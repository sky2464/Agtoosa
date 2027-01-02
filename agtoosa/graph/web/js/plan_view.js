    // Plan (DEV-291): the timeline, the critical path and the forecast.
    function renderPlan(box, data) {
      const summary = studioCard(box, "Forecast");
      const forecast = data.forecast || {};
      runsNode(summary, "p", forecast.status === "ready" ? `50% by ${forecast.finish_50} · 80% by ${forecast.finish_80}`
        : (forecast.message || "Not enough history for a forecast yet."));
      runsNode(summary, "div", data.critical_path.length ? `Critical path: ${data.critical_path.join(" → ")}`
        : (data.rows.length ? "Dates and the critical path appear once every open story has an estimate." : ""), "runs-meta");

      const timeline = studioCard(box, "Timeline");
      if (!data.rows.length) {
        runsNode(timeline, "p", data.empty, "runs-meta");
        return;
      }
      const list = runsNode(timeline, "ol", null, "studio-list");
      data.rows.forEach(row => {
        const item = runsNode(list, "li", `${row.story} ${row.title}`);
        const notes = [row.start ? `${row.start} to ${row.finish}` : "No dates yet", row.needs_spec ? "Needs a spec" : row.status];
        if (row.total) notes.push(`${row.done} of ${row.total} tasks done`);
        if (row.after.length) notes.push(`after ${row.after.join(", ")}`);
        if (row.critical) notes.push("on the critical path");
        if (row.unestimated) notes.push("no estimate");
        runsNode(item, "div", notes.filter(Boolean).join(" · "), "runs-meta");
      });
    }
