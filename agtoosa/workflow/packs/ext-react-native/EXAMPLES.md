---
name: ext-react-native
description: Examples for the ext-react-native pack
---

# Examples: ext-react-native

## Install

```bash
agtoosa registry show ext-react-native
agtoosa registry install ext-react-native --yes
```

The first command lists the files. The second writes them under `.agtoosa/packs/ext-react-native/ext-react-native/`.

## Example story

```bash
agtoosa spec new "Scan a receipt with the camera" --goal "Scan a receipt with the camera" --change feature
```

Criteria that can be checked:

- When camera permission is refused, the screen explains why and links to Settings on iOS and Android.
- A photo taken offline is uploaded once when the connection returns.
- The screen reader announces the capture button on both platforms.
