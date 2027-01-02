# DEV-427: Studio's calm new look and layout

> **Cycle:** DEV-427  
> **Status:** Build-ready  
> **Target version:** 0.1.10  
> **Change:** feature  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- The Graph banner hides overflow and is allowed to shrink inside a column, which cuts off its title and last line.
- The metrics strip is fixed at 48px and repeats the cards below it.
- The card grid stretches short cards and leaves most of a wide screen empty; Agents has no page title.
- Studio is one bundled file with no outside requests; tests read its section names and element ids.
- The chosen design and its values are in `docs/design/studio/DESIGN.md`.

### Asked and answered

- **Q1**: Which direction should Studio use: A (dark, left sidebar), B (light, top navigation), or A with a light theme option? **Answer:** "A should be fine for now."
- The person was shown the 20 findings and the three-story order first and said: "good! have this ones and also work with stitch mcp and improve the overal user expireance to get most in simplest and exsiting professional way and look" (2027-01-02).

### Decisions

- **Scope**: findings 10 to 13 and the Calm workspace design on all five sections and every existing Graph view
- **Excluded**: a light theme, a phone app, new charts, new server actions, wording changes that belong to DEV-428
- **Constraints**: existing HTML, CSS and JavaScript only; no new dependencies, web fonts or network requests; every current Graph view, Export, Help, search and the exported offline page keep working
- **Proof**: layout tests plus screenshots of all five sections at 1440, 1024 and 390 pixels wide, checked against the design
- **Risks**: the graph canvas measures its container, so a sidebar can break its sizing; about 85 inline styles can override the new theme
- **Open**:

### Assumptions

- None recorded.

## 1. Goal Contract

- Outcome: Studio's five sections share one simple dark layout in which nothing is clipped, cramped or stretched
- Success proof: Layout tests and browser screenshots at 1440, 1024 and 390 pixels match docs/design/studio

## 2. Acceptance Criteria

- **AC-1**: Home, Graph, Specs, Plan and Agents are in a left sidebar on every screen, and search, version and Help are in the top bar; below 900 pixels the sections become a top row.
- **AC-2**: All sections and Graph views use the colours, sizes and spacing in `docs/design/studio/DESIGN.md`, with no glow, gradient, glass effect or emoji in the page's own controls.
- **AC-3**: At 1440, 1024 and 390 pixels wide no text is clipped and the page does not scroll sideways, including the whole Graph status area.
- **AC-4**: The metrics strip is gone; each of its facts that is still true appears once, on the Graph overview.
- **AC-5**: Cards are as tall as their content, pages use the available width, and every section has one page title.
- **AC-6**: Architecture map, Dependencies, Risk and health, Delivery, Blast radius, Export, Help and search all still open and work, and the dependency graph fits its area after a resize.
- **AC-7**: Text contrast is at least 4.5 to 1, every control works by keyboard with visible focus, and the page makes no request outside its own server.

## 3. Tasks

- [x] **Task 1.1**: Build the shared frame. Do: add the sidebar, top bar and design values, and remove the metrics strip. Change only: `agtoosa/graph/web/index.html`, `agtoosa/graph/web/css/theme.css`, `agtoosa/graph/web/css/layout.css`, `agtoosa/graph/web/js/state.js`, `agtoosa/graph/web/js/app.js`, `tests/test_studio_layout.py`, `tests/test_studio_api.py`, `tests/test_visualizer.py`, `tests/test_genesis_onboarding.py`, `tests/studio_dom_stub.js`. Leave alone: server routes and session handling. Test: python -m pytest -q tests/test_studio_layout.py tests/test_studio_api.py tests/test_visualizer.py tests/test_genesis_onboarding.py. Done when: python -m pytest -q tests/test_studio_layout.py tests/test_studio_api.py tests/test_visualizer.py tests/test_genesis_onboarding.py passes. Criteria: AC-1, AC-2, AC-4, AC-7.
- [x] **Task 1.2**: Lay out the five sections. Do: apply the design to Home, Graph overview, Specs, Plan and Agents, and fix clipping, stretched cards and the missing title. Change only: `agtoosa/graph/web/index.html`, `agtoosa/graph/web/css/views.css`, `agtoosa/graph/web/js/home_view.js`, `agtoosa/graph/web/js/specs_view.js`, `agtoosa/graph/web/js/plan_view.js`, `agtoosa/graph/web/js/agents_view.js`, `agtoosa/graph/web/js/runs_view.js`, `tests/test_studio_layout.py`, `tests/test_studio_scripts.py`, `tests/test_studio_runs.py`. Leave alone: what each screen's data means. Test: python -m pytest -q tests/test_studio_layout.py tests/test_studio_scripts.py tests/test_studio_runs.py. Done when: python -m pytest -q tests/test_studio_layout.py tests/test_studio_scripts.py tests/test_studio_runs.py passes. Criteria: AC-3, AC-5.
- [x] **Task 1.3**: Move the other Graph views over. Do: restyle the remaining views and check sizing, search, Export and Help in a real browser. Change only: `agtoosa/graph/web/css/views.css`, `agtoosa/graph/web/css/layout.css`, `agtoosa/graph/web/js/network_view.js`, `agtoosa/graph/web/js/c4_view.js`, `agtoosa/graph/web/js/radar_view.js`, `agtoosa/graph/web/js/delivery_view.js`, `agtoosa/graph/web/js/blast_view.js`, `agtoosa/graph/web/js/drawer.js`, `agtoosa/graph/web/js/feature_lens.js`, `agtoosa/graph/web/js/project_lens.js`, `agtoosa/graph/web/js/playbooks.js`, `tests/test_studio_layout.py`, `tests/test_semantic_zoom.py`, `docs/design/studio/DESIGN.md`. Leave alone: graph layout calculations. Test: python -m pytest -q tests/test_studio_layout.py tests/test_semantic_zoom.py tests/test_playbooks.py tests/test_swimlane_layout.py. Done when: python -m pytest -q tests/test_studio_layout.py tests/test_semantic_zoom.py tests/test_playbooks.py tests/test_swimlane_layout.py passes. Criteria: AC-2, AC-3, AC-6.

## 4. Dependencies

- DEV-426

## Approval

- 2027-01-02: approved by Navid (spec e8d0a591cc9a), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_studio_layout.py tests/test_studio_api.py tests/test_visualizer.py tests/test_genesis_onboarding.py tests/test_studio_server.py` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q tests/test_studio_layout.py tests/test_studio_scripts.py tests/test_studio_runs.py` passed (exit 0)
- 2027-01-02 Task 1.3: `python -m pytest -q tests/test_studio_layout.py tests/test_semantic_zoom.py tests/test_playbooks.py tests/test_swimlane_layout.py` passed (exit 0)
