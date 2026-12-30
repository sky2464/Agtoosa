---
name: react-compatibility
description: What the react pack works with
---

# React pack: compatibility

## Supported

| Area | Value |
|---|---|
| Agtoosa | `>=0.0.7` |
| AI assistants | Any that can read files in the project. None loads the pack by itself: ask it to read `SKILL.md` |
| Frameworks | React, Next.js and Vite + React |

## Not covered

| Case | Status |
|---|---|
| Vue, Svelte and other frameworks | use `web` instead |
| React Native | use `ext-react-native` instead |

The pack is Markdown and JSON only. It installs no code and needs no network.
