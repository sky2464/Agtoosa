import {Series} from 'remotion';
import {BoardScene, GraphScene, OptimizerScene, OutroScene, SCENE_LEN, SpecScene} from './scenes';

const SCENES = [GraphScene, SpecScene, BoardScene, OptimizerScene, OutroScene];
export const TOTAL_FRAMES = SCENES.length * SCENE_LEN;

export const Explainer = () => (
  <Series>
    {SCENES.map((S, i) => (
      <Series.Sequence key={i} durationInFrames={SCENE_LEN}>
        <S />
      </Series.Sequence>
    ))}
  </Series>
);
