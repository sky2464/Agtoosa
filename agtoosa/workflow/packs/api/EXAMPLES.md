---
name: api-examples
description: Worked example for the api pack
---

# API pack: examples

## Install it

```bash
agtoosa registry show api            # what would be written
agtoosa registry install api --yes   # writes .agtoosa/packs/api/
```

Then point your assistant at the rules: "Read `.agtoosa/packs/api/api/SKILL.md` and follow it for this story."

## Example story: Add a paginated `GET /orders` endpoint

Acceptance criteria that follow the rules:

- `GET /orders?limit=50` returns 200 with `items` and `next_cursor`.
- `limit=0` and `limit=1001` return 400 in the shared error shape.
- A caller without the `orders:read` scope gets 403 and no order data.
- Existing clients of `GET /orders/{id}` see an unchanged response.

Tests to write first:

- Contract test for the 200 shape, including an empty page.
- Boundary tests for `limit`.
- Authorisation test with a caller from another tenant.

The example shows the shape of a good story. It is not proof that your change works; record your own test results.
