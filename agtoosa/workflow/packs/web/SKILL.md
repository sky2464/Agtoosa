---
name: web
description: Web delivery basics: performance, SEO and accessibility
---

# web

- Measure Core Web Vitals before and after a change.
- One h1 per page, descriptive titles and meta descriptions.
- Images have dimensions, alt text and modern formats.
- Ship less JavaScript; defer what is not needed to first paint.

## When to use it

Use this pack when you deliver a web application or site in any framework: browser UI, server-rendered pages, a single-page app or a static front end.

## Not for

- React, Next.js or Vite details: use `react`.
- Native mobile apps: use `ext-react-native`.
- Infrastructure hardening: use `infra`.

## Suggested story shape

1. `/ag-plan`: name the pages, routes and acceptance criteria, including accessibility.
2. `/ag-build`: write UI and API contract tests first.
3. Architecture and security review: check for XSS, CSRF and session threats.
4. `/ag-ship`: record the before and after measurements.
