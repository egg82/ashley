// The hologram's materials: built-in materials patched with onBeforeCompile, so skinning and morphs keep working.
// Each surface draws only where it is front-most: a depth pre-pass (order 0) writes depth first.
import {
  AdditiveBlending, BackSide, Color, DoubleSide, LessEqualDepth, MeshBasicMaterial, MeshStandardMaterial, Vector2,
  type WebGLProgramParametersWithUniforms,
} from 'three';
import { SURFACE_FRAGMENT_BODY, SURFACE_FRAGMENT_HEAD, SURFACE_VERTEX_BODY, SURFACE_VERTEX_HEAD } from './surfaceGlsl';
import { WIRE_PATCH, type Uniforms } from './uniforms';

const RIM = new Color(0x9fd2ff);
const LINE = new Color(0xb4dcff);
const PROJ = new Color(0xc6dcff);
const PAINT_RGB = new Color(0.32, 0.48, 0.68);
/** How far (m) the front and back halves of each painted brow bow up (negative: down) mid-way. */
const BROW_BEND = [0.0007, -0.0002] as const;

type Shader = WebGLProgramParametersWithUniforms;

export function prepassMaterial(): MeshBasicMaterial {
  return new MeshBasicMaterial({ colorWrite: false, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 2 });
}

/** A translucent surface with a fresnel rim. `skin` marks her skin: scalp paint, the nose's rim hold-down, brows and lashes. */
export function holoSurface(u: Uniforms, alpha: number, gain: number, skin: boolean): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ transparent: true, depthWrite: false, depthFunc: LessEqualDepth });
  const base = PROJ.clone().multiplyScalar(gain);
  m.onBeforeCompile = (sh: Shader) => {
    Object.assign(sh.uniforms, {
      uBase: { value: base }, uRim: { value: RIM }, uAlpha: { value: alpha }, uFadeY: u.uFadeY, uRimGain: u.uRimGain,
      uCrown: u.uCrown, uPaint: skin ? u.uPaint : { value: 0 }, uPaintRGB: { value: PAINT_RGB }, uSkin: { value: skin ? 1 : 0 },
      uHeadInv: u.uHeadInv, uNose: u.uNose, uBrow: u.uBrow, uBrowW: u.uBrowW, uBrowBend: { value: new Vector2(...BROW_BEND) },
    });
    sh.vertexShader = SURFACE_VERTEX_HEAD + sh.vertexShader.replace('#include <project_vertex>', SURFACE_VERTEX_BODY);
    sh.fragmentShader = SURFACE_FRAGMENT_HEAD + sh.fragmentShader.replace('#include <opaque_fragment>', SURFACE_FRAGMENT_BODY);
  };
  return m;
}

/** A back-face hull pushed out along the normal: it shows only at the silhouette, as a bright line. */
export function holoHull(u: Uniforms): MeshBasicMaterial {
  const m = new MeshBasicMaterial({ side: BackSide, transparent: true });
  m.onBeforeCompile = (sh: Shader) => {
    Object.assign(sh.uniforms, { uLine: { value: LINE }, uFadeY: u.uFadeY, uHullGain: u.uHullGain, uCrown: u.uCrown });
    sh.vertexShader = 'varying float vWY;\n' + sh.vertexShader
      .replace('#include <skinning_vertex>', '#include <skinning_vertex>\n transformed += normalize(objectNormal) * 0.0012;')
      .replace('#include <project_vertex>', '#include <project_vertex>\n vWY = (modelMatrix * vec4(transformed, 1.)).y;');
    sh.fragmentShader = 'uniform vec3 uLine; uniform float uFadeY; uniform float uHullGain; uniform vec2 uCrown; varying float vWY;\n' +
      sh.fragmentShader.replace('#include <opaque_fragment>',
        'float hF = smoothstep(uFadeY - .08, uFadeY, vWY); if (hF < .02) discard; hF *= mix(uCrown.y, 1., 1. - smoothstep(uCrown.x, uCrown.x + .03, vWY)); gl_FragColor = vec4(uLine * hF * uHullGain, 1.);');
  };
  return m;
}

const PATCH_NOISE = `
float wH(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
float wN(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(mix(wH(i), wH(i + vec3(1, 0, 0)), f.x), mix(wH(i + vec3(0, 1, 0)), wH(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(wH(i + vec3(0, 0, 1)), wH(i + vec3(1, 0, 1)), f.x), mix(wH(i + vec3(0, 1, 1)), wH(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
`;

const PATCH_BODY = `
  vec3 wP = vHP * ${WIRE_PATCH.scale.toFixed(1)};
  float wn = wN(wP + vec3(0., uWT * .05, uWT * .03)) * .7 + wN(wP * 2.3 - vec3(uWT * .04)) * .3;
  float wM = 0.;
  for (int i = 0; i < ${WIRE_PATCH.spots}; i++) {
    float r = uSpotR[i], d = distance(vHP, uSpots[i].xyz) + (wn - .5) * r * .9;
    wM = max(wM, uSpots[i].w * (1. - smoothstep(r * .35, r, d)));
  }
  for (int i = 0; i < 3; i++) wM *= smoothstep(uHoles[i].w, uHoles[i].w * 1.8, distance(vHP, uHoles[i].xyz));
  wM *= smoothstep(uFadeY, uFadeY + .04, vWY) * mix(uCrown.y, 1., 1. - smoothstep(uCrown.x, uCrown.x + .03, vWY));
  if (wM < .01) discard;
  gl_FragColor = vec4(uLine * ${WIRE_PATCH.gain}, wM);`;

/** A faint wireframe over her skin, shown only in roaming patches held off the eyes and mouth. */
export function holoPatchWire(u: Uniforms): MeshBasicMaterial {
  const m = new MeshBasicMaterial({ wireframe: true, transparent: true, depthWrite: false, depthFunc: LessEqualDepth, blending: AdditiveBlending });
  m.onBeforeCompile = (sh: Shader) => {
    Object.assign(sh.uniforms, { uLine: { value: LINE }, uFadeY: u.uFadeY, uHeadInv: u.uHeadInv, uWT: u.uWT, uHoles: u.uHoles, uCrown: u.uCrown, uSpots: u.uSpots, uSpotR: u.uSpotR });
    sh.vertexShader = 'uniform mat4 uHeadInv; varying vec3 vHP; varying float vWY;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\n vec4 hW = modelMatrix * vec4(transformed, 1.); vWY = hW.y; vHP = (uHeadInv * hW).xyz;');
    sh.fragmentShader = `uniform vec3 uLine; uniform float uFadeY, uWT; uniform vec4 uHoles[3]; uniform vec4 uSpots[${WIRE_PATCH.spots}]; uniform float uSpotR[${WIRE_PATCH.spots}]; uniform vec2 uCrown; varying vec3 vHP; varying float vWY;\n` +
      PATCH_NOISE + sh.fragmentShader.replace('#include <opaque_fragment>', PATCH_BODY);
  };
  return m;
}

/** Her silhouette for the outline: every visible mesh in flat white; red carries a slightly longer copy of her fade. */
export function maskMaterial(u: Uniforms, fadeLen: number): MeshBasicMaterial {
  const m = new MeshBasicMaterial({ side: DoubleSide });
  m.onBeforeCompile = (sh: Shader) => {
    Object.assign(sh.uniforms, { uFadeY: u.uFadeY });
    sh.vertexShader = 'varying float vWY;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\n vWY = (modelMatrix * vec4(transformed, 1.)).y;');
    sh.fragmentShader = 'uniform float uFadeY; varying float vWY;\n' + sh.fragmentShader.replace('#include <opaque_fragment>',
      `float f = smoothstep(uFadeY - ${fadeLen}, uFadeY, vWY); gl_FragColor = vec4(f * f * f, 0., 0., 1.);`);
  };
  return m;
}

export const eyeMaterial = () => new MeshBasicMaterial({ vertexColors: true });
