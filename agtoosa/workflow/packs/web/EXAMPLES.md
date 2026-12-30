---
name: web-examples
description: Worked example for the web pack
---

# Web pack: examples

## Install it

```bash
agtoosa registry show web            # what would be written
agtoosa registry install web --yes   # writes .agtoosa/packs/web/
```

Then point your assistant at the rules: "Read `.agtoosa/packs/web/web/SKILL.md` and follow it for this story."

## Example story: Add a pricing page

Acceptance criteria that follow the rules:

- The page has one h1, a title and a meta description.
- Largest Contentful Paint stays under 2.5 seconds on the test profile.
- Every image has width, height and alt text.
- The plan switch works with the keyboard alone.

Tests to write first:

- Browser test that counts h1 elements and reads the metadata.
- Performance run before and after, with the numbers saved.
- Automated accessibility check, then a keyboard pass by hand.

The example shows the shape of a good story. It is not proof that your change works; record your own test results.
