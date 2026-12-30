---
name: ext-react-native
description: React Native apps: platform checks, permissions and store releases
---

# ext-react-native

- Test every user-facing change on both iOS and Android.
- Ask for a device permission when it is needed, and handle refusal.
- Keep secrets out of the app bundle; anyone can unpack it.
- Handle offline, slow network and return from background on every screen that loads data.

## When to use it

Use this pack when a story changes a React Native mobile app.

- Write separate criteria where iOS and Android behave differently.
- Name the lowest supported version of each platform in the spec.
- Say whether a change needs a store release or can go out as a JavaScript update.

## What it does not cover

- React in the browser: see `react`.
- Fully native Swift or Kotlin apps.
- The backend the app calls: see `api`.

## Suggested story shape

1. `/ag-plan`: list the screens, the platforms, the permissions and the release route.
2. `/ag-build`: test components through what is rendered, then check the change on one iOS and one Android device or simulator.
3. `/ag-ship`: release only when every criterion has a passing test or saved evidence.
