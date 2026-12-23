# Explainer video

Remotion source for the animation in the root README (`docs/assets/agtoosa-explainer.mp4` and `.gif`). It is not part of the Python package.

```bash
cd video
npm install
npm run studio   # preview and edit
npm run render   # out/agtoosa-explainer.mp4
npm run gif      # out/agtoosa-explainer.gif
```

Scenes live in `src/Explainer.tsx`; colors and fonts in `src/theme.ts`. Copy the rendered files into `docs/assets/` after a change.
