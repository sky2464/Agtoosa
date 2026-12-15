// ==========================================
// Agtoosa Studio: 4-Tier Directional Pipeline Swimlane Layout (DEV-061)
// Strict Left-to-Right Architecture DAG & Inversion Detector
// ==========================================

const SWIMLANE_TIERS = [
  {
    id: 1,
    title: "Tier 1: Ingress & Client Entrypoints",
    badge: "Ingress",
    subtitle: "CLI, MCP Stdio Server, Distributed Runtimes",
    color: "#38bdf8",
    domains: ["CLI Layer", "Native MCP Protocol", "Distributed Services & Runtimes"]
  },
  {
    id: 2,
    title: "Tier 2: Processing & AST Analysis",
    badge: "Core & AST",
    subtitle: "Polyglot Parsers, Domain Models, Specs & Delivery",
    color: "#818cf8",
    domains: ["AST Parser Subsystem", "Core Engine", "Specifications & Delivery"]
  },
  {
    id: 3,
    title: "Tier 3: Knowledge State & Storage",
    badge: "Persistence",
    subtitle: "SQLite Relational Store, FTS5 Indexes, Metrics",
    color: "#0ea5e9",
    domains: ["Knowledge Graph & Storage"]
  },
  {
    id: 4,
    title: "Tier 4: Verification & Governance",
    badge: "Quality Gates",
    subtitle: "Automated Test Suites, Audit Proofs, ADRs",
    color: "#10b981",
    domains: ["Verification & Quality", "Decisions & Architecture"]
  }
];

const domainToTierMap = new Map();
SWIMLANE_TIERS.forEach(t => {
  t.domains.forEach(d => domainToTierMap.set(d, t.id));
});

function getTierForDomain(domain) {
  return domainToTierMap.get(domain) || 2;
}

class SwimlaneLayoutEngine {
  constructor() {
    this.laneSpacing = 440;
    this.laneWidth = 260;
    this.nodeRowHeight = 36;
    this.subColSpacing = 72;
  }

  computeLayout(nodes) {
    // Group nodes by Tier (1 to 4)
    const tierNodes = { 1: [], 2: [], 3: [], 4: [] };
    nodes.forEach(n => {
      const tierId = getTierForDomain(n.domain);
      n.tier = tierId;
      tierNodes[tierId].push(n);
    });

    // Compute coordinates for each tier
    Object.entries(tierNodes).forEach(([tierIdStr, tNodes]) => {
      const tierId = parseInt(tierIdStr, 10);
      const centerX = (tierId - 2.5) * this.laneSpacing;

      // Sort nodes: Hubs first, then classes, then files, then functions
      tNodes.sort((a, b) => {
        if (a.is_hub !== b.is_hub) return a.is_hub ? -1 : 1;
        const typeOrder = { class: 1, file: 2, story: 3, function: 4, test: 5, variable: 6 };
        const orderA = typeOrder[a.type] || 99;
        const orderB = typeOrder[b.type] || 99;
        if (orderA !== orderB) return orderA - orderB;
        return (b.hub_score || 0) - (a.hub_score || 0);
      });

      // Layout in 2 or 3 micro-columns to prevent excessive vertical elongation
      const numCols = tNodes.length > 24 ? 3 : (tNodes.length > 8 ? 2 : 1);
      const totalRows = Math.ceil(tNodes.length / numCols);
      const totalHeight = totalRows * this.nodeRowHeight;
      const startY = -Math.min(380, totalHeight / 2);

      tNodes.forEach((n, idx) => {
        const colIdx = idx % numCols;
        const rowIdx = Math.floor(idx / numCols);
        const colOffsetX = (colIdx - (numCols - 1) / 2) * this.subColSpacing;
        const posY = startY + rowIdx * this.nodeRowHeight;

        n.swimX = centerX + colOffsetX;
        n.swimY = posY;
      });
    });

    return {
      tiers: SWIMLANE_TIERS.map(t => {
        const centerX = (t.id - 2.5) * this.laneSpacing;
        return {
          ...t,
          centerX: centerX,
          width: this.laneWidth,
          count: (tierNodes[t.id] || []).length
        };
      })
    };
  }

  classifyEdge(sourceNode, targetNode) {
    const sTier = sourceNode.tier || getTierForDomain(sourceNode.domain);
    const tTier = targetNode.tier || getTierForDomain(targetNode.domain);

    if (sTier < tTier) {
      return "forward"; // Normal pipeline dependency (left-to-right)
    } else if (sTier === tTier) {
      return "intra"; // Cohesive dependency within same architectural layer
    } else {
      return "inversion"; // Backward crossing / architectural violation!
    }
  }
}

if (typeof window !== "undefined") {
  window.SWIMLANE_TIERS = SWIMLANE_TIERS;
  window.SwimlaneLayoutEngine = SwimlaneLayoutEngine;
  window.getTierForDomain = getTierForDomain;
}
