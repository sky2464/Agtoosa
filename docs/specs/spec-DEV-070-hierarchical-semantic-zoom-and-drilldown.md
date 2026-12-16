# DEV-070: Hierarchical Semantic Zoom & Subsystem Drilldown Engine

> **Cycle:** DEV-070  
> **Milestone:** Milestone 20 (Actionable Architecture Playbooks & Flow Visualization)  
> **Status:** Completed  
> **Type:** Progressive Disclosure, Semantic Zoom & Level of Detail (LOD)  

---

## 1. Problem Statement

A primary reason the Agtoosa Studio Dependency Graph (`view-network`) feels like "everything all in one" is the absence of **Hierarchical Level of Detail (LOD)**. 

Currently, every leaf symbol (minor functions, variables, test fixtures, classes) exists on the exact same visual plane as major subsystem hubs. When an architect zooms out to inspect the overall repository architecture, their screen is cluttered with hundreds of microscopic dots. Conversely, when zoomed into a specific class, they lose contextual awareness of which subsystem they are inside.

Software architecture is fundamentally hierarchical:
$$\text{System} \longrightarrow \text{Subsystems / Containers} \longrightarrow \text{Modules / Files} \longrightarrow \text{Symbols (Classes & Functions)}$$

The Dependency Graph must implement **Semantic Zoom**: the visual representation of components must change based on zoom depth and user focus, progressively disclosing detail only as the user dives deeper.

---

## 2. Acceptance Criteria

- **AC-1 (Three Distinct Levels of Detail - LOD)**:
  - The visualization engine SHALL compute visual granularity dynamically based on viewport scale $z$:
    - **LOD 1: Macro Architecture (Zoom $z < 0.65$)**:
      - Leaf symbols (functions, variables) SHALL be hidden.
      - The canvas SHALL display only the **6–8 Subsystem Container Blocks** (e.g. `CLI Layer`, `Core Engine`, `AST Parser`, `SQLite Store`).
      - Edges SHALL be aggregated into **Conduit Super-Pipes** with width proportional to total cross-subsystem call volume and badges indicating total connection count (e.g. `34 calls ➔`).
    - **LOD 2: Module & File Hierarchy ($0.65 \le z < 1.8$)**:
      - Subsystem containers expand into structured boundary hulls.
      - Core **File Nodes** (e.g. `polyglot.py`, `store.py`) become visible inside their parent subsystem hulls.
      - Aggregated file-to-file dependency edges are drawn; minor internal helper symbols remain clustered or collapsed.
    - **LOD 3: Micro Symbol DAG ($z \ge 1.8$)**:
      - Full micro-level inspection: Classes, methods, functions, and line-level dependencies are revealed.
      - Detailed type badges, docstrings, and parameter signatures become readable on hover.

- **AC-2 (Breadcrumb Drilldown Bar)**:
  - An interactive breadcrumb navigation bar SHALL sit above the canvas:
    $$\text{Architecture Overview} \ \blacktriangleright \ \text{AST Parser Subsystem} \ \blacktriangleright \ \text{polyglot.py} \ \blacktriangleright \ \text{PolyglotASTParser}$$
  - Clicking any segment of the breadcrumb SHALL smoothly zoom out and re-center on that hierarchical level.

- **AC-3 (Click-to-Drilldown Navigation)**:
  - Double-clicking any Subsystem Container at LOD 1 SHALL automatically:
    1. Smoothly tween-zoom and center into that subsystem.
    2. Transition viewport rendering into LOD 2/3.
    3. Isolate external connections to show only inbound conduits entering from the left and outbound conduits exiting to the right.

- **AC-4 (Anti-Collision Label Optimization)**:
  - Text label collision algorithms SHALL guarantee zero overlapping text:
    - If two node labels would overlap at the current zoom level, the label with higher PageRank centrality score SHALL be rendered, and the lower-scoring label SHALL be suppressed until hovered or zoomed in.

- **AC-5 (Subsystem Container Health Badges)**:
  - At LOD 1 and LOD 2, each subsystem container header SHALL display real-time summary indicators:
    - Entity count pill (e.g. `38 entities`).
    - Modularity index / Cohesion score.
    - Cyclic warning indicator if any internal circular dependency exists within that subsystem.

---

## 3. Mathematical & Algorithmic Specifications

### Semantic Zoom Scale Function
Let $z \in [z_{\min}, z_{\max}]$ be the current canvas camera zoom level. The active Level of Detail $\text{LOD}(z)$ is defined by:

$$\text{LOD}(z) = \begin{cases}
1 \ (\text{Macro Subsystem}) & \text{if } z < 0.65 \\
2 \ (\text{File Containers}) & \text{if } 0.65 \le z < 1.80 \\
3 \ (\text{Symbol Micro-DAG}) & \text{if } z \ge 1.80
\end{cases}$$

### Conduit Pipe Aggregation
Let $D_A, D_B \subset V$ be two distinct subsystem domains. The conduit weight $W(D_A, D_B)$ representing macro traffic is:

$$W(D_A, D_B) = \sum_{u \in D_A} \sum_{v \in D_B} \mathbf{1}_{\{(u, v) \in E\}}$$

The conduit visual stroke width $w_{\text{conduit}}$ is bounded between 2px and 12px using logarithmic scaling:

$$w_{\text{conduit}} = 2 + 10 \cdot \frac{\ln(1 + W(D_A, D_B))}{\ln(1 + W_{\max})}$$

This prevents high-traffic connections from overwhelming the canvas while preserving relative volume perception.

---

## 4. Tasks & Deliverables

- [x] **Task 62.1**: Implement dynamic LOD threshold calculations and conduit aggregation in `agtoosa/graph/web/js/lod_engine.js`.
- [x] **Task 62.2**: Add breadcrumb navigation bar UI in `agtoosa/graph/web/index.html` and connect with zoom camera state in `network_view.js`.
- [x] **Task 62.3**: Build double-click drilldown camera tween animations with easing functions in `network_view.js`.
- [x] **Task 62.4**: Implement quadtree-based bounding box label collision avoidance to eliminate text clipping.
- [x] **Task 62.5**: Write automated visualizer tests in `tests/test_semantic_zoom.py` verifying correct LOD state transitions across zoom levels.
