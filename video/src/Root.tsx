import {Composition} from 'remotion';
import {Explainer, TOTAL_FRAMES, FPS} from './Explainer';

export const Root = () => (
  <Composition
    id="Explainer"
    component={Explainer}
    durationInFrames={TOTAL_FRAMES}
    fps={FPS}
    width={1280}
    height={720}
  />
);
