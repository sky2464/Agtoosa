---
name: web
description: Examples for the web pack
---

# Examples: web

## Install

```bash
agtoosa registry show web
agtoosa registry install web --yes
```

The first command lists the files. The second writes them under `.agtoosa/packs/web/web/`.

## Example story

```bash
agtoosa spec new "Add a pricing page" --goal "Add a pricing page" --change feature
```

Criteria that can be checked:

- `/pricing` has one h1, a title and a meta description.
- Largest Contentful Paint is 2.5 s or less in the saved Lighthouse report.
- Every plan can be chosen with the keyboard alone.
