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

Use this pack when the main thing you deliver is a web application or site on any stack: server-rendered, single-page or static.

- Write the pages, routes and browser checks into the criteria.
- Set the accessibility and performance limits before building.
- Map UI and API-client behaviour to tests.

## What it does not cover

- React, Next.js or Vite + React specifics: see `react`.
- Native mobile apps.
- Infrastructure hardening: see `infra`.

## Suggested story shape

1. `/ag-plan`: list the pages, routes and criteria, with a limit for each metric you care about.
2. `/ag-build`: test against the UI and API contract, then check for XSS, CSRF and session threats in the review.
3. `/ag-ship`: release only when every criterion has a passing test or saved evidence.
