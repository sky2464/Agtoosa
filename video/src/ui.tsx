import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, FONT} from './theme';

export const useIn = (delay = 0) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return spring({frame: frame - delay, fps, config: {damping: 200}});
};

export const Scene: React.FC<{children: React.ReactNode; duration: number}> = ({children, duration}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 10, duration - 10, duration], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <AbsoluteFill style={{background: C.bg, fontFamily: FONT, color: C.text, opacity}}>{children}</AbsoluteFill>
  );
};

export const Title: React.FC<{kicker: string; title: string; sub: string}> = ({kicker, title, sub}) => {
  const p = useIn(0);
  const q = useIn(8);
  return (
    <div style={{position: 'absolute', left: 80, top: 64, width: 1120}}>
      <div style={{color: C.gold, fontSize: 22, letterSpacing: '0.14em', textTransform: 'uppercase', opacity: p}}>
        {kicker}
      </div>
      <div
        style={{
          fontSize: 60,
          fontWeight: 700,
          marginTop: 10,
          opacity: q,
          transform: `translateY(${(1 - q) * 18}px)`,
        }}
      >
        {title}
      </div>
      <div style={{fontSize: 28, color: C.muted, marginTop: 10, opacity: useIn(16)}}>{sub}</div>
    </div>
  );
};
