---
name: react-examples
description: Worked example for the react pack
---

# React pack: examples

## Install it

```bash
agtoosa registry show react            # what would be written
agtoosa registry install react --yes   # writes .agtoosa/packs/react/
```

Then point your assistant at the rules: "Read `.agtoosa/packs/react/react/SKILL.md` and follow it for this story."

## Example story: Add a searchable customer list

Acceptance criteria that follow the rules:

- Typing in the search box filters the list after 300 ms.
- The list shows separate loading, empty and error states.
- The search box and each row work with the keyboard alone.
- The page renders on the server without a hydration warning.

Tests to write first:

- Component test for each of the three states.
- Browser test that searches and opens a row with the keyboard.
- Browser test that fails on a hydration warning in the console.

The example shows the shape of a good story. It is not proof that your change works; record your own test results.
