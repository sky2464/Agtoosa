# DEV-061: Strict 4-Tier Directional Pipeline Swimlane Layout

> **Cycle:** DEV-061  
> **Milestone:** Milestone 20 (Actionable Architecture Playbooks & Flow Visualization)  
> **Status:** Completed  
> **Type:** Graph Layout Engine, Directional DAG & Visual Clarity  

---

## 1. Problem Statement

The current 2D canvas in Agtoosa Studio places nodes into radial sunflower spirals arranged in a circular orbit around the origin. While this avoids complete random scattering, it creates three fundamental architectural issues:

1. **Omnidirectional Edge Chaos**: Dependencies point in all directions (north, south, east, west, diagonally). The viewer cannot distinguish an ingress call from an internal call or a database write.
2. **Obscured Architectural Hierarchy**: Software architectures possess natural structural layers (e.g. Clean Architecture, Hexagonal, 3-Tier Layered). Radial layouts completely obscure these layer boundaries, making it impossible to see whether architectural constraints (e.g. "Core Engine must not import CLI") are being respected.
3. **Hidden Circular Crossings**: Backward dependencies that violate clean layering look identical to normal forward dependencies.

Developers need an organized **Directional Pipeline Swimlane DAG** where execution and dependency flow strictly from left to right across clearly demarcated architectural tiers.

---

## 2. Acceptance Criteria

- **AC-1 (4-Tier Horizontal Swimlanes)**:
  - The Dependency Graph SHALL support a **Pipeline Swimlane View** organizing nodes into four ordered vertical columns (swimlanes):
    - **Lane 1 (Ingress & Client Entrypoints)**: `CLI Layer`, `Native MCP Protocol`, `Distributed Services & Runtimes`.
    - **Lane 2 (Core Processing & AST Analysis)**: `AST Parser Subsystem`, `Core Engine`, `Specifications & Delivery`.
    - **Lane 3 (Knowledge State & Persistence)**: `Knowledge Graph & Storage` (SQLite, indexes, metrics).
    - **Lane 4 (Verification, Egress & Consumers)**: `Verification & Quality` (Test suites, audit proofs, living C4 wiki).

- **AC-2 (Strict Left-to-Right Edge Routing)**:
  - Edges between tiers SHALL be rendered as smooth horizontal cubic Bézier splines:
    $$B(t) = (1-t)^3 P_0 + 3(1-t)^2 t P_1 + 3(1-t) t^2 P_2 + t^3 P_3$$
  - The default forward flow SHALL route cleanly from Lane $k$ to Lane $k+1$ (or downstream), establishing an intuitive visual pipeline.

- **AC-3 (Backward-Edge & Architectural Violation Highlighting)**:
  - ANY edge pointing backward (from Lane $j$ to Lane $i$ where $j \ge i$, indicating a layer boundary crossing or cyclic dependency) SHALL be visually distinct:
    - Rendered in dashed crimson/amber (`#f43f5e`).
    - Routed along an arched overhead bypass curve to avoid cutting through lane bodies.
    - Badged with a `⚠️ Layer Inversion` tooltip explaining the architectural violation.

- **AC-4 (Sugiyama Layout Minimization of Crossings)**:
  - Within each swimlane, nodes SHALL be ordered vertically using barycentric heuristic sorting to minimize edge crossings between adjacent lanes.
  - Nodes with high in-degree or PageRank centrality SHALL be anchored centrally within their column, with secondary nodes stacked symmetrically.

- **AC-5 (View Mode Switcher Toolbar)**:
  - The Dependency Graph toolbar SHALL include an intuitive **Layout Switcher**:
    - `[ 🌊 Pipeline Swimlane ]`: Clean left-to-right 4-tier DAG.
    - `[ 📖 Scenario Playbook ]`: Step-by-step interactive workflow execution.
    - `[ 🪐 Sunflower Radial ]`: Free-form multi-domain cluster packing for broad topology auditing.
  - Transitions between layouts SHALL be smoothly interpolated (400ms spring-physics animation) so nodes visibly glide into their new positions.

- **AC-6 (Interactive Lane Filtering & Collapsing)**:
  - Each swimlane header SHALL provide a quick toggle to collapse or isolate that lane (e.g. *"Focus on Processing & Storage only"*), allowing developers to hide client entrypoints or test fixtures when examining internal logic.

---

## 3. Mathematical & Algorithmic Specifications

### Layer Mapping Function
Let $G = (V, E)$ be the dependency graph. Each node $v \in V$ is assigned a discrete layer rank $\ell(v) \in \{1, 2, 3, 4\}$ based on its architectural domain:

$$\ell(v) = \begin{cases}
1 & \text{if } \text{domain}(v) \in \{\text{CLI}, \text{MCP}, \text{Runtimes}\} \\
2 & \text{if } \text{domain}(v) \in \{\text{Parser}, \text{Core}, \text{Specs}\} \\
3 & \text{if } \text{domain}(v) \in \{\text{Knowledge Graph}, \text{Store}\} \\
4 & \text{if } \text{domain}(v) \in \{\text{Verification}, \text{Evidence}\}
\end{cases}$$

### Layer Inversion / Backward Edge Detection
An edge $e = (u, v) \in E$ is classified as a forward pipeline edge or an inverted feedback edge:

$$\text{Class}(e) = \begin{cases}
\text{Forward} & \text{if } \ell(u) < \ell(v) \\
\text{Intra-Layer} & \text{if } \ell(u) = \ell(v) \\
\text{Inverted (Violation)} & \text{if } \ell(u) > \ell(v)
\end{cases}$$

Backward edges directly flag inverted dependencies that violate clean layering or generate circular import traps.

### Barycentric Vertical Ordering Heuristic
For each lane $L_k = \{v \in V \mid \ell(v) = k\}$, order nodes $v \in L_k$ by their average neighbor position in lane $L_{k-1}$:

$$\text{barycenter}(v) = \frac{1}{|\text{In}(v)|} \sum_{u \in \text{In}(v)} y(u)$$

Sorting $L_k$ by $\text{barycenter}(v)$ systematically minimizes total edge crossings $\mathcal{X}(L_{k-1}, L_k)$.

---

## 4. Tasks & Deliverables

- [x] **Task 61.1**: Implement the `SwimlaneLayoutEngine` in `agtoosa/graph/web/js/swimlane_layout.js` computing tier coordinates, barycentric node sorting, and Bézier routing.
- [x] **Task 61.2**: Update `agtoosa/graph/web/js/network_view.js` to support multi-mode rendering (`swimlane`, `playbook`, `sunflower`) with smooth tween transitions.
- [x] **Task 61.3**: Add visual styling and layout containers for swimlane headers, tier badges, and overhead violation bypasses in `css/views.css`.
- [x] **Task 61.4**: Integrate inverted-edge layer detection with Agtoosa's review engine (`agtoosa/core/agent_rules.py`) to report layer violations in both CLI and Web Studio.
- [x] **Task 61.5**: Write automated test suite in `tests/test_swimlane_layout.py` verifying tier assignment, backward edge detection, and crossing minimization.
