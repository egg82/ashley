// GLSL for the hologram's skin, hair and collar surface, patched into MeshStandardMaterial so skinning and morphs keep
// working. The rim is the bright line that blooms; the surface stays under the bloom threshold.

export const SURFACE_VERTEX_HEAD = 'uniform mat4 uHeadInv; attribute float lid; varying float vWY; varying vec3 vHP; varying vec3 vRP; varying float vLid;\n';

export const SURFACE_VERTEX_BODY = `#include <project_vertex>
 vLid = lid; vec4 hW = modelMatrix * vec4(transformed, 1.); vWY = hW.y; vHP = (uHeadInv * hW).xyz; vRP = (modelMatrix * vec4(position, 1.)).xyz;`;

export const SURFACE_FRAGMENT_HEAD = `uniform vec3 uBase; uniform vec3 uRim; uniform float uAlpha; uniform float uFadeY; uniform float uRimGain; uniform vec2 uCrown; uniform float uPaint; uniform vec3 uPaintRGB; uniform float uSkin; uniform vec3 uNose[2]; uniform vec3 uBrow[6]; uniform vec3 uBrowW; uniform vec2 uBrowBend; varying float vLid; varying float vWY; varying vec3 vHP; varying vec3 vRP;
float bSeg(vec2 p, vec2 a, vec2 b, out float t) { vec2 ab = b - a; t = clamp(dot(p - a, ab) / dot(ab, ab), 0., 1.); return distance(p, a + ab * t); }
`;

export const SURFACE_FRAGMENT_BODY = `
  vec3 hV = normalize(vViewPosition);
  float hNdv = clamp(abs(dot(normal, hV)), 0., 1.);
  float hFres = pow(1. - hNdv, 2.2);
  // The nose's steep sides catch the rim as a light band; hold it down around the nose.
  if (uSkin > .5) { vec3 nb = uNose[1] - uNose[0]; float nt = clamp(dot(vHP - uNose[0], nb) / max(dot(nb, nb), 1e-6), 0., 1.);
    hFres *= mix(.15, 1., smoothstep(.014, .045, distance(vHP, uNose[0] + nb * nt))); }
  float hKey = max(dot(normal, normalize(vec3(.35, .55, 1.))), 0.);
  float hLit = .06 + 1.1 * hKey * hKey;
  float hCr = mix(uCrown.y, 1., 1. - smoothstep(uCrown.x, uCrown.x + .03, vWY));
  vec3 hCol = uBase * hLit * .5 + uRim * hFres * uRimGain * hCr + uBase * .2;
  float hA = uAlpha * .22 + hLit * .1 + hFres * .55 + .08;
  // Scalp paint: above the brows' peak on the resting skin, facing up or back.
  float hP = uPaint * smoothstep(uBrow[1].y + .01, uBrow[1].y + .022, vRP.y) * smoothstep(-.2, .15, normal.y - normal.z * .5);
  hCol = mix(hCol, uPaintRGB, hP); hA = mix(hA, .85, hP);
  // Brows painted on the skin at rest, so they ride the brow morphs: a tapered stroke per side with two arches.
  if (uSkin > .5 && uBrowW.x > 0. && vRP.z > uBrow[0].z - .06) {
    float bm = 0., t0, t1;
    for (int bs = 0; bs < 2; bs++) {
      vec2 q = vRP.xy; vec3 a = uBrow[bs * 3], b = uBrow[bs * 3 + 1], c = uBrow[bs * 3 + 2];
      bSeg(q, a.xy, b.xy, t0); bSeg(q, b.xy, c.xy, t1);
      float d0 = bSeg(q - vec2(0., uBrowBend.x * 4. * t0 * (1. - t0)), a.xy, b.xy, t0), d1 = bSeg(q - vec2(0., uBrowBend.y * 4. * t1 * (1. - t1)), b.xy, c.xy, t1);
      float w0 = mix(uBrowW.x, uBrowW.y, t0), w1 = mix(uBrowW.y, uBrowW.z, t1);
      bm = max(bm, max(1. - smoothstep(w0 * .7, w0, d0), 1. - smoothstep(w1 * .7, w1, d1)));
    }
    float grain = fract(sin(dot(floor(vRP.xy * vec2(2600., 700.)), vec2(12.99, 78.23))) * 43758.5);
    hCol = mix(hCol, min(hCol * .62, uBase * .13), bm * (.7 + .2 * grain));
  }
  // Lash lines along the lid margins; more opaque as well as darker, or the dark background just shows through.
  if (uSkin > .5) { float lw = clamp(vLid, 0., 1.); hCol = mix(hCol, uBase * .025, lw); hA = mix(hA, .9, lw * .8); }
  // Below the jaw she fades evenly to nothing.
  float hFade = smoothstep(uFadeY - .12, uFadeY, vWY); hFade *= hFade * hFade;
  if (hFade < .01) discard;
  gl_FragColor = vec4(hCol, clamp(hA * hFade, 0., .95));`;
