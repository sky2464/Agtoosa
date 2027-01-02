    // 4. Build Focused Blast Radius Explorer
    const blastSelect = document.getElementById("blast-select");
    const sortedNodes = [...graphData.nodes]
      .filter(n => ['class', 'function', 'file', 'story'].includes(n.data.type))
      .sort((a, b) => (b.data.hub_score || 0) - (a.data.hub_score || 0));

    sortedNodes.forEach(n => {
      const opt = document.createElement("option");
      opt.value = n.data.id;
      opt.textContent = `${n.data.name} (${n.data.type}, ${n.data.domain})`;
      blastSelect.appendChild(opt);
    });

    function renderBlastRadius(targetId) {
      const target = nodeMap.get(targetId);
      if (!target) return;

      const inList = inEdges.get(targetId) || [];
      const outList = outEdges.get(targetId) || [];

      document.getElementById("blast-in-count").textContent = inList.length;
      document.getElementById("blast-out-count").textContent = outList.length;

      const isProdWeighted = document.getElementById("blast-prod-toggle").checked;
      const targetTelem = telemetryData[targetId] || null;
      const prodBadge = document.getElementById("blast-prod-badge");

      if (isProdWeighted && targetTelem) {
        prodBadge.style.display = "inline-flex";
        const calls = (targetTelem.call_count || 0).toLocaleString();
        const errRate = ((targetTelem.error_rate || 0) * 100).toFixed(2);
        prodBadge.textContent = `${calls} calls, ${errRate}% failed`;
      } else if (isProdWeighted) {
        prodBadge.style.display = "inline-flex";
        prodBadge.textContent = "No traffic recorded for this code";
      } else {
        prodBadge.style.display = "none";
      }

      let telemSummaryHtml = '';
      if (isProdWeighted && targetTelem) {
        const callsStr = (targetTelem.call_count || 0).toLocaleString();
        const latStr = (targetTelem.avg_duration_ms || 0).toFixed(1);
        const errStr = ((targetTelem.error_rate || 0) * 100).toFixed(2);
        telemSummaryHtml = `<div class="pill-row"><span class="badge">${callsStr} calls</span><span class="badge">${latStr} ms each</span>` +
          `<span class="badge ${targetTelem.error_count ? 'bad' : ''}">${errStr}% failed</span></div>`;
      }

      document.getElementById("blast-target-box").innerHTML = `
        <div class="blast-item center-node">
          <span class="runs-meta">${escapeHtml(target.type)}</span>
          <h2>${escapeHtml(target.name)}</h2>
          <span class="symbol out">${escapeHtml(target.path)}</span>
          ${target.docstring ? `<p>${escapeHtml(target.docstring)}</p>` : ''}
          ${telemSummaryHtml}
          <div><button type="button" onclick="copyAiContext(${jsArg(target.id)})">Copy for your agent</button></div>
        </div>
      `;

      function formatTelemBadge(nid) {
        if (!isProdWeighted) return '';
        const telem = telemetryData[nid];
        if (!telem) return '';
        const callsStr = (telem.call_count || 0).toLocaleString();
        const latStr = (telem.avg_duration_ms || 0).toFixed(1);
        const failed = telem.error_count ? `<span class="badge bad">${((telem.error_rate || 0) * 100).toFixed(1)}% failed</span>` : '';
        return `<div class="pill-row"><span class="badge">${callsStr} calls</span>${failed}<span class="badge">${latStr} ms</span></div>`;
      }

      const row = (node, type) => `
        <div class="blast-item" role="button" tabindex="0" onclick="selectBlastNode(${jsArg(node.id)})">
          <div class="symbol">${escapeHtml(node.name)}</div>
          <div class="runs-meta">${escapeHtml(node.type)} in ${escapeHtml(node.domain)}, ${escapeHtml(type)}</div>
          ${formatTelemBadge(node.id)}
        </div>
      `;
      document.getElementById("blast-ingress-list").innerHTML = inList.map(e => row(e.source, e.type)).join('')
        || '<p class="runs-meta">Nothing in the graph uses this.</p>';
      document.getElementById("blast-egress-list").innerHTML = outList.map(e => row(e.target, e.type)).join('')
        || '<p class="runs-meta">This uses nothing else in the graph.</p>';
    }

    document.getElementById("blast-prod-toggle").addEventListener("change", () => {
      renderBlastRadius(blastSelect.value);
    });

    window.selectBlastNode = function(nid) {
      blastSelect.value = nid;
      renderBlastRadius(nid);
    };

    blastSelect.addEventListener("change", e => renderBlastRadius(e.target.value));
    if (sortedNodes.length > 0) {
      renderBlastRadius(sortedNodes[0].data.id);
    }

