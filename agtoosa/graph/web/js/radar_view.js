    // Risk Radar Sub-navigation (Progressive Disclosure)
    const radarSubBtns = document.querySelectorAll(".radar-tab-btn");
    const radarPanes = document.querySelectorAll(".radar-pane");
    radarSubBtns.forEach(btn => {
      btn.addEventListener("click", () => {
        const targetId = btn.dataset.target;
        radarSubBtns.forEach(b => b.classList.toggle("active", b === btn));
        radarPanes.forEach(p => p.classList.toggle("active", p.id === targetId));
      });
    });

    // 2. Build Governance & Risk Radar Tables
    const hubsBody = document.getElementById("table-hubs-body");
    topHubsData.slice(0, 10).forEach((h, idx) => {
      const tr = document.createElement("tr");
      tr.tabIndex = 0;
      tr.innerHTML = `
        <td>${idx + 1}</td>
        <td><span class="symbol">${escapeHtml(h.name)}</span></td>
        <td>${escapeHtml(nodeMap.get(h.id)?.domain || 'Core Engine')}</td>
        <td>${escapeHtml(h.type)}</td>
        <td>${h.score}</td>
      `;
      tr.addEventListener("click", () => inspectEntity(h.id));
      hubsBody.appendChild(tr);
    });

    const cyclesContent = document.getElementById("cycles-audit-content");
    if (cycleData.length === 0) {
      cyclesContent.innerHTML = '<p class="note"><span class="icon icon-ok" aria-hidden="true"></span><span>No circular imports.</span></p>';
    } else {
      cyclesContent.innerHTML = cycleData.map((c, i) => `
        <p class="note"><span class="icon icon-bad" aria-hidden="true"></span><span>${i + 1}. ${c.map(x => escapeHtml(x.name)).join(" imports ")}</span></p>
      `).join('');
    }

    // Stage 19: Cycle Decoupler Blueprints
    const decouplerContent = document.getElementById("decoupler-content");
    if (decouplerData && decouplerData.strategies && decouplerData.strategies.length > 0) {
      decouplerContent.innerHTML = decouplerData.strategies.map((strat, idx) => `
        <div class="decoupler-card">
          <div class="decoupler-card-header">
            <h3>${idx + 1}. <span class="symbol">${escapeHtml(strat.proposed_interface_name)}</span></h3>
            <span class="badge">${escapeHtml(strat.strategy_type)}</span>
          </div>
          <p>${escapeHtml(strat.rationale)}</p>
          <p class="runs-meta">Remove the link from <span class="symbol">${escapeHtml(strat.cut_edge[0])}</span> to <span class="symbol">${escapeHtml(strat.cut_edge[1])}</span></p>
          ${strat.generated_code_stub ? `<pre class="code-stub-block"><code>${escapeHtml(strat.generated_code_stub)}</code></pre>` : ''}
          <ol class="decoupler-steps">${strat.refactor_steps.map(step => `<li>${escapeHtml(step)}</li>`).join('')}</ol>
        </div>
      `).join('');
    } else {
      decouplerContent.innerHTML = '<p class="runs-meta">Nothing to break up.</p>';
    }

    // Stage 20: Dead Code & Zombie Symbol Pruning
    const deadCodePills = document.getElementById("dead-code-summary-pills");
    const deadCodeBody = document.getElementById("table-dead-code-body");
    deadCodePills.innerHTML = `
      <span class="metric-chip"><strong>${Number(deadCodeData.total_symbols_analyzed || graphData.nodes.length).toLocaleString()}</strong> checked</span>
      <span class="metric-chip"><strong>${deadCodeData.total_dead_candidates || 0}</strong> may be unused</span>
      <span class="metric-chip"><strong>${Number(deadCodeData.total_estimated_dead_lines || 0).toLocaleString()}</strong> lines</span>
    `;

    if (deadCodeData.zombies && deadCodeData.zombies.length > 0) {
      deadCodeBody.innerHTML = deadCodeData.zombies.map(z => `
        <tr id="dead-row-${escapeHtml(z.node_id)}" tabindex="0" onclick="inspectEntity(${jsArg(z.node_id)})">
          <td>${escapeHtml(z.confidence)}</td>
          <td><span class="symbol">${escapeHtml(z.name)}</span></td>
          <td><span class="symbol out">${escapeHtml(z.path)}:L${z.start_line}-${z.end_line}</span></td>
          <td>${escapeHtml(z.reason)}</td>
          <td>${z.estimated_lines}</td>
          <td>
            ${z.safe_to_delete ? `
              <button type="button" class="prune-btn" onclick="event.stopPropagation(); triggerStudioPrune(${jsArg(z.node_id)}, ${jsArg(z.path)}, ${jsArg(z.name)}, ${Number(z.start_line)}, ${Number(z.end_line)})">Delete</button>
            ` : `
              <span class="badge warn">Check first</span>
              <div class="runs-meta">${escapeHtml(z.review_reason || '')}</div>
            `}
          </td>
        </tr>
      `).join('');
    } else {
      deadCodeBody.innerHTML = '<tr><td colspan="6"><p class="note"><span class="icon icon-ok" aria-hidden="true"></span><span>No unused code found.</span></p></td></tr>';
    }

    // Stage 52 & 54: Spectral & Differential Geometry Invariants
    const spectralPills = document.getElementById("spectral-summary-pills");
    const bottlenecksBody = document.getElementById("table-bottlenecks-body");

    if (spectralPills) {
      const fiedlerConn = spectralData.algebraic_connectivity !== undefined ? Number(spectralData.algebraic_connectivity).toFixed(4) : "N/A";
      const specRadius = spectralData.spectral_radius !== undefined ? Number(spectralData.spectral_radius).toFixed(3) : "N/A";
      const epThresh = spectralData.epidemic_threshold !== undefined ? Number(spectralData.epidemic_threshold).toFixed(4) : "N/A";
      const entropy = spectralData.von_neumann_entropy !== undefined ? Number(spectralData.von_neumann_entropy).toFixed(3) : "N/A";
      const avgCurv = curvatureData.average_curvature !== undefined ? Number(curvatureData.average_curvature).toFixed(3) : "N/A";
      const bottleneckCount = curvatureData.bottleneck_count || (curvatureData.top_bottlenecks || []).length || 0;

      spectralPills.innerHTML = `
        <span class="metric-chip"><strong>${bottleneckCount}</strong> weak links</span>
        <span class="metric-chip"><strong>${avgCurv}</strong> average curve score</span>
        <span class="metric-chip"><strong>${fiedlerConn}</strong> connectivity</span>
        <span class="metric-chip"><strong>${specRadius}</strong> spectral radius (spread limit ${epThresh})</span>
        <span class="metric-chip"><strong>${entropy}</strong> entropy</span>
      `;
    }

    if (bottlenecksBody) {
      const bottlenecks = curvatureData.top_bottlenecks || [];
      if (bottlenecks.length > 0) {
        bottlenecksBody.innerHTML = bottlenecks.slice(0, 15).map((b, idx) => {
          const curvVal = Number(b.curvature).toFixed(2);
          const isCritical = Number(b.curvature) <= -5.0;
          return `
            <tr>
              <td>${idx + 1}</td>
              <td><span class="symbol">${escapeHtml(b.source)}</span></td>
              <td><span class="symbol out">${escapeHtml(b.target)}</span></td>
              <td>${curvVal}</td>
              <td><span class="badge ${isCritical ? 'bad' : 'warn'}">${isCritical ? 'Very weak' : 'Bridge'}</span></td>
              <td><button type="button" class="graph-btn" onclick="inspectEntity(${jsArg(b.source)})">Show</button></td>
            </tr>
          `;
        }).join('');
      } else {
        bottlenecksBody.innerHTML = '<tr><td colspan="6"><p class="note"><span class="icon icon-ok" aria-hidden="true"></span><span>No weak links found.</span></p></td></tr>';
      }
    }

    // Two-Way Interactive Studio Actions (Stage 23)
    function studioRecovery(target, status) {
      if (status === 401) {
        showToast(`${target}: ${STUDIO_TOKEN_NOTICE}`);
      } else {
        // The server may have written the change before the reply was lost.
        showToast(`${target}: change not confirmed. Check the workspace diff and refresh Studio before retrying this selection.`);
      }
    }

    window.triggerStudioPrune = async function(nodeId, path, name, startLine, endLine) {
      const target = `'${name}' in ${path}:L${startLine}-${endLine}`;
      if (!confirm(`Execute safe dead-code pruning for ${target}?`)) return;
      showToast(`Checking '${name}' and running your tests if a command is saved. This can take minutes.`);
      try {
        const res = await studioFetch('/api/refactor/prune', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ node_id: nodeId, path: path, name: name, start_line: startLine, end_line: endLine })
        });
        if (res.ok) {
          const data = await res.json();
          if (data?.status !== 'applied' || !data.backup_id) return studioRecovery(target);
          const tests = data.tests === 'passed' ? 'Your tests pass.' : 'Tests were not run.';
          showToast(`Deleted ${name}. ${tests} Backup saved: ${data.backup_id}`);
          const row = document.getElementById(`dead-row-${nodeId}`);
          if (row) {
            row.style.opacity = '0.35';
            row.style.textDecoration = 'line-through';
          }
        } else if (res.status === 409) {
          const data = await res.json();
          showToast(`${target}: ${data.error || 'Prune refused.'} Check the workspace diff before retrying.`);
        } else {
          studioRecovery(target, res.status);
        }
      } catch (err) {
        studioRecovery(target);
      }
    };

    window.triggerStudioDecouple = async function(interfaceName, codeStubEncoded) {
      try {
        const codeStub = decodeURIComponent(codeStubEncoded);
        const res = await studioFetch('/api/refactor/decouple', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ proposed_interface_name: interfaceName, generated_code_stub: codeStub })
        });
        if (res.ok) {
          const data = await res.json();
          if (data?.status !== 'applied' || !data.backup_id) return studioRecovery(interfaceName);
          showToast(`Made ${interfaceName}. Backup saved: ${data.backup_id}`);
        } else {
          studioRecovery(interfaceName, res.status);
        }
      } catch (err) {
        studioRecovery(interfaceName);
      }
    };
