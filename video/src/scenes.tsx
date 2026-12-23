import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {C} from './theme';
import {Scene, Title, useIn} from './ui';

export const SCENE_LEN = 150;

/* 1. Graph knowledge */
const NODES = [
  {id: 'api', x: 640, y: 470, r: 34, label: 'api'},
  {id: 'auth', x: 420, y: 380, r: 26, label: 'auth'},
  {id: 'db', x: 860, y: 390, r: 28, label: 'db'},
  {id: 'ui', x: 330, y: 560, r: 22, label: 'ui'},
  {id: 'jobs', x: 940, y: 580, r: 24, label: 'jobs'},
  {id: 'tests', x: 560, y: 620, r: 20, label: 'tests'},
  {id: 'docs', x: 760, y: 620, r: 18, label: 'docs'},
];
const EDGES = [
  ['api', 'auth'], ['api', 'db'], ['auth', 'ui'], ['api', 'tests'],
  ['db', 'jobs'], ['api', 'docs'], ['auth', 'tests'], ['db', 'docs'],
];

export const GraphScene = () => {
  const frame = useCurrentFrame();
  const byId = Object.fromEntries(NODES.map((n) => [n.id, n]));
  const pulse = interpolate(frame, [70, 140], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <Scene duration={SCENE_LEN}>
      <Title kicker="1 · Graph knowledge" title="Your code becomes a map" sub="Every file, function and test, linked in a local graph." />
      <svg width={1280} height={720} style={{position: 'absolute', inset: 0}}>
        {EDGES.map(([a, b], i) => {
          const A = byId[a], B = byId[b];
          const t = interpolate(frame, [20 + i * 4, 40 + i * 4], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          return <line key={i} x1={A.x} y1={A.y} x2={A.x + (B.x - A.x) * t} y2={A.y + (B.y - A.y) * t} stroke={C.line} strokeWidth={3} />;
        })}
        {[110, 190].map((r, i) => (
          <circle key={r} cx={640} cy={470} r={r * pulse} fill="none" stroke={C.gold} strokeOpacity={0.4 - i * 0.18} strokeWidth={2} />
        ))}
        {NODES.map((n, i) => {
          const s = Math.min(1, Math.max(0, (frame - i * 5) / 14));
          return (
            <g key={n.id} transform={`translate(${n.x} ${n.y}) scale(${s})`}>
              <circle r={n.r} fill={n.id === 'api' ? C.gold : C.panel} stroke={C.blue} strokeWidth={3} />
              <text y={n.r + 26} textAnchor="middle" fill={C.muted} fontSize={22}>{n.label}</text>
            </g>
          );
        })}
      </svg>
      <div style={{position: 'absolute', right: 80, top: 330, width: 300, opacity: useIn(90), color: C.muted, fontSize: 24, lineHeight: 1.4}}>
        Change <b style={{color: C.gold}}>api</b> and see exactly what it touches.
      </div>
    </Scene>
  );
};

/* 2. Spec driven */
const STEPS = ['Spec with acceptance criteria', 'Tasks, built test first', 'Passing test evidence', 'Release gate passed'];

export const SpecScene = () => (
  <Scene duration={SCENE_LEN}>
    <Title kicker="2 · Spec-driven" title="Write the goal, prove it shipped" sub="Each story is traced from spec to code to passing tests." />
    <div style={{position: 'absolute', left: 80, top: 300, width: 760, display: 'flex', flexDirection: 'column', gap: 18}}>
      {STEPS.map((s, i) => <Step key={s} label={s} delay={25 + i * 24} />)}
    </div>
    <div style={{position: 'absolute', right: 80, top: 320, width: 300, height: 260, background: C.panel, border: `2px solid ${C.line}`, borderRadius: 20, padding: 28, boxSizing: 'border-box', opacity: useIn(10), fontSize: 24, color: C.muted, lineHeight: 1.5}}>
      <div style={{color: C.text, fontWeight: 700, fontSize: 28}}>DEV-001</div>
      User signs in with a token that refreshes.
      <div style={{marginTop: 16, color: C.teal}}>3 of 3 criteria met</div>
    </div>
  </Scene>
);

const Step: React.FC<{label: string; delay: number}> = ({label, delay}) => {
  const p = useIn(delay);
  return (
    <div style={{display: 'flex', alignItems: 'center', gap: 20, opacity: p, transform: `translateX(${(1 - p) * -30}px)`, background: C.panel, border: `2px solid ${C.line}`, borderRadius: 16, padding: '18px 24px', fontSize: 30}}>
      <div style={{width: 40, height: 40, borderRadius: 20, background: C.teal, color: C.bg, display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: 26}}>✓</div>
      {label}
    </div>
  );
};

/* 3. Agentic project management */
const COLS = ['Plan', 'Build', 'Review', 'Ship'];

export const BoardScene = () => {
  const frame = useCurrentFrame();
  const col = (start: number) => Math.min(3, Math.max(0, Math.floor((frame - start) / 30)));
  const cards = [
    {t: 'DEV-101 Auth refresh', start: 20, color: C.gold},
    {t: 'DEV-102 Rate limits', start: 50, color: C.blue},
    {t: 'DEV-103 Audit log', start: 80, color: C.teal},
  ];
  return (
    <Scene duration={SCENE_LEN}>
      <Title kicker="3 · Agentic project management" title="Agents move the work forward" sub="Plan, build, review and ship, checked by the architecture gate." />
      <div style={{position: 'absolute', left: 80, top: 300, display: 'flex', gap: 24}}>
        {COLS.map((c) => (
          <div key={c} style={{width: 260, height: 340, background: C.panel, border: `2px solid ${C.line}`, borderRadius: 18, padding: 18, boxSizing: 'border-box', fontSize: 26, color: C.muted}}>{c}</div>
        ))}
      </div>
      {cards.map((c, i) => {
        const k = col(c.start);
        const x = 80 + 18 + k * 284;
        const p = useIn(c.start - 10);
        return (
          <div key={i} style={{position: 'absolute', left: x, top: 360 + i * 84, width: 224, height: 68, borderRadius: 12, background: c.color, color: C.bg, fontSize: 21, fontWeight: 700, padding: '12px 14px', boxSizing: 'border-box', opacity: p, transition: 'none'}}>
            {c.t}
          </div>
        );
      })}
    </Scene>
  );
};

/* 4. Agentic coding optimizer */
export const OptimizerScene = () => {
  const frame = useCurrentFrame();
  const shrink = interpolate(frame, [40, 90], [1, 0.03], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const tokens = Math.round(120000 * shrink);
  return (
    <Scene duration={SCENE_LEN}>
      <Title kicker="4 · Agentic coding optimizer" title="Give agents only what matters" sub="A token-budgeted slice of the graph, not the whole repo." />
      <div style={{position: 'absolute', left: 80, top: 330, width: 1120}}>
        <div style={{fontSize: 26, color: C.muted, marginBottom: 12}}>Context sent to the AI assistant</div>
        <div style={{height: 64, background: C.panel, border: `2px solid ${C.line}`, borderRadius: 14, overflow: 'hidden'}}>
          <div style={{width: `${shrink * 100}%`, height: '100%', background: shrink > 0.5 ? C.red : C.teal}} />
        </div>
        <div style={{fontSize: 64, fontWeight: 700, marginTop: 24, color: shrink > 0.5 ? C.red : C.teal}}>
          {tokens.toLocaleString('en-US')} tokens
        </div>
        <div style={{fontSize: 26, color: C.muted, marginTop: 8, opacity: useIn(95)}}>
          Same answer, a fraction of the cost. <span style={{color: C.gold}}>agtoosa query "PaymentGateway" --budget 1500</span>
        </div>
      </div>
    </Scene>
  );
};

/* 5. Outro */
export const OutroScene = () => {
  const p = useIn(5);
  return (
    <Scene duration={SCENE_LEN}>
      <div style={{position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 20, opacity: p}}>
        <div style={{width: 96, height: 96, borderRadius: 48, background: C.gold}} />
        <div style={{fontSize: 120, fontWeight: 700}}>Agtoosa</div>
        <div style={{fontSize: 34, color: C.muted}}>The graph-native engineering OS</div>
        <div style={{fontSize: 28, color: C.gold, marginTop: 16}}>github.com/sky2464/Agtoosa</div>
      </div>
    </Scene>
  );
};
