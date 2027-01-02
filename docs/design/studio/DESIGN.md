# Studio design: Calm workspace

Chosen by Navid on 2027-01-02. Made in Stitch (private project "Agtoosa Studio"). DEV-427 and DEV-428 build it by hand in Studio's own HTML, CSS and JavaScript; no Stitch code is used.

Screens: [Home](home.png), [Graph](graph.png), [Specs](specs.png), [Plan](plan.png), [Agents](agents.png). They show layout and style only. Their dates, review results, spec text and story lists are examples, not project facts.

## Rules

- A left sidebar holds Home, Graph, Specs, Plan and Agents. A top bar holds search, the version and Help.
- One main message per screen, first and largest. Everything else is a plain row or list.
- Flat surfaces and thin borders. No glow, gradients, glass or emoji. Icons are simple inline SVG lines.
- State is always an icon plus words. Colour never carries it alone.
- Cards are as tall as their content. Text is never clipped.
- Sentence case and everyday words.

## Values

| Use | Value |
|---|---|
| Page, surface, raised surface, pointed-at control | `#121316`, `#1b1b1f`, `#1f1f23`, `#292a2e` |
| Text, secondary text, quiet text | `#e3e2e6`, `#c2c6d6`, `#a5a9b8` |
| Border, strong border | `#424754`, `#8c909f` |
| Accent, text on accent | `#adc6ff`, `#002e6a` |
| Problem, warning | `#ffb4ab`, `#ffb786` |
| Page title, section title, body, small | 24px, 18px, 14px, 12px |
| Spacing | 4, 8, 16, 24, 32px |
| Corner radius | 4px |

Fonts come from the system (`-apple-system`, `Segoe UI`, `Roboto`), so Studio loads nothing from the network.

## Where this differs from the pictures

- "Run review again" copies `agtoosa review`; the page does not run it.
- Graph keeps an Export button beside its title.
- Plan's estimate command is `agtoosa plan set DEV-123 estimate=2`.
- Below 900px wide the sidebar becomes a row of sections at the top.
