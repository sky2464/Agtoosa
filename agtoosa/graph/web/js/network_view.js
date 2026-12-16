    // ==========================================
    // Interactive Network Graph Engine & Layout Orchestrator (DEV-062, DEV-063, DEV-070)
    // Supports 3 Unified Layouts:
    // 1. Playbook Mode (Step-by-step execution flows & energy pulses)
    // 2. Pipeline Swimlane Mode (Strict 4-tier left-to-right DAG & inversion detector)
    // 3. Free Canvas Mode (Sunflower radial packing for broad exploration)
    //
    // Features Semantic Zoom & Progressive Disclosure (DEV-070):
    // - LOD 1: Macro Architecture (Subsystem cards, conduit super-pipes, suppressed leaf clutter)
    // - LOD 2: Module & File Hierarchy (Containers, primary files, inter-module edges)
    // - LOD 3: Micro Symbol DAG (Full class/method/function inspection with docstrings)
    // - Interactive Breadcrumb Trail & Double-Click Drilldown
    // ==========================================
    const netCanvas = document.getElementById("network-canvas");
    const netCtx = netCanvas.getContext("2d");
    const netContainer = document.getElementById("network-container");
    const netTooltip = document.getElementById("network-tooltip");

    let netW = 0, netH = 0;
    function resizeNetwork() {
      if (!netContainer || netContainer.clientWidth === 0) return;
      netW = netContainer.clientWidth;
      netH = netContainer.clientHeight;
      const dpr = window.devicePixelRatio || 1;
      netCanvas.width = netW * dpr;
      netCanvas.height = netH * dpr;
      netCtx.setTransform(1, 0, 0, 1, 0, 0);
      netCtx.scale(dpr, dpr);
      renderNetwork();
    }
    window.addEventListener("resize", resizeNetwork);

    // Sunflower Spiral Packing per Subsystem Domain (Baseline Coordinates)
    const GOLDEN_ANGLE = 2.399963229728653;
    const NODE_SPACING = 24;

    const simNodes = [];
    const simNodeMap = new Map();

    domainNodes.forEach((nodesInDom, domName) => {
      const domConf = domainConfig[domName] || { cx: 0, cy: 0, color: "#38bdf8" };
      nodesInDom.forEach((n, idx) => {
        const r = 28 + NODE_SPACING * Math.sqrt(idx);
        const theta = idx * GOLDEN_ANGLE;
        const sunX = domConf.cx + r * Math.cos(theta);
        const sunY = domConf.cy + r * Math.sin(theta);

        const item = {
          id: n.id,
          name: n.name,
          type: n.type,
          domain: domName,
          path: n.path,
          start_line: n.start_line,
          end_line: n.end_line,
          docstring: n.docstring,
          color: n.color,
          is_hub: n.is_hub,
          hub_score: n.hub_score,
          sunX: sunX,
          sunY: sunY,
          swimX: sunX, // Populated by SwimlaneLayoutEngine
          swimY: sunY,
          relX: sunX,  // Current animated rendering position
          relY: sunY,
          radius: n.is_hub ? 9 : n.type === 'class' ? 8 : n.type === 'file' ? 7 : 5,
          visible: true,
          highlight: false
        };
        simNodes.push(item);
        simNodeMap.set(item.id, item);
      });
    });

    const netEdges = graphData.edges
      .filter(e => simNodeMap.has(e.data.source) && simNodeMap.has(e.data.target))
      .map(e => ({
        source: simNodeMap.get(e.data.source),
        target: simNodeMap.get(e.data.target),
        type: e.data.type
      }));

    // ==========================================
    // Swimlane Layout Engine Initialization (DEV-063)
    // ==========================================
    const swimlaneEngine = (typeof SwimlaneLayoutEngine !== "undefined")
      ? new SwimlaneLayoutEngine()
      : null;

    let swimlaneTiersData = [];
    let invertedEdges = [];

    if (swimlaneEngine) {
      const layoutRes = swimlaneEngine.computeLayout(simNodes);
      swimlaneTiersData = layoutRes.tiers;

      netEdges.forEach(e => {
        e.swimClass = swimlaneEngine.classifyEdge(e.source, e.target);
        if (e.swimClass === "inversion") {
          invertedEdges.push(e);
        }
      });

      const invBadge = document.getElementById("swimlane-inversion-badge");
      if (invBadge) {
        if (invertedEdges.length === 0) {
          invBadge.textContent = "0 Inversions (Strict DAG Clean)";
          invBadge.style.background = "rgba(16, 185, 129, 0.2)";
          invBadge.style.color = "#34d399";
        } else {
          invBadge.textContent = `${invertedEdges.length} Inversions (⚠️ Layer Debt)`;
          invBadge.style.background = "rgba(239, 68, 68, 0.25)";
          invBadge.style.color = "#fca5a5";
        }
      }
    }

    // ==========================================
    // Hierarchical Semantic Zoom & LOD Engine (DEV-070)
    // ==========================================
    const lodEngine = (typeof LODEngine !== "undefined")
      ? new LODEngine()
      : null;

    // ==========================================
    // Feature & User Story Slice Lens (DEV-071)
    // ==========================================
    const featureLensEngine = (typeof FeatureLensEngine !== "undefined")
      ? new FeatureLensEngine()
      : null;

    let currentFocusedDomain = null;
    let currentFocusedEntity = null;

    function updateBreadcrumbBar() {
      const lod = lodEngine ? lodEngine.getLOD(netZoom) : 2;
      const lodLabel = lodEngine ? lodEngine.getLODLabel(lod) : "LOD 2: Module Level";

      const badge = document.getElementById("lod-level-badge");
      if (badge) badge.textContent = lodLabel;

      const zoomEl = document.getElementById("lod-zoom-val");
      if (zoomEl) zoomEl.textContent = `${Math.round(netZoom * 100)}%`;

      const sepSub = document.getElementById("crumb-sep-sub");
      const crumbSub = document.getElementById("crumb-subsystem");
      const sepNode = document.getElementById("crumb-sep-node");
      const crumbNode = document.getElementById("crumb-node");
      const crumbRoot = document.getElementById("crumb-root");

      if (currentFocusedDomain) {
        if (sepSub) sepSub.style.display = "inline";
        if (crumbSub) {
          crumbSub.style.display = "inline";
          crumbSub.textContent = currentFocusedDomain;
          crumbSub.onclick = () => zoomToSubsystem(currentFocusedDomain);
        }
        crumbRoot?.classList.remove("active");
        crumbSub?.classList.add("active");
      } else {
        if (sepSub) sepSub.style.display = "none";
        if (crumbSub) crumbSub.style.display = "none";
        crumbRoot?.classList.add("active");
      }

      if (currentFocusedEntity) {
        if (sepNode) sepNode.style.display = "inline";
        if (crumbNode) {
          crumbNode.style.display = "inline";
          crumbNode.textContent = currentFocusedEntity.name;
        }
        crumbSub?.classList.remove("active");
        crumbNode?.classList.add("active");
      } else {
        if (sepNode) sepNode.style.display = "none";
        if (crumbNode) crumbNode.style.display = "none";
      }
    }

    function zoomToRoot() {
      currentFocusedDomain = null;
      currentFocusedEntity = null;
      animateCameraTo(netW / 2, netH / 2, 0.58);
      updateBreadcrumbBar();
    }
    window.zoomToRoot = zoomToRoot;

    function zoomToSubsystem(domName) {
      const domConf = domainConfig[domName];
      if (!domConf) return;
      currentFocusedDomain = domName;
      currentFocusedEntity = null;

      const targetZoom = 1.15;
      const targetPanX = (netW / 2) - (domConf.cx * targetZoom);
      const targetPanY = (netH / 2) - (domConf.cy * targetZoom);
      animateCameraTo(targetPanX, targetPanY, targetZoom);
      updateBreadcrumbBar();
    }
    window.zoomToSubsystem = zoomToSubsystem;

    document.getElementById("crumb-root")?.addEventListener("click", zoomToRoot);

    let netZoom = 0.82;
    let netPanX = 0;
    let netPanY = 0;
    let isNetDragging = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let hoveredNetNode = null;
    let selectedNetNode = null;
    let showBottlenecks = false;

    // Smooth Node Position Morphing (Spring / Ease-out Tween)
    let isNodeTweening = false;
    let nodeTweenStartTime = 0;
    const NODE_TWEEN_DURATION = 460;

    function startNodePositionTransition() {
      isNodeTweening = true;
      nodeTweenStartTime = performance.now();
      simNodes.forEach(n => {
        n.startAnimX = n.relX;
        n.startAnimY = n.relY;
      });
      requestAnimationFrame(stepNodePositionTransition);
    }

    function stepNodePositionTransition(now) {
      const elapsed = now - nodeTweenStartTime;
      const t = Math.min(1, elapsed / NODE_TWEEN_DURATION);
      const ease = 1 - Math.pow(1 - t, 3);
      const isSwim = (currentNetworkLayout === "swimlane");

      simNodes.forEach(n => {
        const targetX = isSwim ? n.swimX : n.sunX;
        const targetY = isSwim ? n.swimY : n.sunY;
        n.relX = n.startAnimX + (targetX - n.startAnimX) * ease;
        n.relY = n.startAnimY + (targetY - n.startAnimY) * ease;
      });

      renderNetwork();

      if (t < 1) {
        requestAnimationFrame(stepNodePositionTransition);
      } else {
        isNodeTweening = false;
        simNodes.forEach(n => {
          n.relX = isSwim ? n.swimX : n.sunX;
          n.relY = isSwim ? n.swimY : n.sunY;
        });
        renderNetwork();
      }
    }

    // Camera Tween Smoothing
    let tweenPanX = null, tweenPanY = null, tweenZoom = null;
    let tweenStartPanX = 0, tweenStartPanY = 0, tweenStartZoom = 0;
    let tweenStartTime = 0;
    const TWEEN_DURATION = 420;

    function animateCameraTo(targetPanX, targetPanY, targetZoom) {
      tweenStartPanX = netPanX;
      tweenStartPanY = netPanY;
      tweenStartZoom = netZoom;
      tweenPanX = targetPanX;
      tweenPanY = targetPanY;
      tweenZoom = targetZoom || netZoom;
      tweenStartTime = performance.now();
      requestAnimationFrame(stepCameraTween);
    }

    function stepCameraTween(now) {
      if (tweenPanX === null) return;
      const elapsed = now - tweenStartTime;
      const t = Math.min(1, elapsed / TWEEN_DURATION);
      const ease = 1 - Math.pow(1 - t, 3);
      netPanX = tweenStartPanX + (tweenPanX - tweenStartPanX) * ease;
      netPanY = tweenStartPanY + (tweenPanY - tweenStartPanY) * ease;
      netZoom = tweenStartZoom + (tweenZoom - tweenStartZoom) * ease;
      renderNetwork();
      updateBreadcrumbBar();
      if (t < 1) {
        requestAnimationFrame(stepCameraTween);
      } else {
        tweenPanX = null;
      }
    }

    // ==========================================
    // Playbook & Layout State Controls
    // ==========================================
    let currentNetworkLayout = "playbook"; // "playbook", "swimlane", or "free"
    let currentScenarioIdx = 0;
    let currentStepIdx = 0;
    let isPlaybookPlaying = false;
    let playbookPlayTimer = null;
    const activePlaybookStepNodes = new Set();
    const prevPlaybookStepNodes = new Set();
    let activePlaybookStepEdges = [];

    const scenarios = (typeof window.PLAYBOOK_SCENARIOS !== "undefined" && window.PLAYBOOK_SCENARIOS.length > 0)
      ? window.PLAYBOOK_SCENARIOS
      : [];

    const scenarioSelect = document.getElementById("playbook-scenario-select");
    const stepPillsContainer = document.getElementById("pb-step-pills");
    const stepCounterEl = document.getElementById("pb-step-counter");
    const btnPlaybookPrev = document.getElementById("pb-btn-prev");
    const btnPlaybookNext = document.getElementById("pb-btn-next");
    const btnPlaybookPlay = document.getElementById("pb-btn-play");
    const storyCard = document.getElementById("playbook-story-card");
    const cardToggleBtn = document.getElementById("pb-card-toggle");
    const btnInspectStep = document.getElementById("pb-btn-inspect-step");

    const btnModePlaybook = document.getElementById("btn-mode-playbook");
    const btnModeSwimlane = document.getElementById("btn-mode-swimlane");
    const btnModeFree = document.getElementById("btn-mode-free");
    const freeCanvasToolbar = document.getElementById("free-canvas-toolbar");
    const swimlaneInfoBar = document.getElementById("swimlane-info-bar");

    function initPlaybook() {
      if (scenarios.length === 0) return;

      scenarioSelect.innerHTML = "";
      scenarios.forEach((sc, idx) => {
        const opt = document.createElement("option");
        opt.value = idx;
        opt.textContent = `${sc.icon} ${sc.name} (${sc.badge})`;
        scenarioSelect.appendChild(opt);
      });

      scenarioSelect.addEventListener("change", e => {
        currentScenarioIdx = parseInt(e.target.value, 10) || 0;
        stopPlaybookAutoPlay();
        setPlaybookStep(0);
      });

      btnPlaybookPrev.addEventListener("click", () => {
        stopPlaybookAutoPlay();
        if (currentStepIdx > 0) setPlaybookStep(currentStepIdx - 1);
      });

      btnPlaybookNext.addEventListener("click", () => {
        stopPlaybookAutoPlay();
        const curSc = scenarios[currentScenarioIdx];
        if (curSc && currentStepIdx < curSc.steps.length - 1) {
          setPlaybookStep(currentStepIdx + 1);
        }
      });

      btnPlaybookPlay.addEventListener("click", () => {
        togglePlaybookAutoPlay();
      });

      if (cardToggleBtn && storyCard) {
        cardToggleBtn.addEventListener("click", () => {
          storyCard.classList.toggle("minimized");
          cardToggleBtn.textContent = storyCard.classList.contains("minimized") ? "+" : "−";
        });
      }

      if (btnInspectStep) {
        btnInspectStep.addEventListener("click", () => {
          const firstTargetId = Array.from(activePlaybookStepNodes)[0];
          if (firstTargetId) {
            inspectEntity(firstTargetId);
          } else {
            showToast("ℹ️ Inspecting active step subsystem");
          }
        });
      }

      // Mode switchers
      btnModePlaybook?.addEventListener("click", () => switchNetworkMode("playbook"));
      btnModeSwimlane?.addEventListener("click", () => switchNetworkMode("swimlane"));
      btnModeFree?.addEventListener("click", () => switchNetworkMode("free"));

      // Initialize on Step 1 of Scenario 0
      setPlaybookStep(0, false);
      updateBreadcrumbBar();
    }

    function switchNetworkMode(mode) {
      const prevMode = currentNetworkLayout;
      currentNetworkLayout = mode;

      [btnModePlaybook, btnModeSwimlane, btnModeFree].forEach(btn => btn?.classList.remove("active"));
      stopPlaybookAutoPlay();

      const pbScenarioWrapper = document.getElementById("pb-scenario-wrapper");
      const pbStepperControls = document.getElementById("pb-stepper-controls");
      const pbStepPills = document.getElementById("pb-step-pills");
      const canvasHelpHint = document.getElementById("canvas-help-hint");

      if (mode === "playbook") {
        btnModePlaybook?.classList.add("active");
        if (freeCanvasToolbar) freeCanvasToolbar.style.display = "none";
        if (swimlaneInfoBar) swimlaneInfoBar.style.display = "none";
        if (storyCard) storyCard.style.display = "block";
        if (pbScenarioWrapper) pbScenarioWrapper.style.display = "flex";
        if (pbStepperControls) pbStepperControls.style.display = "flex";
        if (pbStepPills) pbStepPills.style.display = "flex";
        if (canvasHelpHint) canvasHelpHint.textContent = "💡 Step through Playbook to see Architecture in Action • Double-Click to Drill Down";

        if (prevMode === "swimlane") {
          startNodePositionTransition();
        }
        setPlaybookStep(currentStepIdx, true);

      } else if (mode === "swimlane") {
        btnModeSwimlane?.classList.add("active");
        if (freeCanvasToolbar) freeCanvasToolbar.style.display = "none";
        if (swimlaneInfoBar) swimlaneInfoBar.style.display = "flex";
        if (storyCard) storyCard.style.display = "none";
        if (pbScenarioWrapper) pbScenarioWrapper.style.display = "none";
        if (pbStepperControls) pbStepperControls.style.display = "none";
        if (pbStepPills) pbStepPills.style.display = "none";
        if (canvasHelpHint) canvasHelpHint.textContent = "💡 4-Tier Pipeline Swimlane: Left-to-Right Flow • Dashed Red Curves = Layer Inversions";

        animateCameraTo(netW / 2, netH / 2 + 10, 0.68);
        startNodePositionTransition();

      } else {
        btnModeFree?.classList.add("active");
        if (freeCanvasToolbar) freeCanvasToolbar.style.display = "flex";
        if (swimlaneInfoBar) swimlaneInfoBar.style.display = "none";
        if (storyCard) storyCard.style.display = "none";
        if (pbScenarioWrapper) pbScenarioWrapper.style.display = "none";
        if (pbStepperControls) pbStepperControls.style.display = "none";
        if (pbStepPills) pbStepPills.style.display = "none";
        if (canvasHelpHint) canvasHelpHint.textContent = "💡 Free Canvas: Drag to Pan • Scroll to Zoom • Double-Click Subsystem to Drill Down";

        if (prevMode === "swimlane") {
          startNodePositionTransition();
        }
        resetNetView();
      }
      updateBreadcrumbBar();
    }

    function setPlaybookStep(stepIdx, animateCamera = true) {
      const curSc = scenarios[currentScenarioIdx];
      if (!curSc) return;

      currentStepIdx = Math.max(0, Math.min(stepIdx, curSc.steps.length - 1));
      const step = curSc.steps[currentStepIdx];
      const prevStep = currentStepIdx > 0 ? curSc.steps[currentStepIdx - 1] : null;

      btnPlaybookPrev.disabled = (currentStepIdx === 0);
      btnPlaybookNext.disabled = (currentStepIdx === curSc.steps.length - 1);
      stepCounterEl.textContent = `Step ${currentStepIdx + 1} of ${curSc.steps.length}`;

      stepPillsContainer.innerHTML = "";
      curSc.steps.forEach((s, idx) => {
        const pill = document.createElement("button");
        pill.className = `pb-step-pill ${idx === currentStepIdx ? 'active' : (idx < currentStepIdx ? 'completed' : '')}`;
        pill.textContent = `${s.stepNum}. ${s.title}`;
        pill.type = "button";
        pill.addEventListener("click", () => {
          stopPlaybookAutoPlay();
          setPlaybookStep(idx);
        });
        stepPillsContainer.appendChild(pill);
      });

      document.getElementById("pb-card-icon").textContent = curSc.icon || "⚡";
      document.getElementById("pb-card-badge").textContent = `Step ${step.stepNum}: ${step.subsystem}`;
      document.getElementById("pb-card-title").textContent = step.title;
      document.getElementById("pb-card-desc").textContent = step.description;
      document.getElementById("pb-card-subsystem").textContent = step.subsystem;
      document.getElementById("pb-card-code").textContent = step.codeLocation;
      document.getElementById("pb-card-data").textContent = step.dataPassed;

      currentFocusedDomain = step.subsystem;

      prevPlaybookStepNodes.clear();
      if (prevStep) {
        simNodes.forEach(n => {
          if ((prevStep.targetNodeIds || []).some(t => n.id === t || (n.path && t.includes(n.path)))) {
            prevPlaybookStepNodes.add(n.id);
          }
        });
      }

      activePlaybookStepNodes.clear();
      const targetIds = step.targetNodeIds || [];
      const activeMatched = [];

      simNodes.forEach(n => {
        const matchesTarget = targetIds.some(t => n.id === t || (n.path && t.includes(n.path)) || n.name === t);
        if (matchesTarget) {
          activePlaybookStepNodes.add(n.id);
          activeMatched.push(n);
        }
      });

      if (activeMatched.length === 0) {
        simNodes.forEach(n => {
          if (n.domain === step.subsystem && (n.is_hub || n.type === 'class' || n.type === 'file')) {
            activePlaybookStepNodes.add(n.id);
            activeMatched.push(n);
          }
        });
      }

      activePlaybookStepEdges = netEdges.filter(e => {
        const sActive = activePlaybookStepNodes.has(e.source.id);
        const tActive = activePlaybookStepNodes.has(e.target.id);
        const sPrev = prevPlaybookStepNodes.has(e.source.id);
        const tPrev = prevPlaybookStepNodes.has(e.target.id);
        return (sActive && tActive) || (sPrev && tActive) || (sActive && tPrev);
      });

      if (animateCamera && activeMatched.length > 0 && netW > 0 && netH > 0 && currentNetworkLayout === "playbook") {
        let avgX = 0, avgY = 0;
        activeMatched.forEach(n => {
          avgX += n.relX;
          avgY += n.relY;
        });
        avgX /= activeMatched.length;
        avgY /= activeMatched.length;

        const targetZoom = 1.08;
        const targetPanX = (netW / 2) - (avgX * targetZoom) + 60;
        const targetPanY = (netH / 2) - (avgY * targetZoom) - 30;
        animateCameraTo(targetPanX, targetPanY, targetZoom);
      } else {
        renderNetwork();
      }
      updateBreadcrumbBar();
    }

    function togglePlaybookAutoPlay() {
      if (isPlaybookPlaying) {
        stopPlaybookAutoPlay();
      } else {
        startPlaybookAutoPlay();
      }
    }

    function startPlaybookAutoPlay() {
      isPlaybookPlaying = true;
      btnPlaybookPlay.textContent = "⏸ Pause";
      btnPlaybookPlay.classList.add("primary");

      const curSc = scenarios[currentScenarioIdx];
      if (currentStepIdx >= curSc.steps.length - 1) {
        setPlaybookStep(0);
      }

      playbookPlayTimer = setInterval(() => {
        const sc = scenarios[currentScenarioIdx];
        if (currentStepIdx < sc.steps.length - 1) {
          setPlaybookStep(currentStepIdx + 1);
        } else {
          stopPlaybookAutoPlay();
        }
      }, 2600);
    }

    function stopPlaybookAutoPlay() {
      isPlaybookPlaying = false;
      if (playbookPlayTimer) {
        clearInterval(playbookPlayTimer);
        playbookPlayTimer = null;
      }
      if (btnPlaybookPlay) {
        btnPlaybookPlay.textContent = "▶ Play";
      }
    }

    // Free Canvas Controls
    const btnBottlenecks = document.getElementById("graph-btn-bottlenecks");
    if (btnBottlenecks) {
      btnBottlenecks.addEventListener("click", () => {
        showBottlenecks = !showBottlenecks;
        btnBottlenecks.classList.toggle("active", showBottlenecks);
        renderNetwork();
      });
    }

    function resetNetView() {
      netZoom = (currentNetworkLayout === "swimlane") ? 0.68 : 0.82;
      netPanX = netW / 2;
      netPanY = netH / 2 + ((currentNetworkLayout === "swimlane") ? 10 : 0);
      renderNetwork();
      updateBreadcrumbBar();
    }

    const domSelect = document.getElementById("graph-domain-select");
    if (domSelect) {
      Object.keys(domainConfig).forEach(dom => {
        const opt = document.createElement("option");
        opt.value = dom;
        opt.textContent = dom;
        domSelect.appendChild(opt);
      });
    }

    function updateNetFilters() {
      const domVal = domSelect ? domSelect.value : "all";
      const typeVal = document.getElementById("graph-type-select").value;
      const query = document.getElementById("graph-search-input").value.toLowerCase().trim();

      simNodes.forEach(n => {
        const matchDom = (domVal === "all" || n.domain === domVal);
        const matchType = (typeVal === "all" || n.type === typeVal);
        n.visible = matchDom && matchType;
        n.highlight = query ? (n.name.toLowerCase().includes(query) || (n.path && n.path.toLowerCase().includes(query))) : false;
      });

      if (domVal !== "all" && domainConfig[domVal] && currentNetworkLayout !== "swimlane") {
        const dc = domainConfig[domVal];
        netPanX = netW / 2 - dc.cx * netZoom;
        netPanY = netH / 2 - dc.cy * netZoom;
      }
      renderNetwork();
    }

    if (domSelect) domSelect.addEventListener("change", updateNetFilters);
    document.getElementById("graph-type-select")?.addEventListener("change", updateNetFilters);
    document.getElementById("graph-search-input")?.addEventListener("input", updateNetFilters);

    document.getElementById("graph-btn-reset")?.addEventListener("click", resetNetView);
    document.getElementById("graph-btn-zoom-in")?.addEventListener("click", () => {
      netZoom = Math.min(3.5, netZoom * 1.25);
      renderNetwork();
      updateBreadcrumbBar();
    });
    document.getElementById("graph-btn-zoom-out")?.addEventListener("click", () => {
      netZoom = Math.max(0.2, netZoom / 1.25);
      renderNetwork();
      updateBreadcrumbBar();
    });

    function isConnectedTo(nodeAId, nodeBId) {
      const inList = inEdges.get(nodeBId) || [];
      if (inList.some(e => e.source.id === nodeAId)) return true;
      const outList = outEdges.get(nodeBId) || [];
      if (outList.some(e => e.target.id === nodeAId)) return true;
      return false;
    }

    // ==========================================
    // Network Canvas Master Render Loop
    // ==========================================
    function renderNetwork() {
      if (!netW || !netH) return;
      netCtx.clearRect(0, 0, netW, netH);
      netCtx.save();
      netCtx.translate(netPanX, netPanY);
      netCtx.scale(netZoom, netZoom);

      const isPlaybook = (currentNetworkLayout === "playbook");
      const isSwimlane = (currentNetworkLayout === "swimlane");
      const isSliceActive = !!(featureLensEngine && featureLensEngine.activeStoryId);
      const activeLOD = lodEngine ? lodEngine.getLOD(netZoom) : 2;

      // 1. Background Structures (Slice Columns vs Swimlane Columns vs Domain Hulls)
      if (isSliceActive) {
        // Draw 3-Column Slice Panels (Story & Criteria | Implementation Units | Verification Tests)
        const sliceCols = [
          { title: "1. Story & Criteria", subtitle: "EARS Requirements", centerX: -340, width: 280, color: "#c084fc" },
          { title: "2. Concrete Implementation", subtitle: "Classes, Functions & Files", centerX: 40, width: 280, color: "#38bdf8" },
          { title: "3. Verification & Tests", subtitle: "Automated Test Suites", centerX: 420, width: 280, color: "#10b981" }
        ];
        sliceCols.forEach(col => {
          const leftX = col.centerX - col.width / 2;
          const topY = -340;
          const colH = 740;

          netCtx.save();
          netCtx.fillStyle = `${col.color}07`;
          netCtx.fillRect(leftX, topY, col.width, colH);
          netCtx.strokeStyle = `${col.color}25`;
          netCtx.lineWidth = 1.5;
          netCtx.setLineDash([5, 5]);
          netCtx.strokeRect(leftX, topY, col.width, colH);
          netCtx.setLineDash([]);

          netCtx.fillStyle = `${col.color}20`;
          netCtx.beginPath();
          netCtx.roundRect ? netCtx.roundRect(leftX + 10, topY + 10, col.width - 20, 42, 6) : netCtx.rect(leftX + 10, topY + 10, col.width - 20, 42);
          netCtx.fill();
          netCtx.strokeStyle = `${col.color}40`;
          netCtx.stroke();

          netCtx.textAlign = "center";
          netCtx.fillStyle = col.color;
          netCtx.font = "bold 13px sans-serif";
          netCtx.fillText(col.title, col.centerX, topY + 28);
          netCtx.fillStyle = "#94a3b8";
          netCtx.font = "11px sans-serif";
          netCtx.fillText(col.subtitle, col.centerX, topY + 44);
          netCtx.restore();
        });
      } else if (isSwimlane) {
        // Draw 4 Directional Swimlane Columns (DEV-063)
        swimlaneTiersData.forEach(tier => {
          const colW = tier.width || 280;
          const leftX = tier.centerX - colW / 2;
          const topY = -460;
          const colH = 920;

          netCtx.save();
          netCtx.fillStyle = `${tier.color}07`;
          netCtx.fillRect(leftX, topY, colW, colH);
          netCtx.strokeStyle = `${tier.color}25`;
          netCtx.lineWidth = 1.5;
          netCtx.setLineDash([6, 6]);
          netCtx.strokeRect(leftX, topY, colW, colH);
          netCtx.setLineDash([]);

          netCtx.fillStyle = `${tier.color}20`;
          netCtx.beginPath();
          netCtx.roundRect ? netCtx.roundRect(leftX + 12, topY + 12, colW - 24, 44, 8) : netCtx.rect(leftX + 12, topY + 12, colW - 24, 44);
          netCtx.fill();
          netCtx.strokeStyle = `${tier.color}40`;
          netCtx.stroke();

          netCtx.textAlign = "center";
          netCtx.fillStyle = tier.color;
          netCtx.font = "bold 13px sans-serif";
          netCtx.fillText(tier.title, tier.centerX, topY + 32);
          netCtx.fillStyle = "#94a3b8";
          netCtx.font = "11px sans-serif";
          netCtx.fillText(`${tier.count} entities • ${tier.badge}`, tier.centerX, topY + 48);

          netCtx.restore();
        });

      } else {
        // Radial Sunflower Domain Hulls
        const activeStep = (isPlaybook && scenarios[currentScenarioIdx])
          ? scenarios[currentScenarioIdx].steps[currentStepIdx]
          : null;
        const activeStepSubsystem = activeStep ? activeStep.subsystem : null;

        Object.entries(domainConfig).forEach(([domName, dom]) => {
          const count = domainCounts[domName] || 0;
          if (count === 0) return;
          const bubbleR = Math.max(160, 28 + NODE_SPACING * Math.sqrt(count) + 36);

          netCtx.save();
          const isFocused = (domName === currentFocusedDomain);
          if (isPlaybook) {
            netCtx.globalAlpha = (domName === activeStepSubsystem) ? 0.95 : 0.15;
          } else if (currentFocusedDomain) {
            netCtx.globalAlpha = isFocused ? 0.95 : 0.15;
          }

          netCtx.beginPath();
          netCtx.arc(dom.cx, dom.cy, bubbleR, 0, Math.PI * 2);
          netCtx.fillStyle = `${dom.color}0a`;
          netCtx.fill();
          netCtx.lineWidth = (isFocused || (isPlaybook && domName === activeStepSubsystem)) ? 2.5 : 1.5;
          netCtx.strokeStyle = (isFocused || (isPlaybook && domName === activeStepSubsystem)) ? `${dom.color}90` : `${dom.color}35`;
          netCtx.setLineDash([8, 8]);
          netCtx.stroke();
          netCtx.setLineDash([]);

          netCtx.textAlign = "center";
          netCtx.fillStyle = (isFocused || (isPlaybook && domName === activeStepSubsystem)) ? "#38bdf8" : "#ffffff";
          netCtx.font = "bold 13px sans-serif";
          netCtx.fillText(`${dom.icon} ${domName}`, dom.cx, dom.cy - bubbleR - 16);
          netCtx.fillStyle = "#94a3b8";
          netCtx.font = "11px sans-serif";
          netCtx.fillText(`${count} entities`, dom.cx, dom.cy - bubbleR - 2);
          netCtx.restore();
        });

        // LOD 1: Macro Conduit Super-Pipes (DEV-070)
        if (activeLOD === 1 && !isPlaybook) {
          const pipes = lodEngine ? lodEngine.computeConduitPipes(domainConfig, conduitData) : [];
          pipes.forEach(p => {
            netCtx.save();
            netCtx.beginPath();
            netCtx.moveTo(p.sourceX, p.sourceY);
            netCtx.lineTo(p.targetX, p.targetY);
            netCtx.strokeStyle = "rgba(56, 189, 248, 0.28)";
            netCtx.lineWidth = p.strokeWidth;
            netCtx.stroke();

            // Midpoint Traffic Badge Pill
            const midX = (p.sourceX + p.targetX) / 2;
            const midY = (p.sourceY + p.targetY) / 2;
            netCtx.fillStyle = "rgba(15, 23, 42, 0.9)";
            netCtx.beginPath();
            netCtx.roundRect ? netCtx.roundRect(midX - 20, midY - 9, 40, 18, 4) : netCtx.rect(midX - 20, midY - 9, 40, 18);
            netCtx.fill();
            netCtx.strokeStyle = "rgba(56, 189, 248, 0.5)";
            netCtx.lineWidth = 1;
            netCtx.stroke();
            netCtx.fillStyle = "#38bdf8";
            netCtx.font = "bold 10px monospace";
            netCtx.textAlign = "center";
            netCtx.fillText(`${p.count}`, midX, midY + 4);
            netCtx.restore();
          });
        } else {
          // Standard domain conduit lines
          conduitData.forEach(c => {
            const sDom = domainConfig[c.source];
            const tDom = domainConfig[c.target];
            if (!sDom || !tDom) return;
            netCtx.save();
            if (isPlaybook) {
              const isConduitActive = (c.source === activeStepSubsystem || c.target === activeStepSubsystem);
              netCtx.globalAlpha = isConduitActive ? 0.85 : 0.08;
            }
            netCtx.beginPath();
            netCtx.moveTo(sDom.cx, sDom.cy);
            netCtx.lineTo(tDom.cx, tDom.cy);
            netCtx.strokeStyle = "rgba(56, 189, 248, 0.16)";
            netCtx.lineWidth = Math.min(6, Math.max(1.5, c.count / 8));
            netCtx.stroke();
            netCtx.restore();
          });
        }
      }

      // 2. Edges Rendering
      if (isSwimlane) {
        netEdges.forEach(e => {
          if (!e.source.visible || !e.target.visible) return;
          const isInv = (e.swimClass === "inversion");

          netCtx.save();
          if (isInv) {
            const midX = (e.source.relX + e.target.relX) / 2;
            const archY = Math.min(e.source.relY, e.target.relY) - Math.min(220, 60 + Math.abs(e.source.relX - e.target.relX) * 0.22);
            netCtx.beginPath();
            netCtx.moveTo(e.source.relX, e.source.relY);
            netCtx.quadraticCurveTo(midX, archY, e.target.relX, e.target.relY);
            netCtx.strokeStyle = "rgba(244, 63, 94, 0.85)";
            netCtx.lineWidth = 2.2;
            netCtx.setLineDash([5, 4]);
            netCtx.stroke();
            netCtx.setLineDash([]);
          } else if (e.swimClass === "forward") {
            const dx = Math.abs(e.target.relX - e.source.relX);
            const cp1x = e.source.relX + Math.max(25, dx * 0.45);
            const cp1y = e.source.relY;
            const cp2x = e.target.relX - Math.max(25, dx * 0.45);
            const cp2y = e.target.relY;

            netCtx.beginPath();
            netCtx.moveTo(e.source.relX, e.source.relY);
            netCtx.bezierCurveTo(cp1x, cp1y, cp2x, cp2y, e.target.relX, e.target.relY);
            netCtx.strokeStyle = "rgba(56, 189, 248, 0.2)";
            netCtx.lineWidth = 1.6;
            netCtx.stroke();
          } else {
            netCtx.beginPath();
            netCtx.moveTo(e.source.relX, e.source.relY);
            netCtx.lineTo(e.target.relX, e.target.relY);
            netCtx.strokeStyle = "rgba(148, 163, 184, 0.16)";
            netCtx.lineWidth = 1.2;
            netCtx.stroke();
          }
          netCtx.restore();
        });

      } else if (isPlaybook && activePlaybookStepEdges.length > 0) {
        const pulseT = (Date.now() * 0.0022) % 1;
        activePlaybookStepEdges.forEach(e => {
          netCtx.beginPath();
          netCtx.moveTo(e.source.relX, e.source.relY);
          netCtx.lineTo(e.target.relX, e.target.relY);
          netCtx.strokeStyle = "rgba(56, 189, 248, 0.85)";
          netCtx.lineWidth = 3;
          netCtx.shadowColor = "#38bdf8";
          netCtx.shadowBlur = 8;
          netCtx.stroke();
          netCtx.shadowBlur = 0;

          const px = e.source.relX + (e.target.relX - e.source.relX) * pulseT;
          const py = e.source.relY + (e.target.relY - e.source.relY) * pulseT;
          netCtx.beginPath();
          netCtx.arc(px, py, 4.5, 0, Math.PI * 2);
          netCtx.fillStyle = "#ffffff";
          netCtx.shadowColor = "#38bdf8";
          netCtx.shadowBlur = 14;
          netCtx.fill();
          netCtx.shadowBlur = 0;
        });

      } else {
        const activeNode = hoveredNetNode || selectedNetNode;
        if (activeNode) {
          netEdges.forEach(e => {
            if (!e.source.visible || !e.target.visible) return;
            if (e.source.id === activeNode.id || e.target.id === activeNode.id) {
              netCtx.beginPath();
              netCtx.moveTo(e.source.relX, e.source.relY);
              netCtx.lineTo(e.target.relX, e.target.relY);
              netCtx.strokeStyle = e.source.id === activeNode.id ? "rgba(56, 189, 248, 0.75)" : "rgba(245, 158, 11, 0.75)";
              netCtx.lineWidth = 2;
              netCtx.stroke();
            }
          });
        }
      }

      // Bottleneck Edges Overlay
      if (showBottlenecks && typeof bottleneckEdges !== "undefined" && bottleneckEdges.size > 0) {
        netEdges.forEach(e => {
          if (!e.source.visible || !e.target.visible) return;
          const key = `${e.source.id}->${e.target.id}`;
          if (bottleneckEdges.has(key)) {
            netCtx.beginPath();
            netCtx.moveTo(e.source.relX, e.source.relY);
            netCtx.lineTo(e.target.relX, e.target.relY);
            netCtx.strokeStyle = "rgba(244, 63, 94, 0.9)";
            netCtx.lineWidth = 3.5;
            netCtx.setLineDash([6, 4]);
            netCtx.stroke();
            netCtx.setLineDash([]);
          }
        });
      }

      // 3. Nodes Rendering (with LOD Filtering DEV-070)
      const activeStep = (isPlaybook && scenarios[currentScenarioIdx])
        ? scenarios[currentScenarioIdx].steps[currentStepIdx]
        : null;
      const activeStepSubsystem = activeStep ? activeStep.subsystem : null;
      const activeNode = hoveredNetNode || selectedNetNode;

      simNodes.forEach(n => {
        if (!n.visible) return;

        // Apply Hierarchical LOD Visibility Filtering in non-swimlane mode
        if (!isSliceActive && !isSwimlane && !isPlaybook && lodEngine) {
          const isLODVisible = lodEngine.isNodeVisibleForLOD(n, activeLOD, currentFocusedDomain);
          if (!isLODVisible) return;
        }

        const isStepActive = isPlaybook && activePlaybookStepNodes.has(n.id);
        const isStepDomain = isPlaybook && (n.domain === activeStepSubsystem);

        netCtx.save();
        if (isPlaybook) {
          if (isStepActive) {
            netCtx.globalAlpha = 1.0;
          } else if (isStepDomain) {
            netCtx.globalAlpha = 0.45;
          } else {
            netCtx.globalAlpha = 0.09;
          }
        } else if (currentFocusedDomain) {
          netCtx.globalAlpha = (n.domain === currentFocusedDomain) ? 1.0 : 0.14;
        }

        netCtx.beginPath();
        const drawRadius = isStepActive ? n.radius + 3 : (isSliceActive ? n.radius + 2 : n.radius);
        netCtx.arc(n.relX, n.relY, drawRadius, 0, Math.PI * 2);

        if (n.highlight) {
          netCtx.fillStyle = "#facc15";
          netCtx.shadowColor = "#facc15";
          netCtx.shadowBlur = 14;
        } else if (isStepActive) {
          netCtx.fillStyle = "#38bdf8";
          netCtx.shadowColor = "#38bdf8";
          netCtx.shadowBlur = 16;
        } else if (!isPlaybook && activeNode && (n.id === activeNode.id || isConnectedTo(n.id, activeNode.id))) {
          netCtx.fillStyle = n.color;
          netCtx.shadowColor = n.color;
          netCtx.shadowBlur = 10;
        } else {
          netCtx.fillStyle = n.color;
          netCtx.shadowBlur = 0;
        }

        netCtx.fill();
        netCtx.shadowBlur = 0;

        if (isSliceActive && n.sliceRole) {
          if (n.sliceVerified) {
            netCtx.strokeStyle = "#10b981";
            netCtx.lineWidth = 2.8;
            netCtx.shadowColor = "#10b981";
            netCtx.shadowBlur = 10;
          } else if (n.sliceGap) {
            netCtx.strokeStyle = "#f59e0b";
            netCtx.lineWidth = 2.4;
            netCtx.setLineDash([4, 3]);
            netCtx.shadowColor = "#f59e0b";
            netCtx.shadowBlur = 8;
          } else {
            netCtx.strokeStyle = "rgba(255, 255, 255, 0.4)";
            netCtx.lineWidth = 1.5;
          }
          if (n.isSharedKernel) {
            netCtx.strokeStyle = "#c084fc";
            netCtx.lineWidth = 3;
            netCtx.shadowColor = "#c084fc";
            netCtx.shadowBlur = 12;
          }
        } else {
          netCtx.lineWidth = isStepActive ? 3 : (n.is_hub ? 2.5 : 1);
          netCtx.strokeStyle = isStepActive ? "#ffffff" : (n.is_hub ? "#ffffff" : "rgba(255, 255, 255, 0.4)");
        }

        netCtx.stroke();
        netCtx.setLineDash([]);

        // Progressive Text Label Rendering
        const isHovered = hoveredNetNode && n.id === hoveredNetNode.id;
        const isSelected = activeNode && n.id === activeNode.id;
        const isHighlighted = !!n.highlight;
        const isProminentHub = n.is_hub && netZoom >= 0.60;
        const isDeepZoomTarget = netZoom >= 1.5 && n.radius >= 7;

        if (isSliceActive || isStepActive || isHovered || isSelected || isHighlighted || isProminentHub || isDeepZoomTarget) {
          const fontSize = (isSliceActive || isStepActive) ? 12 : ((isHovered || isSelected) ? 12 : (n.is_hub ? 11 : 10));
          netCtx.font = `${(isSliceActive || isStepActive || isHovered || isSelected || n.is_hub) ? 'bold ' : ''}${fontSize}px sans-serif`;
          netCtx.textAlign = "center";

          let labelText = n.name;
          if (isSliceActive && n.sliceRole) {
            if (n.isSharedKernel) labelText = `🟣 ${n.name}`;
            else if (n.sliceVerified) labelText = `✅ ${n.name}`;
            else if (n.sliceGap) labelText = `⚠️ ${n.name}`;
          }

          netCtx.save();
          netCtx.shadowColor = "rgba(11, 15, 25, 0.95)";
          netCtx.shadowBlur = 4;
          netCtx.lineWidth = 3;
          netCtx.strokeStyle = "rgba(11, 15, 25, 0.9)";
          netCtx.strokeText(labelText, n.relX, n.relY + drawRadius + 12);
          netCtx.fillStyle = isStepActive ? "#38bdf8" : (isHovered ? "#38bdf8" : (isSelected ? "#34d399" : (isSliceActive && n.sliceVerified ? "#6ee7b7" : "#f1f5f9")));
          netCtx.fillText(labelText, n.relX, n.relY + drawRadius + 12);
          netCtx.restore();
        }
        netCtx.restore();
      });

      netCtx.restore();
    }

    function pulseAnimationLoop() {
      if (currentNetworkLayout === "playbook" && activePlaybookStepEdges.length > 0) {
        renderNetwork();
      }
      requestAnimationFrame(pulseAnimationLoop);
    }
    requestAnimationFrame(pulseAnimationLoop);

    // ==========================================
    // Mouse and View Interaction Handlers
    // ==========================================
    netCanvas.addEventListener("mousedown", e => {
      isNetDragging = true;
      dragStartX = e.clientX - netPanX;
      dragStartY = e.clientY - netPanY;
    });

    window.addEventListener("mouseup", () => {
      isNetDragging = false;
    });

    netCanvas.addEventListener("mousemove", e => {
      if (isNetDragging) {
        netPanX = e.clientX - dragStartX;
        netPanY = e.clientY - dragStartY;
        renderNetwork();
        return;
      }

      const rect = netCanvas.getBoundingClientRect();
      const mouseX = (e.clientX - rect.left - netPanX) / netZoom;
      const mouseY = (e.clientY - rect.top - netPanY) / netZoom;

      let found = null;
      for (let i = simNodes.length - 1; i >= 0; i--) {
        const n = simNodes[i];
        if (!n.visible) continue;
        const dx = mouseX - n.relX;
        const dy = mouseY - n.relY;
        if (dx * dx + dy * dy <= (n.radius + 4) * (n.radius + 4)) {
          found = n;
          break;
        }
      }

      if (found !== hoveredNetNode) {
        hoveredNetNode = found;
        if (found) {
          const tierTag = found.tier ? ` • Tier ${found.tier}` : '';
          netTooltip.innerHTML = `
            <div style="font-weight: 800; color: ${found.color}; font-size: 0.88rem;">${escapeHtml(found.name)}</div>
            <div style="font-size: 0.7rem; color: var(--text-muted); text-transform: uppercase;">${escapeHtml(found.type)} • ${escapeHtml(found.domain)}${tierTag}</div>
            <div style="font-size: 0.72rem; color: var(--text-dim); font-family: monospace; margin-top: 3px;">${escapeHtml(found.path || '')}</div>
            <div style="font-size: 0.7rem; color: #a5b4fc; margin-top: 4px;">Click to inspect • Double-click subsystem to drill down &rarr;</div>
          `;
          netTooltip.style.left = `${e.clientX - rect.left}px`;
          netTooltip.style.top = `${e.clientY - rect.top}px`;
          netTooltip.classList.add("visible");
        } else {
          netTooltip.classList.remove("visible");
        }
        renderNetwork();
      } else if (found) {
        netTooltip.style.left = `${e.clientX - rect.left}px`;
        netTooltip.style.top = `${e.clientY - rect.top}px`;
      }
    });

    // Double-click Drilldown (DEV-070)
    netCanvas.addEventListener("dblclick", e => {
      const rect = netCanvas.getBoundingClientRect();
      const mouseX = (e.clientX - rect.left - netPanX) / netZoom;
      const mouseY = (e.clientY - rect.top - netPanY) / netZoom;

      // Check if clicked inside a subsystem domain bubble
      for (const [domName, dom] of Object.entries(domainConfig)) {
        const count = domainCounts[domName] || 0;
        if (count === 0) continue;
        const bubbleR = Math.max(160, 28 + NODE_SPACING * Math.sqrt(count) + 36);
        const dx = mouseX - dom.cx;
        const dy = mouseY - dom.cy;
        if (dx * dx + dy * dy <= bubbleR * bubbleR) {
          zoomToSubsystem(domName);
          return;
        }
      }

      // If clicked empty space, zoom out to overview
      zoomToRoot();
    });

    netCanvas.addEventListener("click", () => {
      if (hoveredNetNode) {
        selectedNetNode = hoveredNetNode;
        currentFocusedEntity = hoveredNetNode;
        currentFocusedDomain = hoveredNetNode.domain;
        inspectEntity(hoveredNetNode.id);
        updateBreadcrumbBar();
        renderNetwork();
      }
    });

    netCanvas.addEventListener("wheel", e => {
      e.preventDefault();
      const rect = netCanvas.getBoundingClientRect();
      const mouseX = e.clientX - rect.left;
      const mouseY = e.clientY - rect.top;

      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.87;
      const newZoom = Math.min(3.5, Math.max(0.2, netZoom * zoomFactor));

      netPanX = mouseX - (mouseX - netPanX) * (newZoom / netZoom);
      netPanY = mouseY - (mouseY - netPanY) * (newZoom / netZoom);
      netZoom = newZoom;

      renderNetwork();
      updateBreadcrumbBar();
    }, { passive: false });

    // Initialize on load
    initPlaybook();

    // Initialize Feature & Story Slice Lens (DEV-071)
    if (featureLensEngine) {
      featureLensEngine.init({
        nodes: simNodes,
        edges: simEdges,
        layoutMode: currentNetworkLayout,
        swimlaneEngine: swimlaneEngine,
        startNodePositionTransition: () => {
          startNodePositionTransition();
          animateCameraTo(netW / 2, netH / 2, 0.72);
        },
        recalculateDomainPositions: () => {
          simNodes.forEach(n => {
            n.targetX = n.sunX;
            n.targetY = n.sunY;
          });
        }
      });
    }
