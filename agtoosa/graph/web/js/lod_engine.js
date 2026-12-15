// ==========================================
// Agtoosa Studio: Hierarchical Semantic Zoom & LOD Engine (DEV-062)
// 3 Levels of Detail, Logarithmic Conduit Pipes & Semantic Zoom
// ==========================================

class LODEngine {
  constructor() {
    this.LOD1_MAX_ZOOM = 0.65; // Macro Subsystems (< 0.65)
    this.LOD2_MAX_ZOOM = 1.80; // File & Container Level (0.65 <= z < 1.80)
    // LOD 3: Micro Symbol DAG (>= 1.80)
  }

  getLOD(zoom) {
    if (zoom < this.LOD1_MAX_ZOOM) {
      return 1; // Macro Subsystems
    } else if (zoom < this.LOD2_MAX_ZOOM) {
      return 2; // Module & File Containers
    } else {
      return 3; // Micro Symbol DAG
    }
  }

  getLODLabel(lod) {
    switch (lod) {
      case 1:
        return "LOD 1: Macro Architecture";
      case 2:
        return "LOD 2: Module & File Hierarchy";
      case 3:
        return "LOD 3: Micro Symbol DAG";
      default:
        return "LOD 2: Module Level";
    }
  }

  computeConduitPipes(domainConfig, conduitData) {
    if (!conduitData || conduitData.length === 0) return [];
    
    let maxCount = 1;
    conduitData.forEach(c => {
      if (c.count > maxCount) maxCount = c.count;
    });

    const lnMax = Math.log(1 + maxCount);

    return conduitData.map(c => {
      const sDom = domainConfig[c.source];
      const tDom = domainConfig[c.target];
      if (!sDom || !tDom) return null;

      // Logarithmic stroke width scaling: 2px to 11px
      const logWeight = Math.log(1 + c.count) / (lnMax || 1);
      const strokeWidth = 2 + 9 * logWeight;

      return {
        source: c.source,
        target: c.target,
        sourceX: sDom.cx,
        sourceY: sDom.cy,
        targetX: tDom.cx,
        targetY: tDom.cy,
        count: c.count,
        strokeWidth: strokeWidth,
        color: sDom.color || "#38bdf8"
      };
    }).filter(Boolean);
  }

  isNodeVisibleForLOD(node, lod, focusedDomain) {
    if (!node.visible) return false;

    // If focused on a specific domain, keep that domain's key entities visible
    if (focusedDomain && node.domain === focusedDomain) {
      if (lod === 1) return node.is_hub || node.type === "class" || node.type === "file";
      return true;
    }

    if (lod === 1) {
      // In Macro LOD, hide leaf functions and variables entirely to prevent hairball
      // Only keep top prominent hubs or files
      return node.is_hub && node.hub_score > 0.005;
    } else if (lod === 2) {
      // In Module/File LOD, show files, classes, stories, tests, and prominent hubs
      // Hide minor leaf variables
      return node.type !== "variable" && node.type !== "import";
    } else {
      // In Micro LOD, everything is visible
      return true;
    }
  }
}

if (typeof window !== "undefined") {
  window.LODEngine = LODEngine;
}
