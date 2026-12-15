// ==========================================
// Agtoosa Studio: Feature & User Story Slice Lens (DEV-071)
// Isolates vertical architecture slice: Story -> Criteria -> Impl -> Tests -> Shared Kernel
// ==========================================

class FeatureLensEngine {
  constructor() {
    this.activeStoryId = null;
    this.networkView = null;
    this.featureSlices = {};
  }

  init(networkView) {
    this.networkView = networkView;
    if (window.GRAPH_DATA && window.GRAPH_DATA.featureSlices) {
      this.featureSlices = window.GRAPH_DATA.featureSlices;
    }

    const selectEl = document.getElementById("feature-lens-select");
    if (selectEl) {
      this.populateDropdown(selectEl);
      selectEl.addEventListener("change", (e) => {
        this.setStoryLens(e.target.value);
      });
    }

    const exportBtn = document.getElementById("btn-export-slice-pack");
    if (exportBtn) {
      exportBtn.addEventListener("click", () => {
        if (this.activeStoryId) {
          this.exportContextPack(this.activeStoryId);
        } else {
          if (window.showToast) window.showToast("Select a Feature / Story Lens first to export a bounded slice pack.");
        }
      });
    }

    const clearBtn = document.getElementById("btn-clear-slice");
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        if (selectEl) selectEl.value = "";
        this.setStoryLens("");
      });
    }
  }

  populateDropdown(selectEl) {
    selectEl.innerHTML = "";

    const defaultOpt = document.createElement("option");
    defaultOpt.value = "";
    defaultOpt.textContent = "🔍 Story Slice: None (Full Repository)";
    selectEl.appendChild(defaultOpt);

    const entries = Object.entries(this.featureSlices);
    entries.sort((a, b) => {
      const numA = parseInt((a[0].match(/\d+/) || [999])[0], 10);
      const numB = parseInt((b[0].match(/\d+/) || [999])[0], 10);
      return numA - numB;
    });

    entries.forEach(([sid, data]) => {
      const opt = document.createElement("option");
      opt.value = sid;
      const isVer = data.summary && data.summary.all_verified;
      const badge = isVer ? "✅" : "⚠️";
      opt.textContent = `${badge} ${sid}: ${data.title}`;
      selectEl.appendChild(opt);
    });
  }

  setStoryLens(storyId) {
    if (!storyId || storyId === "") {
      this.activeStoryId = null;
      this._restoreFullGraph();
      return;
    }

    const slice = this.featureSlices[storyId];
    if (!slice) {
      console.warn(`Feature slice not found for ${storyId}`);
      return;
    }

    this.activeStoryId = storyId;
    this._applySliceLayout(slice);
  }

  _restoreFullGraph() {
    const infoBar = document.getElementById("slice-info-bar");
    if (infoBar) infoBar.style.display = "none";

    const exportBtn = document.getElementById("btn-export-slice-pack");
    if (exportBtn) exportBtn.style.display = "none";

    if (!this.networkView) return;

    // Reset node visibility
    this.networkView.nodes.forEach(n => {
      n.visible = true;
      n.sliceRole = null;
      n.sliceVerified = false;
      n.sliceGap = false;
      n.isSharedKernel = false;
    });

    // Reapply current layout (swimlane or radial)
    if (this.networkView.layoutMode === "swimlane" && this.networkView.swimlaneEngine) {
      this.networkView.swimlaneEngine.applySwimlaneLayout(this.networkView.nodes);
    } else {
      this.networkView.recalculateDomainPositions();
    }

    if (this.networkView.startNodePositionTransition) {
      this.networkView.startNodePositionTransition();
    }
  }

  _applySliceLayout(slice) {
    if (!this.networkView) return;

    const sliceNodeIds = new Set(slice.node_ids);
    const sharedKernelIds = new Set(slice.shared_kernel_ids || []);
    const verStatus = slice.verification_status || {};

    const colStory = [];
    const colCriteria = [];
    const colImpl = [];
    const colTests = [];
    const colKernels = [];

    this.networkView.nodes.forEach(n => {
      if (sliceNodeIds.has(n.id)) {
        n.visible = true;
        const vInfo = verStatus[n.id] || {};
        n.sliceVerified = vInfo.verified || false;
        n.sliceGap = !n.sliceVerified;
        n.isSharedKernel = sharedKernelIds.has(n.id);

        if (n.type === "story") {
          colStory.push(n);
          n.sliceRole = "story";
        } else if (n.type === "criterion" || n.type === "task") {
          colCriteria.push(n);
          n.sliceRole = "criterion";
        } else if (n.path && n.path.startsWith("tests/")) {
          colTests.push(n);
          n.sliceRole = "test";
        } else if (n.isSharedKernel) {
          colKernels.push(n);
          n.sliceRole = "kernel";
        } else {
          colImpl.push(n);
          n.sliceRole = "impl";
        }
      } else {
        n.visible = false;
        n.sliceRole = null;
      }
    });

    // Vertical 3-Column Layout:
    // Left: Story & Criteria (X: -340)
    // Center: Implementation Units (X: 40)
    // Right: Verification Tests (X: 420)
    // Bottom: Shared Kernels (X: 40, Y: below impl)

    const X_LEFT = -340;
    const X_MID = 40;
    const X_RIGHT = 420;

    let yLeft = -220;
    colStory.forEach(n => {
      n.targetX = X_LEFT;
      n.targetY = yLeft;
      yLeft += 90;
    });

    colCriteria.forEach(n => {
      n.targetX = X_LEFT;
      n.targetY = yLeft;
      yLeft += 65;
    });

    let yMid = -220;
    colImpl.forEach(n => {
      n.targetX = X_MID;
      n.targetY = yMid;
      yMid += 55;
    });

    let yRight = -220;
    colTests.forEach(n => {
      n.targetX = X_RIGHT;
      n.targetY = yRight;
      yRight += 55;
    });

    let yKernel = Math.max(yMid + 40, 180);
    let xK = X_MID - ((colKernels.length - 1) * 70) / 2;
    colKernels.forEach(n => {
      n.targetX = xK;
      n.targetY = yKernel;
      xK += 70;
    });

    if (this.networkView.startNodePositionTransition) {
      this.networkView.startNodePositionTransition();
    }

    // Update Slice Info Bar
    this._updateSliceInfoBar(slice);
  }

  _updateSliceInfoBar(slice) {
    let bar = document.getElementById("slice-info-bar");
    if (!bar) return;

    bar.style.display = "flex";

    const titleEl = document.getElementById("slice-title-text");
    if (titleEl) {
      titleEl.textContent = `${slice.story_id}: ${slice.title}`;
    }

    const statsEl = document.getElementById("slice-stats-badges");
    if (statsEl) {
      const s = slice.summary;
      statsEl.innerHTML = `
        <span class="slice-stat-pill criteria">📋 ${s.criteria_count} Criteria</span>
        <span class="slice-stat-pill impl">⚙️ ${s.impl_count} Impl</span>
        <span class="slice-stat-pill tests">🛡️ ${s.test_count} Tests</span>
        <span class="slice-stat-pill ${s.all_verified ? 'verified' : 'gap'}">
          ${s.all_verified ? '✅ Fully Verified' : `⚠️ ${s.gap_count} Gaps`}
        </span>
      `;
    }

    const exportBtn = document.getElementById("btn-export-slice-pack");
    if (exportBtn) exportBtn.style.display = "inline-flex";
  }

  exportContextPack(storyId) {
    const slice = this.featureSlices[storyId];
    if (!slice || !slice.context_pack) {
      if (window.showToast) window.showToast("No context pack available for this story.");
      return;
    }

    navigator.clipboard.writeText(slice.context_pack).then(() => {
      if (window.showToast) {
        window.showToast(`📦 Feature Context Pack for ${storyId} copied to clipboard! Ready for AI prompt.`);
      }
    }).catch(err => {
      console.error("Clipboard copy failed:", err);
      // Fallback prompt dialog
      prompt("Copy Feature Context Pack:", slice.context_pack);
    });
  }
}

if (typeof window !== "undefined") {
  window.FeatureLensEngine = FeatureLensEngine;
}
