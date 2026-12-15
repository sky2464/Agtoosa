# DEV-063: Feature & User Story Slice Lens

> **Cycle:** DEV-063  
> **Milestone:** Milestone 20 (Actionable Architecture Playbooks & Flow Visualization)  
> **Status:** Completed  
> **Type:** Domain Traceability, Feature Slicing & Requirements Mapping  

---

## 1. Problem Statement

Engineers and AI coding agents rarely work on an entire repository simultaneously; they work on **individual features, user stories, bug fixes, or specifications** (e.g. `DEV-004: Native MCP Server` or `DEV-020: Dead Code Pruner`).

Currently, when an engineer opens Agtoosa Studio's Dependency Graph to understand how a specific feature is built, they are forced to mentally filter out hundreds of unrelated symbols (distributed runtimes, CLI flag parsers, unrelated database models). 

Agtoosa already maintains deep traceability linkages between:
$$\text{Specification (docs/specs/)} \longleftrightarrow \text{Acceptance Criteria} \longleftrightarrow \text{Code Implementation} \longleftrightarrow \text{Automated Tests}$$

However, this traceability is trapped in tabular cards (`view-pipeline`) and is not integrated into the visual Dependency Graph. The Dependency Graph needs a **Feature & User Story Slice Lens** that instantly isolates the vertical architectural slice powering any selected requirement.

---

## 2. Acceptance Criteria

- **AC-1 (Feature & Story Lens Selector)**:
  - The Dependency Graph toolbar SHALL provide a **Feature / Story Lens** dropdown listing all indexed specifications (`DEV-001` through `DEV-059`) and functional modules.
  - The selector SHALL support quick fuzzy search (e.g. typing `"mcp"`, `"curv"`, or `"parser"` filters the story list).

- **AC-2 (Vertical Architectural Slice Isolation)**:
  - WHEN a story lens (e.g. `DEV-004: Native MCP Server`) is selected:
    - The Dependency Graph SHALL extract and render ONLY the subgraph of nodes directly participating in that story:
      1. The **Story Node** and its child **Acceptance Criteria**.
      2. The **Concrete Implementation Units** (classes, functions, files) implementing those criteria.
      3. The **Automated Unit Tests** verifying the implementation.
      4. The **Immediate External Dependencies** (1-hop shared utilities) consumed by the feature.
    - All other unrelated symbols in the repository SHALL be completely hidden from the canvas, reducing visual noise by >80%.

- **AC-3 (Implementation Gap & Proof Visualization)**:
  - Within the feature slice:
    - Implementation nodes verified by passing automated tests SHALL render with crisp emerald halos (`#10b981`) and verification badges (`✅ Verified`).
    - Acceptance criteria lacking code links or test proofs SHALL render in dashed amber borders (`#f59e0b`) labeled `⚠️ Unverified Gap`.
    - This turns the Dependency Graph into an actionable delivery progress board in motion.

- **AC-4 (1-Click Feature Context Pack Export)**:
  - When a feature lens is active, the Export button SHALL configure the context pack specifically for that vertical slice:
    - Generates a bounded LLM prompt pack containing the story specification, acceptance criteria, involved source symbols, and test signatures.
    - Slashes token overhead for AI assistants (Cursor, Claude, Antigravity) by feeding only the relevant vertical slice.

- **AC-5 (Cross-Feature Coupling / Shared Kernel Detection)**:
  - The user SHALL be able to select two or more stories simultaneously (e.g. `DEV-001 Native Graph` + `DEV-003 Context RAG`) to visually highlight **Shared Kernels**:
    - Nodes shared between both stories glow in purple (`#c084fc`), revealing shared infrastructure and potential coupling bottlenecks.

---

## 3. Mathematical & Graph Query Formulation

### Feature Slice Subgraph Extraction
Let $G = (V, E)$ be the repository knowledge graph. Let $s \in V$ be a target story node ($\text{type}(s) = \text{STORY}$). The vertical slice node set $V_{\text{slice}}(s)$ is defined as:

$$V_{\text{slice}}(s) = \{s\} \cup \text{Criteria}(s) \cup \text{Impl}(s) \cup \text{Tests}(s) \cup \text{SharedKernel}(s)$$

Where:
1. $\text{Criteria}(s) = \{c \in V \mid (s, c) \in E \land \text{type}(c) = \text{CRITERION}\}$
2. $\text{Impl}(s) = \{u \in V \mid \exists c \in \text{Criteria}(s) : (c, u) \in E\}$
3. $\text{Tests}(s) = \{t \in V \mid \exists u \in \text{Impl}(s) : (t, u) \in E \land \text{type}(t) = \text{TEST}\}$
4. $\text{SharedKernel}(s) = \{k \in V \mid \exists u \in \text{Impl}(s) : (u, k) \in E \land \text{is\_hub}(k)\}$

The induced subgraph $G[V_{\text{slice}}(s)]$ produces a compact, fully explainable vertical pipeline typically containing 12 to 28 nodes instead of hundreds.

---

## 4. Tasks & Deliverables

- [x] **Task 63.1**: Implement `extract_feature_slice(story_id)` in `agtoosa/graph/store.py` and `visualizer.py` extracting story criteria, implementation symbols, and test edges.
- [x] **Task 63.2**: Add the Story / Feature Lens dropdown and filtering pipeline in `agtoosa/graph/web/js/network_view.js`.
- [x] **Task 63.3**: Create status styling for verified nodes (`✅`) vs implementation gaps (`⚠️`) in `agtoosa/graph/web/css/views.css`.
- [x] **Task 63.4**: Integrate 1-click Bounded Feature Context Pack generation into the Studio Drawer.
- [x] **Task 63.5**: Write automated test suite in `tests/test_feature_lens.py` ensuring exact subgraph extraction and zero leakage of unrelated nodes.
