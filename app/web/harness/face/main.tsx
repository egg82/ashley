// Her face with no server behind it, talking through a captured voice alignment on its own clock (silent: the
// harness has no audio). Built by `node harness/face/build.mjs <outdir> <prototype dir>`, never into the app's bundle.
// Query: `at=<s>` holds the clip at that second, speaking; `mood=`, `pose=`, `gaze=x,y` set those inputs; `reduced=1`
// is reduced motion; `hidden=1` starts it hidden; `play=1` plays the clip on a loop.
import { render } from 'preact';
import { useEffect, useState } from 'preact/hooks';
import { Face } from '../../src/components/face/Face';
import { GESTURES, MOODS, REST_POSES, type FaceViseme, type Gesture, type Mood, type RestPose } from '../../src/components/face/faceData';
import type { FaceInput } from '../../src/components/face/input';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/components/face/face.css';

interface Clip {
  alignment: { characters: string[]; character_start_times_seconds: number[]; character_end_times_seconds: number[] };
}

// The mouth shapes as `speech/visemes.ts` (#244 step 7) groups characters; its `visemeAt` replaces this once it lands.
const SHAPES: [FaceViseme, string][] = [['aa', 'a'], ['ee', 'ei'], ['oh', 'o'], ['oo', 'uw'], ['fv', 'fv'], ['mbp', 'mbp'], ['consonant', 'cdghjklnqrstxyz']];
const shapeOf = (c: string): FaceViseme => SHAPES.find(([, cs]) => cs.includes(c.toLowerCase()))?.[0] ?? 'rest';
// Her moods over the clip by character offset, standing in for her reply's mood segments (#244 step 6).
const MOOD_AT: [number, Mood][] = [[0, 'happy'], [20, 'surprised'], [42, 'thinking'], [83, 'happy'], [99, 'amused']];
const GAP_S = 1.5;

const q = new URLSearchParams(location.search);
const pick = <T extends string>(list: readonly T[], v: string | null): T | null => (list.includes(v as T) ? (v as T) : null);

/** The viseme and mood at `t` seconds into the clip; viseme `null` once it has ended. */
function sounding(clip: Clip, t: number): { viseme: FaceViseme | null; mood: Mood | null } {
  const { characters: ch, character_start_times_seconds: s, character_end_times_seconds: e } = clip.alignment;
  if (t < 0 || t > e[e.length - 1]!) return { viseme: null, mood: null };
  let k = 0;
  while (k + 1 < s.length && s[k + 1]! <= t) k++;
  const mood = MOOD_AT.filter(([at]) => at <= k).pop()?.[1] ?? null;
  return { viseme: t <= e[k]! + 0.02 ? shapeOf(ch[k]!) : 'rest', mood };
}

function useClip(): Clip | null {
  const [clip, setClip] = useState<Clip | null>(null);
  useEffect(() => void fetch('/clip.json').then((r) => r.json()).then(setClip), []);
  return clip;
}

/** The clip's clock: held at `at`, or looping from when play began; null when nothing plays. */
function useSpeech(clip: Clip | null, playing: boolean, at: number | null) {
  const [now, setNow] = useState<{ viseme: FaceViseme | null; mood: Mood | null }>({ viseme: null, mood: null });
  useEffect(() => {
    if (!clip || (!playing && at === null)) return setNow({ viseme: null, mood: null });
    const end = clip.alignment.character_end_times_seconds.at(-1)! + GAP_S;
    const start = performance.now();
    let raf = 0;
    const tick = () => {
      const t = at ?? ((performance.now() - start) / 1000) % end;
      const next = sounding(clip, t);
      setNow((was) => (was.viseme === next.viseme && was.mood === next.mood ? was : next));
      raf = requestAnimationFrame(tick);
    };
    tick();
    return () => cancelAnimationFrame(raf);
  }, [clip, playing, at]);
  return now;
}

const row = { display: 'flex', flexWrap: 'wrap', gap: '6px', alignItems: 'center' } as const;

function Harness() {
  const clip = useClip();
  const [playing, setPlaying] = useState(q.get('play') === '1');
  const at = q.get('at') === null ? null : Number(q.get('at'));
  const speech = useSpeech(clip, playing, at);
  const [mood, setMood] = useState<Mood | null>(pick(MOODS, q.get('mood')));
  const [pose, setPose] = useState<RestPose>(pick(REST_POSES, q.get('pose')) ?? 'idle');
  const [reduced, setReduced] = useState(q.get('reduced') === '1');
  const [visible, setVisible] = useState(q.get('hidden') !== '1');
  const [gesture, setGesture] = useState<FaceInput['gesture']>(null);
  const [gx, gy] = (q.get('gaze') ?? '0,0').split(',').map(Number);
  const input: FaceInput = {
    visible, pose: speech.viseme === null ? pose : 'speaking', viseme: speech.viseme, mood: mood ?? speech.mood,
    gesture, gaze: { x: gx ?? 0, y: gy ?? 0 }, reduced,
  };
  const doGesture = (kind: Gesture) => setGesture((g) => ({ kind, seq: (g?.seq ?? 0) + 1 }));
  return (
    <main style={{ padding: '16px', display: 'grid', gap: '12px', maxWidth: '520px', margin: '0 auto' }}>
      <div style={{ height: '560px', borderRadius: '14px', overflow: 'hidden', background: '#04080f' }}>
        <Face input={input} assets="/face/v1/" />
      </div>
      <div style={row}>
        <button type="button" onClick={() => setPlaying((p) => !p)}>{playing ? 'Stop' : 'Play the clip'}</button>
        <button type="button" onClick={() => setVisible((v) => !v)}>{visible ? 'Hide' : 'Show'}</button>
        <button type="button" aria-pressed={reduced} onClick={() => setReduced((r) => !r)}>Reduced motion</button>
      </div>
      <div style={row}>Mood: {MOODS.map((m) => <button type="button" key={m} aria-pressed={mood === m} onClick={() => setMood(mood === m ? null : m)}>{m}</button>)}</div>
      <div style={row}>State: {REST_POSES.map((p) => <button type="button" key={p} aria-pressed={pose === p} onClick={() => setPose(p)}>{p}</button>)}</div>
      <div style={row}>Gesture: {GESTURES.map((g) => <button type="button" key={g} onClick={() => doGesture(g)}>{g}</button>)}</div>
      <p class="meta" data-viseme={speech.viseme ?? ''} data-mood={input.mood ?? ''}>{speech.viseme ? `saying ${speech.viseme}` : 'quiet'}</p>
    </main>
  );
}

render(<Harness />, document.getElementById('app')!);
