import { bezier, orbitEasing, SPARKS, turnAt } from './ashleyMarkOrbit';

const IDLE_A = orbitEasing(SPARKS.a.a, SPARKS.a.b, bezier(0.6, 0, 0.4, 1));
const LINEAR_A = orbitEasing(SPARKS.a.a, SPARKS.a.b);
const LINEAR_B = orbitEasing(SPARKS.b.a, SPARKS.b.b);
const rest = (s: { a: number; b: number; rest: number }) => (turnAt(s.a, s.b, s.rest) * 360).toFixed(2);

// Motion for AshleyMark, keyed on the svg's data-state. Transforms pivot on the user-space origin, the mark's centre.
export const ASHLEY_MARK_CSS = `
.am-wire{fill:none;stroke:#B98A4E;stroke-width:.7;opacity:.55}
.am-back{fill:none;stroke-linecap:round;opacity:.4}
.am-front{fill:none;stroke-linecap:round}
.am-a{stroke:#F2B45A;stroke-width:2.6}
.am-b{stroke:#D9785A;stroke-width:1.8}
.am-spark{fill:#FFF1D6}
.am-ripple{fill:none;stroke:#FFD58A;stroke-width:.35;opacity:0}
.am-tilt-a{transform:rotate(-16deg)}
.am-tilt-b{transform:rotate(52deg)}
.am-globe{transform:rotate(-16deg)}
.am-m1{transform:scaleX(.38)}
.am-m2{transform:scaleX(.82)}
.am-sa .am-sr{transform:rotate(${rest(SPARKS.a)}deg)}
.am-sa .am-sc{transform:rotate(-${rest(SPARKS.a)}deg)}
.am-sb .am-sr{transform:rotate(${rest(SPARKS.b)}deg)}
.am-sb .am-sc{transform:rotate(-${rest(SPARKS.b)}deg)}
.am-sb{opacity:0}
.am-eye{transform-box:fill-box;transform-origin:50% 50%}
.am-eyes{transform-box:fill-box;transform-origin:center;transition:transform .3s}
[data-state="listening"] .am-eyes{transform:scale(1.15)}
.am-away-core{fill:none;stroke:#F2B45A;stroke-width:2}
[data-away] .am-lamp,[data-away] .am-eyes{visibility:hidden}
.am-satellite{fill:#F2B45A;stroke:#08101A;stroke-width:1.2}
.am-wait-ring{fill:none;stroke:#FF9447;stroke-width:2.2;stroke-dasharray:5 3.5;stroke-linecap:round}
.am-badge circle{fill:#08101A;stroke:#FF9447;stroke-width:1.2}
.am-badge text{fill:#FF9447;font:600 10px 'JetBrains Mono',ui-monospace,monospace}
svg[data-state="unreachable"]{filter:grayscale(1) brightness(.5)}
[data-state="unreachable"] *{animation:none!important}

@media (prefers-reduced-motion: no-preference){
  .am-tilt-a{animation:am-rock-a 9s ease-in-out infinite alternate}
  .am-tilt-b{animation:am-rock-b 11s ease-in-out infinite alternate}
  .am-m1{animation:am-turn 12s ease-in-out infinite alternate}
  .am-m2{animation:am-turn 12s ease-in-out -6s infinite alternate}
  .am-sa .am-sr{animation:am-orb 16s ${IDLE_A} infinite}
  .am-sa .am-sc{animation:am-orb-c 16s ${IDLE_A} infinite}
  .am-core{animation:am-breathe 5.5s ease-in-out infinite}
  .am-eye{animation:am-blink 6.4s infinite}

  [data-state="listening"] .am-tilt-a,
  [data-state="listening"] .am-globe{animation:am-level .7s cubic-bezier(.2,.8,.2,1) forwards}
  [data-state="listening"] .am-tilt-b{animation:am-level-b .7s cubic-bezier(.2,.8,.2,1) forwards}
  [data-state="listening"] .am-m1,
  [data-state="listening"] .am-m2,
  [data-state="listening"] .am-sr,
  [data-state="listening"] .am-sc{animation-play-state:paused}
  [data-state="listening"] .am-core{animation:am-attend 2.4s ease-in-out infinite}
  [data-state="listening"] .am-ripple{animation:am-inward 2.4s ease-in infinite}
  [data-state="listening"] .am-r2{animation-delay:-1.2s}

  [data-state="thinking"] .am-tilt-a{animation:am-spin 3s linear infinite}
  [data-state="thinking"] .am-tilt-b{animation:am-spin-r 4.5s linear infinite}
  [data-state="thinking"] .am-m1{animation:am-turn 1.6s ease-in-out infinite alternate}
  [data-state="thinking"] .am-m2{animation:am-turn 1.6s ease-in-out -.8s infinite alternate}
  [data-state="thinking"] .am-sa .am-sr{animation:am-orb 1.4s ${LINEAR_A} infinite}
  [data-state="thinking"] .am-sa .am-sc{animation:am-orb-c 1.4s ${LINEAR_A} infinite}
  [data-state="thinking"] .am-sb{opacity:1}
  [data-state="thinking"] .am-sb .am-sr{animation:am-orb 1.9s ${LINEAR_B} infinite reverse}
  [data-state="thinking"] .am-sb .am-sc{animation:am-orb-c 1.9s ${LINEAR_B} infinite reverse}
  [data-state="thinking"] .am-core{animation:am-breathe 1.1s ease-in-out infinite}
  [data-state="thinking"] .am-eyes{animation:am-glance 3.2s ease-in-out infinite}

  [data-state="speaking"] .am-core{animation:am-syllable 1.9s linear infinite}
  [data-state="speaking"] .am-front{animation:am-flare 1.9s linear infinite}
  [data-state="speaking"] .am-ripple{animation:am-outward 1.9s ease-out infinite}
  [data-state="speaking"] .am-r2{animation-delay:-.95s}
}

@keyframes am-rock-a{from{transform:rotate(-21deg)}to{transform:rotate(-11deg)}}
@keyframes am-rock-b{from{transform:rotate(46deg)}to{transform:rotate(58deg)}}
@keyframes am-level{to{transform:rotate(0deg)}}
@keyframes am-level-b{to{transform:rotate(90deg)}}
@keyframes am-spin{from{transform:rotate(-16deg)}to{transform:rotate(344deg)}}
@keyframes am-spin-r{from{transform:rotate(52deg)}to{transform:rotate(-308deg)}}
@keyframes am-turn{from{transform:scaleX(1)}to{transform:scaleX(-1)}}
@keyframes am-orb{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
@keyframes am-orb-c{from{transform:rotate(0deg)}to{transform:rotate(-360deg)}}
@keyframes am-breathe{0%,100%{transform:scale(1)}50%{transform:scale(1.12)}}
@keyframes am-attend{0%,100%{transform:scale(1.05)}50%{transform:scale(.95)}}
@keyframes am-inward{0%{transform:scale(2.4);opacity:0}40%{opacity:.6}100%{transform:scale(1);opacity:0}}
@keyframes am-outward{0%{transform:scale(1);opacity:.7}100%{transform:scale(2.4);opacity:0}}
@keyframes am-syllable{
  0%{transform:scale(1)}8%{transform:scale(1.22)}16%{transform:scale(1.02)}
  24%{transform:scale(1.15)}34%{transform:scale(1)}46%{transform:scale(1.26)}
  58%{transform:scale(1.04)}66%{transform:scale(1.12)}78%{transform:scale(1)}100%{transform:scale(1)}}
@keyframes am-flare{0%,34%,78%,100%{opacity:.85}8%,46%{opacity:1}}
@keyframes am-blink{0%,94%,100%{transform:scaleY(1)}96%{transform:scaleY(.1)}}
@keyframes am-glance{0%,100%{transform:translate(0,0)}30%{transform:translate(-2.5px,-1.5px)}60%{transform:translate(2.5px,-1.5px)}}
`;
