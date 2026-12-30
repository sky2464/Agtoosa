---
name: ext-react-native-examples
description: Worked example for the ext-react-native pack
---

# React Native pack: examples

## Install it

```bash
agtoosa registry show ext-react-native            # what would be written
agtoosa registry install ext-react-native --yes   # writes .agtoosa/packs/ext-react-native/
```

Then point your assistant at the rules: "Read `.agtoosa/packs/ext-react-native/ext-react-native/SKILL.md` and follow it for this story."

## Example story: Add photo upload to the profile screen

Acceptance criteria that follow the rules:

- A user can pick a photo and see it on the profile on iOS and on Android.
- Refusing the photo permission shows how to turn it on and leaves the screen usable.
- An upload that loses the network resumes or offers a retry.
- The upload button has a screen reader label.

Tests to write first:

- Component tests for the picking, uploading, failed and refused states.
- End-to-end upload on one iOS and one Android device or emulator.
- Manual pass with VoiceOver and TalkBack.

The example shows the shape of a good story. It is not proof that your change works; record your own test results.
