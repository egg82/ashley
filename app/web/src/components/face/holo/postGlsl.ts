// GLSL for the screen-space passes: the outline before bloom, and the pass after it that lays the background, the
// glitch rows, the drifting glyphs, the CRT band, scanlines and grain. These belong to the screen, never to a surface.

export const PASS_VERTEX = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }';

/** A hard near-white line just outside her mask that glows outward only, falls off within a few pixels and dims over
 * the crown; it sits just under the bloom threshold so it never blooms back into her. */
export const outlineFragment = (fall: number) => `
  uniform sampler2D tDiffuse, tMask; uniform vec2 uRes; uniform float uDpr, uTopY, uMidY, uOut; varying vec2 vUv;
  void main() {
    vec4 src = texture2D(tDiffuse, vUv);
    float edge = 0.;
    for (int ri = 0; ri < 5; ri++) {
      float rad = 1. + float(ri) * float(ri) * .45;
      for (int ai = 0; ai < 12; ai++) {
        vec2 dir = vec2(cos(float(ai) * .5236), sin(float(ai) * .5236));
        edge = max(edge, texture2D(tMask, vUv + dir * rad * uDpr / uRes).r * exp(-(rad - 1.) / ${fall.toFixed(2)}));
      }
    }
    edge *= (1. - texture2D(tMask, vUv).a) * mix(1., .25, smoothstep(uMidY - .04, uTopY - .03, vUv.y));
    gl_FragColor = vec4(src.rgb + vec3(.7, .77, .82) * edge * uOut, src.a);
  }`;

const HOLO_HEAD = `
  uniform sampler2D tDiffuse, tGlyph, tOver; uniform vec2 uRes; uniform float uDpr, uT, uCx, uRows, uGlitch, uGrain, uScan; uniform vec4 uBand; uniform vec3 uBg0, uBg1, uSpell;
  varying vec2 vUv;
  float h11(float n) { return fract(sin(n * 127.1 + 3.7) * 43758.5453); }
  float h21(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
  float lum(vec3 c) { return dot(c, vec3(.3, .55, .15)); }
`;

// Glitch bursts: a band of one or two 7 px glyph rows stays dark, then for about a second it stutters in and out,
// jumping sideways, stretching and mirroring. Only inside spells (uSpell: seconds on, period, first start).
const HOLO_GLITCH = `
    float gRow = floor(px.y / 7.);
    float band = floor(gRow / (1. + step(.5, h11(floor(gRow / 2.) * 5.3))));
    float bt = uT / 2.4 + h11(band * 1.37) * 9.;
    float ev = floor(bt), ph = fract(bt) * 2.4;
    float bStart = h11(ev * 7.1 + band) * 1.3, bLen = .5 + .6 * h11(ev * 3.3 + band * .7);
    bool spell = mod(uT - uSpell.z, uSpell.y) < uSpell.x;
    bool burst = spell && h21(vec2(band, ev)) < uRows && ph > bStart && ph < bStart + bLen;
    float ft = floor(uT * 22.), fr = h21(vec2(gRow, ft));
    float shift = burst ? floor((h11(fr * 91.) - .5) * 7.) * 5. : 0.;
    float g = h21(vec2(floor(px.y / 5.), floor(uT * .6)));
    if (burst && fr > .82) uv.x += shift * .6 * uDpr / uRes.x;
    else if (spell && g < uGlitch) uv.x += (h11(g * 977.) - .5) * 14. * uDpr / uRes.x;
    vec3 c = texture2D(tDiffuse, uv).rgb;
    if (burst && fr > .32) {
      float side = vUv.x < uCx ? -1. : 1.;
      float sx = h11(fr * 13.) < .22 ? 2. : 1.;
      vec2 gp = vec2((px.x + shift) / sx, px.y);
      float cx = floor(gp.x / 5.);
      vec2 cell = vec2((cx + .5) * 5. * sx - shift, (gRow + .5) * 7.) * uDpr / uRes;
      float len = mix(30., 120., h11(ev * 31. + band)) * uDpr / uRes.x;
      vec3 s = vec3(0.);
      for (int k = 1; k <= 14; k++) {
        float f = float(k) / 14.;
        vec3 t = texture2D(tDiffuse, vec2(cell.x - side * f * len, cell.y)).rgb;
        s = max(s, max(t - .3, 0.) * (1. - f) * (1. - f));
      }
      float id = floor(h21(vec2(cx, gRow + ft * 13.)) * 32.);
      float on = step(.3, h21(vec2(floor(cx / 3.) + ev, gRow * 1.7)));
      vec2 lc = fract(gp / vec2(5., 7.));
      if (h11(fr * 5.) < .2) lc.x = 1. - lc.x;
      vec2 guv = vec2((mod(id, 16.) + lc.x) / 16., 1. - (floor(id / 16.) + 1. - lc.y) / 2.);
      s *= (2.2 + 1.4 * step(.9, fr)) * on * texture2D(tGlyph, guv).a;
      c += max(s - c, 0.) * (1. - smoothstep(.15, .5, lum(c)));
    }
`;

// Drifting glyphs from the overlay canvas: red start behind her and show once clear of her, green lift off her face,
// blue come off her edge lit by her own light. Then the CRT band climbing the screen (uBand: depth, height, seconds per
// sweep, period), scanlines, grain and the background.
const HOLO_REST = `
    float her0 = smoothstep(.02, .08, lum(texture2D(tDiffuse, vUv).rgb));
    vec3 ov = texture2D(tOver, vUv).rgb;
    c += vec3(.55, .78, 1.) * (ov.r * (1. - her0) * 1.5 + ov.g * .8);
    if (ov.b > .01) {
      float side = vUv.x < uCx ? -1. : 1.;
      vec3 lit = vec3(0.);
      for (int k = 1; k <= 8; k++) { float f = float(k) / 8.; lit = max(lit, texture2D(tDiffuse, vec2(vUv.x - side * f * 48. * uDpr / uRes.x, vUv.y)).rgb * (1. - .6 * f)); }
      c += lit * 1.6 * ov.b;
    }
    float bandY = mod(uT, uBand.w) / uBand.z * 1.2 - .1, bd = abs(vUv.y - bandY);
    c *= 1. - uBand.x * (1. - smoothstep(uBand.y * .5, uBand.y, bd));
    float scan = 1. - uScan * (.5 + .5 * cos(px.y * 2.0944));
    c *= scan;
    c += (h21(floor(px) + fract(uT * 1.37) * 91.) - .5) * uGrain * (.4 + lum(c));
    vec2 d = (vUv - vec2(.5, .58)) * vec2(1., 1.25);
    vec3 bg = mix(uBg0, uBg1, smoothstep(0., .75, length(d)));
    gl_FragColor = vec4(max(bg + c, 0.), 1.);
`;

export const HOLO_FRAGMENT = `${HOLO_HEAD}
  void main() {
    vec2 px = vUv * uRes / uDpr;
    vec2 uv = vUv;
${HOLO_GLITCH}${HOLO_REST}
  }`;
