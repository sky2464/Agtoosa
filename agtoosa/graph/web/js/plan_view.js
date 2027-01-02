    // Plan (DEV-291): open stories in order, dates once they have estimates, and the forecast.
    const FORECAST_NEEDS = 5;

    function renderPlan(box, data) {
      if (!data.rows.length) {
        const empty = runsNode(studioCard(box), "div", null, "card-row");
        const text = runsNode(empty, "div");
        runsNode(text, "p", data.empty, "studio-headline");
        runsNode(text, "p", "Plan a story with your coding agent and it appears here.", "runs-meta");
        copyButton(empty, "Copy", "/ag-plan");
        return;
      }
      renderForecast(box, data);

      const list = runsNode(studioSection(box, "Order of work"), "ol", null, "fact-list");
      data.rows.forEach((row, index) => {
        const notes = [taskText(row)];
        if (row.after.length) notes.push(`after ${row.after.join(", ")}`);
        if (row.critical) notes.push("a delay here moves the finish date");
        studioRow(list, `${index + 1}. ${row.story} ${row.title}`, notes.join(" · "),
          row.start ? `${row.start} to ${row.finish}` : "No dates yet");
      });
    }

    // One forecast, or the one thing that is missing for it.
    function renderForecast(box, data) {
      const forecast = data.forecast || {};
      const missing = data.rows.filter(row => row.unestimated);
      const row = runsNode(studioCard(studioSection(box, "Forecast")), "div", null, "card-row");
      const text = runsNode(row, "div");
      if (forecast.status === "ready" && !missing.length) {
        runsNode(text, "p", `Even odds of finishing by ${forecast.finish_50}, 80% by ${forecast.finish_80}`, "studio-headline");
        runsNode(text, "p", `From ${forecast.samples} finished stories that had an estimate.`, "runs-meta");
      } else {
        const have = forecast.samples || 0;
        runsNode(text, "p", "No forecast yet", "studio-headline");
        if (have < FORECAST_NEEDS) runsNode(text, "p", `It needs ${FORECAST_NEEDS} finished stories that had an estimate. You have ${have}.`);
      }
      if (missing.length) {
        runsNode(text, "p", `${missing.length} of ${data.rows.length} open stories have no estimate, so they have no dates. Add one, in working days:`);
        copyButton(row, "Copy", `agtoosa plan set ${missing[0].story} estimate=2`);
      }
    }
