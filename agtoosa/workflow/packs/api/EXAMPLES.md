---
name: api
description: Examples for the api pack
---

# Examples: api

## Install

```bash
agtoosa registry show api
agtoosa registry install api --yes
```

The first command lists the files. The second writes them under `.agtoosa/packs/api/api/`.

## Example story

```bash
agtoosa spec new "Add cursor pagination to GET /orders" --goal "Add cursor pagination to GET /orders" --change feature
```

Criteria that can be checked:

- `GET /orders?limit=2` returns 2 orders and a `next_cursor`.
- An unknown cursor returns 400 in the shared error shape.
- A caller without the `orders:read` scope gets 403 and no order data.
