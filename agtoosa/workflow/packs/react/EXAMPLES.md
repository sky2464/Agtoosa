---
name: react
description: Examples for the react pack
---

# Examples: react

## Install

```bash
agtoosa registry show react
agtoosa registry install react --yes
```

The first command lists the files. The second writes them under `.agtoosa/packs/react/react/`.

## Example story

```bash
agtoosa spec new "Add a filter to the orders page" --goal "Add a filter to the orders page" --change feature
```

Criteria that can be checked:

- Choosing `Open` shows only open orders and puts `?status=open` in the URL.
- The filter works with the keyboard and has an accessible name.
- A failed request shows an error with a retry button.
