---
name: react
description: Component, state and accessibility rules for React
---

# react

- Keep components small and state as local as possible.
- Every interactive element is reachable and labelled for assistive technology.
- Fetch data in one place and handle loading, empty and error states.
- Test behaviour through the rendered output, not implementation details.
- Decide for each route what renders on the server, and keep server-only values out of client code.

## When to use it

Use this pack when you deliver a React, Next.js or Vite + React frontend.

## Not for

- Web guidance for any framework: use `web`.
- Native mobile apps: use `ext-react-native`.
- API and backend services: use `api`.

## Suggested story shape

1. `/ag-plan`: name the routes, components and data-fetch boundaries in the acceptance criteria.
2. `/ag-build`: write component and route tests first, for example with React Testing Library or Playwright.
3. Architecture and security review: check for XSS, CSRF and secrets that reach the client.
4. `/ag-ship`: record the test evidence for each criterion.
