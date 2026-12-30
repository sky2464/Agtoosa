---
name: react
description: Component, state and accessibility rules for React
---

# react

- Keep components small and state as local as possible.
- Every interactive element is reachable and labelled for assistive technology.
- Fetch data in one place and handle loading, empty and error states.
- Test behaviour through the rendered output, not implementation details.

## When to use it

Use this pack when the main thing you deliver is a React, Next.js or Vite + React front end.

- Write component, route and hydration criteria that map to UI tests.
- Name the data-fetch boundary of each route in the spec.
- Keep server-only values out of the client bundle.

## What it does not cover

- Front ends without React: see `web`.
- Native mobile apps.
- Backend services: see `api`.

## Suggested story shape

1. `/ag-plan`: list the routes and components, the data-fetch boundaries and the criteria.
2. `/ag-build`: test components and routes through what is rendered, then check for XSS, CSRF and secrets in client code.
3. `/ag-ship`: release only when every criterion has a passing test or saved evidence.
