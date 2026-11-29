import { useId } from 'preact/hooks';
import { SPARKS } from './ashleyMarkOrbit';
import { ASHLEY_MARK_CSS } from './ashleyMarkStyle';


export type MarkState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'unreachable';

/** The count the mark's badge shows: a single digit, then `9+`. */
export const badgeText = (waiting: number): string => (waiting > 9 ? '9+' : String(waiting));

export interface AshleyMarkProps {
  state?: MarkState;
  size?: number;
  /** She is working elsewhere: the core is hollow and a satellite sits beside the mark. Drawn over any activity state. */
  away?: boolean;
  /** How many things wait on this person: a dashed ring and the count. Drawn over any activity state. */
  waiting?: number;
}

/** A spark on an ellipse, driven by transforms only: scaleY(b/a) around a rotating arm carrying a counter-rotating, un-squashed dot. Rotation is compositor-animatable; the offset-path it replaces repainted the mark every frame. */
function Spark({ cls, a, b, r }: { cls: string; a: number; b: number; r: number }) {
  const k = b / a;
  return (
    <g class={cls} transform={`scale(1 ${k})`}>
      <g class="am-sr">
        <g transform={`translate(${a} 0)`}>
          <g class="am-sc"><ellipse class="am-spark" rx={r} ry={r / k} /></g>
        </g>
      </g>
    </g>
  );
}

/** Ashley's animated mark: a brass gyroscope around a lamp with eyes. `state` sets its motion; `unreachable` is grey and still and drops `away` and `waiting`. */
export function AshleyMark({ state = 'idle', size = 96, away = false, waiting = 0 }: AshleyMarkProps) {
  const id = useId();
  const reachable = state !== 'unreachable';
  const isAway = reachable && away;
  const count = reachable ? Math.max(0, Math.floor(waiting)) : 0;
  const label = ['Ashley', isAway ? 'away' : '', count > 0 ? `${count} waiting on you` : ''].filter(Boolean).join(', ');
  const url = (name: string) => `url(#${id}-${name})`;
  return (
    <svg viewBox="-50 -50 100 100" width={size} height={size} data-state={state} data-away={isAway || undefined} data-waiting={count > 0 ? count : undefined} role="img" aria-label={label}>
      <defs>
        <radialGradient id={`${id}-halo`} r="0.5">
          <stop offset="0" stop-color="#F2B45A" stop-opacity=".30" />
          <stop offset=".55" stop-color="#C46A4A" stop-opacity=".08" />
          <stop offset="1" stop-color="#C46A4A" stop-opacity="0" />
        </radialGradient>
        <radialGradient id={`${id}-core`} r="0.5">
          <stop offset="0" stop-color="#FFF6E4" />
          <stop offset=".45" stop-color="#FFD58A" />
          <stop offset="1" stop-color="#E8962F" />
        </radialGradient>
        <radialGradient id={`${id}-glow`} r="0.5">
          <stop offset="0" stop-color="#FFD58A" stop-opacity=".75" />
          <stop offset="1" stop-color="#F2B45A" stop-opacity="0" />
        </radialGradient>
        <filter id={`${id}-soft`} x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="1.1" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      <style>{ASHLEY_MARK_CSS}</style>
      <circle r="46" fill={url('halo')} />
      <g class="am-tilt-b"><path class="am-back am-b" d="M-33 0A33 8 0 0 1 33 0" /></g>
      <g class="am-tilt-a"><path class="am-back am-a" d="M-38 0A38 11.5 0 0 1 38 0" /></g>
      <g class="am-globe">
        <circle class="am-wire" r="27" />
        <ellipse class="am-wire" rx="27" ry="7" />
        <ellipse class="am-wire" cy="-14" rx="23" ry="5.5" />
        <ellipse class="am-wire" cy="14" rx="23" ry="5.5" />
        <ellipse class="am-wire am-m1" rx="27" ry="27" />
        <ellipse class="am-wire am-m2" rx="27" ry="27" />
      </g>
      <g class="am-core">
        <circle r="24" fill={url('glow')} />
        <circle class="am-lamp" r="15" fill={url('core')} />
        <g class="am-eyes" fill="#3a1e08">
          <rect class="am-eye" x="-6.2" y="-5.5" width="4" height="9" rx="2" />
          <rect class="am-eye" x="2.2" y="-5.5" width="4" height="9" rx="2" />
        </g>
      </g>
      {isAway && <circle class="am-away-core" r="15" />}
      <circle class="am-ripple" r="16" />
      <circle class="am-ripple am-r2" r="16" />
      <g class="am-tilt-b">
        <path class="am-front am-b" d="M33 0A33 8 0 0 1 -33 0" />
        <Spark cls="am-sb" {...SPARKS.b} />
      </g>
      <g class="am-tilt-a" filter={url('soft')}>
        <path class="am-front am-a" d="M38 0A38 11.5 0 0 1 -38 0" />
        <Spark cls="am-sa" {...SPARKS.a} />
      </g>
      {isAway && <circle class="am-satellite" cx="38" cy="-38" r="4.2" />}
      {count > 0 && <circle class="am-wait-ring" r="45" />}
      {count > 0 && (
        <g class="am-badge">
          <circle cx="36" cy="38" r="9.5" />
          <text x="36" y="38" text-anchor="middle" dominant-baseline="central">{badgeText(count)}</text>
        </g>
      )}
    </svg>
  );
}
