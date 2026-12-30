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

Use this pack when the main thing you deliver is an API or backend service (REST, gRPC or workers) and no web UI is in scope.

- Write service contracts, auth boundaries and error envelopes into the spec.
- Map each acceptance criterion to an integration or contract test.
- Keep the threat model on injection, authorisation and data exposure.

## What it does not cover

- Web UI work: see `web` or `react`.
- Clusters and infrastructure as code: see `infra`.

## Suggested story shape

1. `/ag-plan`: freeze the OpenAPI, proto or route contracts in the acceptance criteria.
2. `/ag-build`: write contract tests before handlers, then check authentication, authorisation and secrets handling in the review.
3. `/ag-ship`: release only when every criterion has a passing test or saved evidence.
