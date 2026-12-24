import React from 'react';
import {AbsoluteFill, Sequence, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, MONO, SANS} from './theme';

export const FPS = 30;
const S = (sec: number) => Math.round(sec * FPS);
const DUR = {intro: S(4), graph: S(8), spec: S(7), board: S(8), optimize: S(7), how: S(8), outro: S(5)};
export const TOTAL_FRAMES = Object.values(DUR).reduce((a, b) => a + b, 0);

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const ramp = (f: number, from: number, to: number) => interpolate(f, [from, to], [0, 1], clamp);

const Scene: React.FC<{dur: number; children: React.ReactNode}> = ({dur, children}) => {
  const f = useCurrentFrame();
  const opacity = interpolate(f, [0, 12, dur - 12, dur], [0, 1, 1, 0], clamp);
  return <AbsoluteFill style={{opacity}}>{children}</AbsoluteFill>;
};

const Caption: React.FC<{step: string; title: string; text: string}> = ({step, title, text}) => {
  const f = useCurrentFrame();
  const o = ramp(f, 4, 20);
  return (
    <div style={{position: 'absolute', left: 72, bottom: 64, width: 900, opacity: o, transform: `translateY(${(1 - o) * 14}px)`}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 16, marginBottom: 14}}>
        <div style={{width: 40, height: 40, borderRadius: 20, background: C.sky, color: C.bg, fontWeight: 700, fontSize: 22, display: 'grid', placeItems: 'center'}}>{step}</div>
        <div style={{fontSize: 44, fontWeight: 700, color: C.ink, letterSpacing: -1}}>{title}</div>
      </div>
      <div style={{fontSize: 27, lineHeight: 1.4, color: C.mute}}>{text}</div>
    </div>
  );
};

/* ---------- 1. Intro ---------- */
const Intro = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame: f, fps, config: {damping: 200}});
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', textAlign: 'center'}}>
      <div style={{fontSize: 150, fontWeight: 700, color: C.ink, letterSpacing: -5, transform: `scale(${0.9 + 0.1 * s})`, opacity: s}}>Agtoosa</div>
      <div style={{fontSize: 40, color: C.mute, marginTop: 8, opacity: ramp(f, 24, 48)}}>Your code as a map. Your agents on rails.</div>
      <div style={{display: 'flex', gap: 14, marginTop: 44, opacity: ramp(f, 60, 84)}}>
        {['Knowledge graph', 'Spec-driven', 'Automated project management', 'Coding optimizer'].map((t) => (
          <span key={t} style={{border: `1px solid ${C.line}`, borderRadius: 999, padding: '10px 20px', fontSize: 22, color: C.ink}}>{t}</span>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/* ---------- 2. Knowledge graph ---------- */
type N = {id: string; x: number; y: number; label: string};
const NODES: N[] = [
  {id: 'cfg', x: 360, y: 250, label: 'parse_config'},
  {id: 'load', x: 640, y: 130, label: 'load_workspace'},
  {id: 'build', x: 700, y: 290, label: 'build_index'},
  {id: 'api', x: 980, y: 170, label: 'GET /graph'},
  {id: 'test', x: 960, y: 360, label: 'test_parser'},
  {id: 'ui', x: 1000, y: 480, label: 'studio_view'},
  {id: 'cli', x: 330, y: 440, label: 'cli_main'},
  {id: 'db', x: 650, y: 470, label: 'graph_store'},
];
const EDGES: [string, string][] = [['cfg', 'load'], ['cfg', 'build'], ['load', 'api'], ['build', 'test'], ['build', 'db'], ['cli', 'cfg'], ['cli', 'db'], ['db', 'ui'], ['api', 'ui']];
const HIT = new Set(['load', 'build', 'api', 'test']);
const nodeById = Object.fromEntries(NODES.map((n) => [n.id, n]));

const GraphScene = () => {
  const f = useCurrentFrame();
  const ripple = ramp(f, 130, 150);
  return (
    <>
      <svg width={1280} height={720} style={{position: 'absolute', inset: 0}}>
        {EDGES.map(([a, b], i) => {
          const A = nodeById[a], B = nodeById[b];
          const hit = (a === 'cfg' || HIT.has(a)) && HIT.has(b) && f > 130 + (a === 'cfg' ? 0 : 20);
          return (
            <line key={i} x1={A.x} y1={A.y} x2={B.x} y2={B.y} stroke={hit ? C.amber : C.line} strokeWidth={hit ? 3 : 2}
              pathLength={1} strokeDasharray={1} strokeDashoffset={1 - ramp(f, 40 + i * 5, 62 + i * 5)} />
          );
        })}
        {NODES.map((n, i) => {
          const o = ramp(f, 8 + i * 4, 24 + i * 4);
          const isSrc = n.id === 'cfg';
          const hit = HIT.has(n.id) && f > 140 + (n.id === 'load' || n.id === 'build' ? 0 : 24);
          const stroke = isSrc && f > 110 ? C.amber : hit ? C.amber : C.line;
          return (
            <g key={n.id} opacity={o} transform={`translate(${n.x},${n.y}) scale(${0.85 + 0.15 * o})`}>
              <rect x={-92} y={-26} width={184} height={52} rx={12} fill={C.card} stroke={stroke} strokeWidth={isSrc || hit ? 3 : 1.5} />
              <text textAnchor="middle" y={7} fontFamily={MONO} fontSize={19} fill={C.ink}>{n.label}</text>
            </g>
          );
        })}
        {f > 110 && (
          <circle cx={360} cy={250} r={40 + ripple * 120} fill="none" stroke={C.amber} strokeWidth={2} opacity={(1 - ripple) * 0.8} />
        )}
      </svg>
      <div style={{position: 'absolute', left: 72, top: 60, fontSize: 24, color: C.amber, fontFamily: MONO, opacity: ramp(f, 110, 126)}}>
        you change parse_config
      </div>
      <div style={{position: 'absolute', right: 72, top: 60, fontSize: 24, color: C.ink, opacity: ramp(f, 170, 190)}}>
        Agtoosa shows what it touches
      </div>
      <Caption step="1" title="A knowledge graph of your code" text="Agtoosa reads your project and keeps a local map of how everything connects, so a change never surprises you." />
    </>
  );
};

/* ---------- 3. Spec-driven ---------- */
const TASKS = ['Reads the report data', 'Writes a CSV file', 'Handles an empty report'];
const SpecScene = () => {
  const f = useCurrentFrame();
  return (
    <>
      <div style={{position: 'absolute', left: 72, top: 70, width: 540, background: C.card, border: `1px solid ${C.line}`, borderRadius: 18, padding: 32, opacity: ramp(f, 4, 20)}}>
        <div style={{fontFamily: MONO, fontSize: 18, color: C.sky, letterSpacing: 2}}>SPEC</div>
        <div style={{fontSize: 34, fontWeight: 700, color: C.ink, margin: '8px 0 24px'}}>Export a report as CSV</div>
        {TASKS.map((t, i) => {
          const done = f > 50 + i * 38;
          return (
            <div key={t} style={{display: 'flex', alignItems: 'center', gap: 16, padding: '12px 0', opacity: ramp(f, 16 + i * 8, 30 + i * 8)}}>
              <div style={{width: 30, height: 30, borderRadius: 8, border: `2px solid ${done ? C.green : C.line}`, background: done ? C.green : 'transparent', color: C.bg, fontWeight: 700, display: 'grid', placeItems: 'center'}}>{done ? '✓' : ''}</div>
              <div style={{fontSize: 26, color: C.ink}}>{t}</div>
            </div>
          );
        })}
      </div>
      <div style={{position: 'absolute', left: 700, top: 70, width: 508, background: C.card, border: `1px solid ${C.line}`, borderRadius: 18, padding: 32, opacity: ramp(f, 30, 46)}}>
        <div style={{fontFamily: MONO, fontSize: 18, color: C.green, letterSpacing: 2}}>EVIDENCE</div>
        <div style={{fontSize: 34, fontWeight: 700, color: C.ink, margin: '8px 0 24px'}}>Checks that prove it</div>
        {TASKS.map((t, i) => {
          const pass = f > 70 + i * 38;
          return (
            <div key={t} style={{display: 'flex', justifyContent: 'space-between', padding: '12px 0', fontFamily: MONO, fontSize: 21}}>
              <span style={{color: C.mute}}>test_{['read', 'write', 'empty'][i]}</span>
              <span style={{color: pass ? C.green : C.mute}}>{pass ? 'passed' : 'running…'}</span>
            </div>
          );
        })}
      </div>
      <div style={{position: 'absolute', left: 72, right: 72, top: 400, textAlign: 'center', fontSize: 28, color: C.ink, opacity: ramp(f, 150, 170)}}>
        Nothing ships until every task has proof.
      </div>
      <Caption step="2" title="Spec-driven, start to finish" text="Every task starts as a plan with clear checks. Agents build to the spec, and tests prove it is done." />
    </>
  );
};

/* ---------- 4. Agentic project management ---------- */
const COLS = [
  {name: 'Plan', who: 'Planner agent', color: C.indigo},
  {name: 'Build', who: 'Builder agent', color: C.sky},
  {name: 'Review', who: 'Reviewer agent', color: C.amber},
  {name: 'Ship', who: 'You approve', color: C.green},
];
const colX = (i: number) => 72 + i * 292;
const CARDS = [
  {t: 'Export report to CSV', start: 20},
  {t: 'Add login rate limit', start: 55},
  {t: 'Fix slow search', start: 90},
];
const BoardScene = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  return (
    <>
      {COLS.map((c, i) => (
        <div key={c.name} style={{position: 'absolute', left: colX(i), top: 60, width: 268, height: 360, borderRadius: 18, background: C.card, border: `1px solid ${C.line}`, opacity: ramp(f, 2 + i * 4, 16 + i * 4)}}>
          <div style={{padding: '18px 22px', borderBottom: `3px solid ${c.color}`, borderRadius: '18px 18px 0 0'}}>
            <div style={{fontSize: 28, fontWeight: 700, color: C.ink}}>{c.name}</div>
            <div style={{fontSize: 18, color: c.color, marginTop: 2}}>{c.who}</div>
          </div>
        </div>
      ))}
      {CARDS.map((card, r) => {
        const hop = (n: number) => spring({frame: f - (card.start + 20 + n * 40), fps, config: {damping: 22}});
        const pos = Math.min(3, hop(0) + hop(1) + hop(2));
        const show = ramp(f, card.start - 10, card.start);
        return (
          <div key={card.t} style={{position: 'absolute', left: colX(0) + 20 + pos * 292, top: 185 + r * 80, width: 228, padding: '14px 16px', borderRadius: 12, background: C.bg, border: `1.5px solid ${pos > 2.9 ? C.green : C.line}`, color: C.ink, fontSize: 20, whiteSpace: 'nowrap', opacity: show}}>
            {card.t}
            {pos > 2.9 && <span style={{color: C.green, marginLeft: 8}}>✓</span>}
          </div>
        );
      })}
      <Caption step="3" title="Project management that runs itself" text="Agents plan, build and review in order. They hand work forward on their own, and you approve what ships." />
    </>
  );
};

/* ---------- 5. Coding optimizer ---------- */
const OptimizeScene = () => {
  const f = useCurrentFrame();
  const shrink = interpolate(f, [70, 110], [1, 0.07], {...clamp, easing: (t) => 1 - Math.pow(1 - t, 3)});
  const W = 1000;
  return (
    <>
      <div style={{position: 'absolute', left: 140, top: 90, opacity: ramp(f, 4, 18)}}>
        <div style={{fontSize: 26, color: C.mute, marginBottom: 12}}>Without a map: the agent reads everything</div>
        <div style={{width: W, height: 54, borderRadius: 12, background: '#475569'}} />
      </div>
      <div style={{position: 'absolute', left: 140, top: 250, opacity: ramp(f, 40, 60)}}>
        <div style={{fontSize: 26, color: C.ink, marginBottom: 12}}>With Agtoosa: only the code that matters</div>
        <div style={{width: W * shrink, height: 54, borderRadius: 12, background: C.sky}} />
      </div>
      <div style={{position: 'absolute', left: 140, top: 390, fontFamily: MONO, fontSize: 26, color: C.ink, background: C.card, border: `1px solid ${C.line}`, borderRadius: 12, padding: '14px 22px', opacity: ramp(f, 100, 118)}}>
        <span style={{color: C.sky}}>$</span> agtoosa query "login" --budget 1500
      </div>
      <Caption step="4" title="An optimizer for AI coding" text="Give your agent a small, exact slice of the project. Fewer tokens, less noise, and no code leaves your machine." />
    </>
  );
};

/* ---------- 5b. How it fits together ---------- */
const HOW = [
  {k: 'SCAN', t: 'Agtoosa reads your project', c: C.sky},
  {k: 'SPEC', t: 'You and your AI agree on the goal', c: C.indigo},
  {k: 'CONTEXT', t: 'Your AI gets only what it needs', c: C.amber},
  {k: 'BUILD', t: 'One small task at a time', c: C.sky},
  {k: 'PROVE', t: 'Tests prove each promise', c: C.green},
];
const HowScene = () => {
  const f = useCurrentFrame();
  const active = Math.min(4, Math.max(0, Math.floor((f - 30) / 30)));
  const lit = f >= 30;
  return (
    <>
      <div style={{position: 'absolute', left: 72, right: 72, top: 60, display: 'grid', gridTemplateColumns: 'repeat(5, minmax(0, 1fr))', gap: 14}}>
        {HOW.map((h, i) => {
          const o = ramp(f, 4 + i * 5, 18 + i * 5);
          const on = lit && i <= active;
          return (
            <div key={h.k} style={{boxSizing: 'border-box', height: 230, background: C.card, border: `1px solid ${on ? h.c : C.line}`, borderTop: `6px solid ${h.c}`, borderRadius: 16, padding: 18, opacity: o, transform: `translateY(${(1 - o) * 12}px)`}}>
              <div style={{display: 'flex', alignItems: 'center', gap: 10}}>
                <div style={{width: 34, height: 34, borderRadius: 17, background: h.c, color: C.bg, fontWeight: 800, fontSize: 20, display: 'grid', placeItems: 'center'}}>{i + 1}</div>
                <div style={{fontFamily: MONO, fontSize: 15, letterSpacing: 2, color: h.c}}>{h.k}</div>
              </div>
              <div style={{fontSize: 25, lineHeight: 1.2, fontWeight: 800, color: C.ink, marginTop: 14, letterSpacing: -0.3}}>{h.t}</div>
            </div>
          );
        })}
      </div>
      <div style={{position: 'absolute', left: 72, right: 72, top: 330, height: 74, borderRadius: 16, background: C.card, border: `2px solid ${C.sky}`, display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 24px', opacity: ramp(f, 24, 40)}}>
        <div style={{fontSize: 24, fontWeight: 800, color: C.ink}}>One project graph links it all</div>
        <div style={{display: 'flex', gap: 8}}>
          {['Code', 'Specs', 'Tests', 'Decisions', 'Agent runs', 'Evidence'].map((x) => (
            <span key={x} style={{border: `1px solid ${C.line}`, borderRadius: 999, padding: '6px 14px', fontSize: 18, color: C.ink}}>{x}</span>
          ))}
        </div>
      </div>
      <Caption step="★" title="How it all fits together" text="Scan, spec, context, build, prove. One map keeps your AI, your plan and your tests pointing at the same project." />
    </>
  );
};

/* ---------- 6. Outro ---------- */
const Outro = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', textAlign: 'center'}}>
      <div style={{fontSize: 90, fontWeight: 700, color: C.ink, letterSpacing: -3, opacity: ramp(f, 0, 18)}}>Agtoosa</div>
      <div style={{fontSize: 34, color: C.mute, marginTop: 8, opacity: ramp(f, 14, 30)}}>Free, local and open source.</div>
      <div style={{fontFamily: MONO, fontSize: 28, color: C.ink, marginTop: 40, background: C.card, border: `1px solid ${C.line}`, borderRadius: 12, padding: '16px 28px', opacity: ramp(f, 30, 48)}}>
        github.com/sky2464/Agtoosa
      </div>
    </AbsoluteFill>
  );
};

export const Explainer: React.FC = () => {
  let at = 0;
  const seq = (dur: number, node: React.ReactNode) => {
    const el = (
      <Sequence key={at} from={at} durationInFrames={dur}>
        <Scene dur={dur}>{node}</Scene>
      </Sequence>
    );
    at += dur;
    return el;
  };
  return (
    <AbsoluteFill style={{background: C.bg, fontFamily: SANS}}>
      {seq(DUR.intro, <Intro />)}
      {seq(DUR.graph, <GraphScene />)}
      {seq(DUR.spec, <SpecScene />)}
      {seq(DUR.board, <BoardScene />)}
      {seq(DUR.optimize, <OptimizeScene />)}
      {seq(DUR.how, <HowScene />)}
      {seq(DUR.outro, <Outro />)}
    </AbsoluteFill>
  );
};
