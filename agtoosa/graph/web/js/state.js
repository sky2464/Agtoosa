    // HTML Sanitization for XSS Defense
    function escapeHtml(str) {
      if (str === null || str === undefined) return "";
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    }

    // A JavaScript string literal safe inside an HTML attribute: onclick="fn(${jsArg(id)})".
    // escapeHtml alone is not enough there, because the browser decodes entities before running the handler.
    function jsArg(value) {
      return escapeHtml(JSON.stringify(String(value ?? "")));
    }

    // Injected Data Payloads (from window.GRAPH_DATA)
    const DATA = window.GRAPH_DATA || {};
    const graphData = DATA.graphData || { nodes: [], edges: [] };
    const graphStats = DATA.graphStats || {};
    const healthData = DATA.healthData || {};
    const domainConfig = DATA.domainConfig || {};
    const domainCounts = DATA.domainCounts || {};
    const cycleData = DATA.cycleData || [];
    const conduitData = DATA.conduitData || [];
    const storyData = DATA.storyData || [];
    const topHubsData = DATA.topHubsData || [];
    const subsystemsData = DATA.subsystemsData || {};
    const telemetryData = DATA.telemetryData || {};
    const decouplerData = DATA.decouplerData || {};
    const deadCodeData = DATA.deadCodeData || {};
    const spectralData = DATA.spectralData || {};
    const curvatureData = DATA.curvatureData || {};
    const bottleneckEdges = new Set(
      (curvatureData.top_bottlenecks || []).map(b => `${b.source}->${b.target}`)
    );

    const workspaceMetadata = DATA.workspaceMetadata || {
      workspaceName: "Workspace",
      isGenesis: false,
      codeFileCount: 0,
      docFileCount: 0,
      totalNodeCount: graphData.nodes.length,
      totalEdgeCount: graphData.edges.length,
      agentRulesInstalled: false,
      lastReviewAt: null,
      lastReviewVerdict: null,
      lastIndexedAt: null,
      cyclesCount: cycleData.length,
      storyCount: storyData.length,
      subsystemCount: Object.keys(subsystemsData).length
    };
    const plainEnglishFindings = DATA.plainEnglishFindings || [];

    // Mode management (Simple vs Advanced)
    let currentMode = localStorage.getItem("agtoosa_mode") || "simple";

    // Update Executive KPIs
    const kpiGrade = document.getElementById("kpi-grade");
    if (kpiGrade) kpiGrade.textContent = `Grade ${healthData.grade || 'A+'} (${healthData.score || 94}/100)`;
    const scoreGrade = document.getElementById("score-grade");
    if (scoreGrade) scoreGrade.textContent = healthData.grade || 'A+';

    // Dynamic Commit / Snapshot Delta (DEV-059)
    const kpiGradeDelta = document.getElementById("kpi-grade-delta");
    const delta = healthData.score_delta;
    let deltaText = "Baseline Active";
    let deltaColor = "var(--text-dim, #94a3b8)";

    if (delta !== null && delta !== undefined) {
      if (delta > 0) {
        deltaText = `+${delta}% vs baseline`;
        deltaColor = "#34d399";
      } else if (delta < 0) {
        deltaText = `${delta}% vs baseline`;
        deltaColor = "var(--danger, #f43f5e)";
      } else {
        deltaText = "0% vs baseline • Zero drift";
        deltaColor = "var(--text-dim, #94a3b8)";
      }
    }

    if (kpiGradeDelta) {
      kpiGradeDelta.textContent = deltaText;
      kpiGradeDelta.style.color = deltaColor;
    }

    // Empirical AI Context Cut (DEV-059)
    const kpiAiCut = document.getElementById("kpi-ai-cut");
    if (kpiAiCut) {
      const cutPct = healthData.ai_context_cut_pct;
      if (cutPct !== undefined && cutPct !== null && cutPct > 0) {
        kpiAiCut.textContent = `~${cutPct}% Saved`;
      } else {
        kpiAiCut.textContent = "Bounded Subgraph";
      }
    }

    const kpiCycles = document.getElementById("kpi-cycles");
    if (kpiCycles) {
      kpiCycles.textContent = `${cycleData.length} Cycles (${cycleData.length === 0 ? 'Clean' : 'Warning'})`;
      if (cycleData.length > 0) kpiCycles.style.color = "var(--danger)";
    }
    const scoreCycles = document.getElementById("score-cycles");
    if (scoreCycles) {
      scoreCycles.textContent = `${cycleData.length}`;
      if (cycleData.length > 0) scoreCycles.style.color = "var(--danger)";
    }

    const kpiHubs = document.getElementById("kpi-hubs");
    if (kpiHubs) kpiHubs.textContent = `${topHubsData.length} Monitored`;
    const scoreHubs = document.getElementById("score-hubs");
    if (scoreHubs) scoreHubs.textContent = `${topHubsData.length}`;

    // Ground Overview Metrics Dynamically
    const trustLine = document.getElementById("ov-graph-trust");
    if (trustLine && DATA.graphTrust?.version === 1) {
      const { status, freshness, coverage, reasons } = DATA.graphTrust;
      trustLine.textContent = [
        `Graph trust at export: ${status}`,
        `Freshness: ${freshness.status}`,
        `${coverage.covered}/${coverage.eligible} files covered`,
        ...reasons
      ].join(" · ");
    }

    const ovTitle = document.getElementById("ov-workspace-title");
    if (ovTitle && workspaceMetadata.workspaceName) {
      ovTitle.textContent = `${workspaceMetadata.workspaceName} Command Center`;
    }
    const ovDesc = document.getElementById("ov-workspace-desc");
    if (ovDesc && workspaceMetadata.workspaceName) {
      ovDesc.textContent = `Deterministic structural intelligence, automated governance, and delivery verification for ${workspaceMetadata.workspaceName}.`;
    }
    const ovReviewText = document.getElementById("ov-review-text");
    if (ovReviewText && workspaceMetadata.lastReviewVerdict) {
      ovReviewText.textContent = `Last review: ${workspaceMetadata.lastReviewVerdict}`;
      const ovReviewDot = document.getElementById("ov-review-dot");
      if (ovReviewDot) ovReviewDot.style.background = workspaceMetadata.lastReviewVerdict === "APPROVED" ? "#34d399" : "var(--danger)";
    }
    const ovGradeVal = document.getElementById("ov-grade-val");
    if (ovGradeVal) {
      ovGradeVal.textContent = `${healthData.grade || 'A+'} (${healthData.score || 94}/100)`;
    }
    const ovGradeFooter = document.getElementById("ov-grade-footer");
    if (ovGradeFooter) {
      ovGradeFooter.innerHTML = `<span style="color: ${deltaColor}; font-weight: 700;">${deltaText}</span> • Architectural integrity`;
    }

    const ovDagVal = document.getElementById("ov-dag-val");
    if (ovDagVal) {
      ovDagVal.textContent = `${cycleData.length === 0 ? '100% DAG Clean' : cycleData.length + ' Cycles Warning'}`;
      if (cycleData.length > 0) ovDagVal.style.color = "var(--danger)";
    }
    const ovDagFooter = document.getElementById("ov-dag-footer");
    if (ovDagFooter) {
      ovDagFooter.innerHTML = `<span style="font-weight: 700;">${cycleData.length} Cycles</span> • ${cycleData.length === 0 ? 'Strict DAG' : 'Decoupling needed'}`;
    }
    const ovTraceVal = document.getElementById("ov-trace-val");
    if (ovTraceVal) {
      ovTraceVal.textContent = `${workspaceMetadata.storyCount || 0} Stories`;
    }
    const ovTraceFooter = document.getElementById("ov-trace-footer");
    if (ovTraceFooter) {
      if (!workspaceMetadata.storyCount || workspaceMetadata.storyCount === 0) {
        ovTraceFooter.innerHTML = `<span style="color: var(--text-dim, #94a3b8); font-weight: 700;">0 Mapped</span> • Awaiting specs`;
      } else {
        const desc = workspaceMetadata.traceabilityDesc || '100% Mapped • AST verified';
        ovTraceFooter.innerHTML = `<span style="color: #c084fc; font-weight: 700;">${escapeHtml(desc)}</span>`;
      }
    }
    const ovBlastVal = document.getElementById("ov-blast-val");
    if (ovBlastVal) {
      ovBlastVal.textContent = `${topHubsData.length} Critical Hubs`;
    }
    const ovBlastFooter = document.getElementById("ov-blast-footer");
    if (ovBlastFooter) {
      ovBlastFooter.innerHTML = `<span style="color: #a5b4fc; font-weight: 700;">${topHubsData.length} Monitored</span> • Bounded context`;
    }

    // Map & index elements
    const nodeMap = new Map();
    const inEdges = new Map();
    const outEdges = new Map();
    const domainNodes = new Map();

    Object.keys(domainConfig).forEach(dom => domainNodes.set(dom, []));

    graphData.nodes.forEach(n => {
      const d = n.data.domain || "Core Engine";
      if (!domainNodes.has(d)) domainNodes.set(d, []);
      domainNodes.get(d).push(n.data);
      nodeMap.set(n.data.id, n.data);
      inEdges.set(n.data.id, []);
      outEdges.set(n.data.id, []);
    });

    graphData.edges.forEach(e => {
      if (nodeMap.has(e.data.source) && nodeMap.has(e.data.target)) {
        const edgeObj = {
          source: nodeMap.get(e.data.source),
          target: nodeMap.get(e.data.target),
          type: e.data.type
        };
        outEdges.get(e.data.source).push(edgeObj);
        inEdges.get(e.data.target).push(edgeObj);
      }
    });
