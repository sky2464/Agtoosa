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

    // A missing grade is shown as missing, never as a good one.
    function gradeText() {
      return healthData.grade ? `Grade ${healthData.grade}, ${healthData.score} of 100` : "Not graded yet";
    }

    function gradeChangeText() {
      const delta = healthData.score_delta;
      if (delta === null || delta === undefined) return "";
      if (!delta) return "Same as the first grade";
      return `${Math.abs(delta)} points ${delta > 0 ? "above" : "below"} the first grade`;
    }

    // How far the graph itself can be trusted
    const trustLine = document.getElementById("ov-graph-trust");
    if (trustLine && DATA.graphTrust?.version === 1) {
      const { status, freshness, coverage, reasons } = DATA.graphTrust;
      trustLine.textContent = [
        `Graph check when this page opened: ${status}`,
        `Freshness: ${freshness.status}`,
        `${coverage.covered} of ${coverage.eligible} files indexed`,
        ...reasons
      ].join(" · ");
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
