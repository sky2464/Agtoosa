---
name: ext-react-native
description: React Native mobile app development workflows
---

# ext-react-native

- Test every change on both iOS and Android; a pass on one says nothing about the other.
- Handle offline, slow network and app-resume states on every screen that loads data.
- Ask for a device permission when it is needed, and keep the screen usable when it is refused.
- Label every touch target for screen readers and make it at least 44 by 44 points.
- Keep tokens in the platform's secure storage, never in plain async storage or the bundle.
- Virtualise long lists, and measure start time and frame drops on a mid-range device.
- Treat a native dependency or permission change as a store release; an over-the-air update cannot carry it.

## When to use it

Use this pack when you build or change a React Native app for iOS, Android or both.

## Not for

- Web frontends: use `react` or `web`.
- Fully native Swift or Kotlin apps.
- Store account, signing and payment setup.

## Suggested story shape

1. `/ag-plan`: name the screens, the platforms and the minimum OS versions in the acceptance criteria.
2. `/ag-build`: write component tests first, then one end-to-end flow per platform.
3. Architecture and security review: check stored data, deep links and permissions.
4. `/ag-ship`: record results per platform; a person submits the store release.
