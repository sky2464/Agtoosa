---
name: api
description: Design, version and test HTTP APIs
---

# api

- Describe every endpoint in a machine-readable contract before implementing it.
- Never break a released response shape; add fields, deprecate, then remove in a major version.
- Validate input at the boundary and return one consistent error shape.
- Test status codes, error shapes and pagination, not only the happy path.

## When to use it

Use this pack when the main thing you deliver is an API or a backend service (REST, gRPC or workers) with no web UI in scope.

## Not for

- Full-stack web UI work: use `web` or `react`.
- Cluster and infrastructure-as-code policy: use `infra`.

## Suggested story shape

1. `/ag-plan`: freeze the OpenAPI, proto or route contract in the acceptance criteria.
2. `/ag-build`: write failing contract tests before the handlers.
3. Architecture and security review: check authentication, authorisation and secrets handling.
4. `/ag-ship`: record the test evidence for each criterion.
