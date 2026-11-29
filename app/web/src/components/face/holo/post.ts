// The hologram's post chain: render, outline (from a silhouette mask, before bloom), bloom, then the screen pass.
import { Color, HalfFloatType, Vector2, Vector3, Vector4, WebGLRenderTarget, type Camera, type CanvasTexture, type Scene, type WebGLRenderer } from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { glyphAtlas } from './glyphAtlas';
import { HOLO_FRAGMENT, PASS_VERTEX, outlineFragment } from './postGlsl';

/** bloom: strength, radius, threshold. band: depth, height, seconds per sweep, seconds between sweeps' starts (#241:
 * a quick ~4 s sweep every 16 s). spell: glitches come only in spells: seconds on, seconds between starts, first start
 * (#241: ~2 s every 8 s, between CRT sweeps). rows: how many glyph bands burst. */
export const POST = { bloom: [0.42, 0.35, 0.78], halo: 1, rows: 0.065, band: [0.35, 0.06, 4, 16], spell: [2, 8, 5], glitch: 0.012, grain: 0.018, scan: 0.34 } as const;
/** fall: the outline's falloff in CSS px; fadeLen: its fade below the neck, a little longer than the body's. */
export const OUTLINE = { fall: 2.3, fadeLen: 0.15 } as const;

export interface Post {
  composer: EffectComposer;
  maskRT: WebGLRenderTarget;
  outline: ShaderPass;
  holo: ShaderPass;
  resize(w: number, h: number, dpr: number): void;
  /** Turn the screen's moving effects off (reduced motion) or back on. */
  still(on: boolean): void;
  dispose(): void;
}

export function makePost(renderer: WebGLRenderer, scene: Scene, camera: Camera, overlay: CanvasTexture): Post {
  const composer = new EffectComposer(renderer, new WebGLRenderTarget(1, 1, { type: HalfFloatType }));
  composer.addPass(new RenderPass(scene, camera));
  const maskRT = new WebGLRenderTarget(1, 1);
  const outline = new ShaderPass({
    uniforms: { tDiffuse: { value: null }, tMask: { value: null }, uRes: { value: new Vector2(1, 1) }, uDpr: { value: 1 }, uTopY: { value: 1 }, uMidY: { value: 0.5 }, uOut: { value: POST.halo } },
    vertexShader: PASS_VERTEX,
    fragmentShader: outlineFragment(OUTLINE.fall),
  });
  outline.uniforms.tMask!.value = maskRT.texture; // after construction: ShaderPass cannot clone a render target's texture
  composer.addPass(outline);
  const [strength, radius, threshold] = POST.bloom;
  composer.addPass(new UnrealBloomPass(new Vector2(1, 1), strength, radius, threshold));
  const glyphs = glyphAtlas();
  const holo = new ShaderPass({
    uniforms: {
      tDiffuse: { value: null }, tGlyph: { value: glyphs }, uRes: { value: new Vector2(1, 1) }, uDpr: { value: 1 }, uT: { value: 0 }, uCx: { value: 0.5 },
      uBg0: { value: new Color(0x0b1c30) }, uBg1: { value: new Color(0x04080f) },
      uRows: { value: POST.rows }, uGlitch: { value: POST.glitch }, uGrain: { value: POST.grain }, uScan: { value: POST.scan },
      tOver: { value: null }, uBand: { value: new Vector4(...POST.band) }, uSpell: { value: new Vector3(...POST.spell) },
    },
    vertexShader: PASS_VERTEX,
    fragmentShader: HOLO_FRAGMENT,
  });
  holo.uniforms.tOver!.value = overlay; // after construction: a cloned canvas texture would never see its updates
  composer.addPass(holo);
  composer.addPass(new OutputPass());
  return {
    composer, maskRT, outline, holo,
    resize(w, h, dpr) {
      composer.setPixelRatio(dpr);
      composer.setSize(w, h);
      for (const p of [holo, outline]) {
        (p.uniforms.uRes!.value as Vector2).set(w * dpr, h * dpr);
        p.uniforms.uDpr!.value = dpr;
      }
      maskRT.setSize(w * dpr, h * dpr);
    },
    still(on) {
      (holo.uniforms.uBand!.value as Vector4).x = on ? 0 : POST.band[0];
      holo.uniforms.uRows!.value = on ? 0 : POST.rows;
      holo.uniforms.uGlitch!.value = on ? 0 : POST.glitch;
    },
    dispose() {
      composer.dispose();
      maskRT.dispose();
      glyphs.dispose();
    },
  };
}
