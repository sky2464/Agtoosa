# DEV-062: Interactive Scenario Playbooks & Step-by-Step Architecture Flow Stepper

> **Cycle:** DEV-062  
> **Milestone:** Milestone 20 (Actionable Architecture Playbooks & Flow Visualization)  
> **Status:** Completed  
> **Type:** UX Architecture, Execution Tracing & Interactive Storyboards  

---

## 1. Problem Statement

In Agtoosa Studio (`http://127.0.0.1:8081/`), the **🌐 Dependency Graph** (`agtoosa/graph/web/js/network_view.js`) renders all symbols—classes, functions, files, modules, and tests—simultaneously on an unconstrained 2D canvas using sunflower spiral packings.

While geometrically uniform, this "all-in-one" canvas produces severe cognitive friction:
1. **The Node-Link Hairball Problem**: Developers and architects are presented with hundreds of dots and crossing edges, requiring aimless zooming and panning to understand relationships.
2. **Lack of Directionality & Temporal Flow**: Static dependency graphs do not convey *how software executes*. They show what is connected to what, but not the causal order of operations when commands or events occur.
3. **No Guided Onboarding or Narrative**: New contributors or AI agents looking at the graph cannot answer fundamental operational questions like: *"What happens end-to-end when a user runs `agtoosa graph build`?"* or *"How does an AI prompt flow through the MCP server to retrieve bounded subgraphs?"*

The Dependency Graph requires a first-class **Interactive Scenario Playbook** mode that transforms static node clusters into step-by-step, animated execution storyboards.

---

## 2. Acceptance Criteria

- **AC-1 (Playbook Selector Toolbar)**:
  - The Dependency Graph toolbar SHALL provide a **Playbook Selector** dropdown with pre-configured operational scenarios:
    1. `Ingestion & Indexing Flow`: `CLI Ingress ➔ Scanner ➔ AST Polyglot Parser ➔ SQLite Store ➔ Metrics Engine`.
    2. `AI Agent Context RAG Flow`: `MCP Stdio Server ➔ Bounded Subgraph Extractor ➔ Submodular Optimizer ➔ Context Pack Synthesis`.
    3. `Architecture Quality Gate`: `Pre-Commit Hook ➔ Tarjan Cycle Detector ➔ Layer Boundary Verifier ➔ Review Report`.
    4. `Refactoring & Decoupling Flow`: `Dead Code Pruning ➔ Cycle Decoupler ➔ Interface Synthesis ➔ Atomic Patch Snapshot`.
    5. `End-to-End Visualizer Serving`: `CLI View Command ➔ SQLite Hydration ➔ Metrics Scoring ➔ HTTP Server ➔ Web Studio Assets`.

- **AC-2 (Interactive Stepper Controls)**:
  - The UI SHALL render a dedicated playbook control bar with:
    - **Step Indicator**: Current step name, step number (e.g. `Step 2 of 5: AST Extraction`), and total steps.
    - **Navigation Buttons**: `Previous Step` (`◀`), `Next Step` (`▶`), and `Play / Pause` (`⏯`).
    - **Speed Control**: Playback speed selector (`0.5x`, `1x`, `2x`).
    - **Timeline Scrubber**: Clickable/draggable track to jump directly to any step in the sequence.

- **AC-3 (Focus Highlighting & Dynamic Attenuation)**:
  - WHEN a playbook step is active:
    - Symbols and conduits participating in the active step SHALL be highlighted in high-contrast vibrant colors with glowing aura effects.
    - Non-participating nodes and edges SHALL be dynamically attenuated (opacity dimmed to `0.08–0.12`).
    - The camera SHALL smoothly pan and center (tween transition) on the active step's subsystem cluster.

- **AC-4 (Animated Energy Pulse Tracing)**:
  - WHEN stepping through or playing a scenario:
    - Canvas edges connecting the previous step to the current step SHALL render moving directional particle pulses (energy packets) along the line vector, visually demonstrating data flow and control transfer.

- **AC-5 (Narrative Explanation Card)**:
  - An inline, non-intrusive **Scenario Story Card** SHALL appear at the bottom or corner of the canvas detailing:
    - **Action**: High-level intent (e.g. *"Parsing Polyglot ASTs"*).
    - **Executing Components**: List of concrete functions/classes involved (e.g. `PolyglotASTParser.parse_file()`, `LanguageAdapterRegistry`).
    - **Data Transferred**: What data structures pass through (e.g. `Raw source code ➔ Symbol AST Nodes & Call Edges`).
    - **Direct Code Link**: Clickable link to inspect the implementation file and line number in the Slide-Over Drawer.

- **AC-6 (Custom Playbook Definition via JSON / Telemetry Traces)**:
  - The playbook engine SHALL consume a declarative schema (`PlaybookScenario`), allowing developers or runtime OpenTelemetry traces (`agtoosa/observability/traces.py`) to be automatically converted into replayable playbooks.

---

## 3. Architecture & Data Schema

### Playbook Schema Definition

```typescript
interface PlaybookStep {
  stepIndex: number;
  title: string;
  subsystem: string;
  targetNodeIds: string[];
  activeEdgeIds: string[];
  description: string;
  technicalDetails: {
    entrypoint: string;
    payloadType: string;
    targetModule: string;
  };
}

interface PlaybookScenario {
  id: string;
  name: string;
  description: string;
  category: "core_flow" | "ai_workflow" | "governance" | "telemetry";
  steps: PlaybookStep[];
}
```

### State Machine & Playback Control

```mermaid
stateDiagram-v2
    [*] --> Idle: View Loaded
    Idle --> PlaybookActive: Select Playbook
    PlaybookActive --> Stepping: Next / Prev Clicked
    PlaybookActive --> AutoPlaying: Play Clicked
    AutoPlaying --> AutoPlaying: Timer Tick (Next Step)
    AutoPlaying --> PlaybookActive: Pause Clicked / End Reached
    Stepping --> PlaybookActive: Step Highlighted
    PlaybookActive --> Idle: Exit Playbook Mode
```

---

## 4. Tasks & Deliverables

- [x] **Task 60.1**: Define standard system playbook scenarios in `agtoosa/graph/web/js/playbooks.js` mapping CLI, MCP, Parser, Store, and Review flows to concrete graph node IDs.
- [x] **Task 60.2**: Create the Playbook Stepper UI bar and Narrative Story Card in `agtoosa/graph/web/index.html` and style with `views.css`.
- [x] **Task 60.3**: Implement camera panning, focus attenuation (dimming), and glowing edge particle pulse animations in `agtoosa/graph/web/js/network_view.js`.
- [x] **Task 60.4**: Add trace-to-playbook conversion utility in `agtoosa/observability/traces.py` enabling real OpenTelemetry execution traces to be replayed as playbooks in Studio.
- [x] **Task 60.5**: Implement automated unit and visualizer tests in `tests/test_playbooks.py` verifying playbook schema integrity and node ID validity.
