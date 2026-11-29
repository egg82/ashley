// Draws her face on a canvas with three.js. Imported only through `import()` by `Face`, so a page without a face
// never loads three.js. Driven only by `FaceInput`; draws while visible and for the shrink after, then stops.
import {
  AmbientLight, Color, DirectionalLight, Euler, MathUtils, PerspectiveCamera, Quaternion, Scene, Vector3, WebGLRenderer,
} from 'three';
import { faceAssets } from './assets';
import { loadAvatar, type Avatar } from './avatar/avatar';
import { FACE } from './faceData';
import { Drift, type DriftView } from './holo/drift';
import { maskMaterial } from './holo/materials';
import { OUTLINE, makePost, type Post } from './holo/post';
import { Spots } from './holo/spots';
import { makeUniforms, type Uniforms } from './holo/uniforms';
import { FACE_AT_REST, type FaceInput } from './input';
import { FaceMotion, type Frame } from './motion';
import { compileRig } from './weights';

export interface FaceView {
  set(input: FaceInput): void;
  dispose(): void;
}

const ACCENT = new Color('#4fc3ff');
/** How much of her the frame holds (m), and the camera's vertical field of view. */
const FIT = { size: 0.34, fov: 28 } as const;
/** Fixed clocks for the noise under reduced motion, so nothing on screen moves but her mouth. */
const STILL_T = { wire: 2, screen: 3.3 } as const;

interface Parts {
  renderer: WebGLRenderer;
  scene: Scene;
  camera: PerspectiveCamera;
  u: Uniforms;
  post: Post;
  drift: Drift;
  spots: Spots;
  avatar: Avatar;
  motion: FaceMotion;
}

function openRenderer(canvas: HTMLCanvasElement): WebGLRenderer {
  const r = new WebGLRenderer({ canvas, antialias: true, alpha: true });
  r.setPixelRatio(Math.min(devicePixelRatio, 2));
  r.setClearColor(0x000000, 0);
  return r;
}

async function build(canvas: HTMLCanvasElement, base: string): Promise<Parts> {
  const assets = faceAssets(base);
  const renderer = openRenderer(canvas);
  const scene = new Scene();
  const camera = new PerspectiveCamera(FIT.fov, 1, 0.01, 100);
  const key = new DirectionalLight(0xffffff, 2.2);
  key.position.set(0.4, 0.6, 1.5);
  scene.add(key, new AmbientLight(ACCENT, 0.5));
  const u = makeUniforms();
  const drift = new Drift();
  const post = makePost(renderer, scene, camera, drift.texture);
  try {
    const { glb, strands } = await assets;
    const avatar = await loadAvatar(glb, strands, scene, u);
    const spots = new Spots(u);
    spots.anchors = avatar.regions;
    return { renderer, scene, camera, u, post, drift, spots, avatar, motion: new FaceMotion(compileRig(avatar.names)) };
  } catch (e) {
    post.dispose();
    renderer.dispose();
    throw e;
  }
}

function fit(camera: PerspectiveCamera, target: Vector3) {
  const half = MathUtils.degToRad(camera.fov / 2);
  const d = Math.max((FIT.size * 0.54) / Math.tan(half), (FIT.size * 0.55) / (Math.tan(half) * camera.aspect));
  camera.position.set(target.x, target.y, target.z + d);
  camera.lookAt(target);
}

function resize(p: Parts, canvas: HTMLCanvasElement) {
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  if (!w || !h) return;
  p.renderer.setSize(w, h, false);
  p.post.resize(w, h, p.renderer.getPixelRatio());
  p.drift.resize(w, h);
  p.camera.aspect = w / h;
  p.camera.updateProjectionMatrix();
  fit(p.camera, p.avatar.target);
}

const parentQ = new Quaternion();
const turnQ = new Quaternion();
const turn = new Euler();

function pose(p: Parts, f: Frame) {
  for (const { mesh, map } of p.avatar.morphs) {
    const inf = mesh.morphTargetInfluences!;
    for (let j = 0; j < map.length; j++) inf[j] = map[j]! < 0 ? 0 : f.weights[map[j]!]!;
  }
  const { head, headBase } = p.avatar;
  turn.set(f.head.pitch, f.head.yaw, f.head.roll);
  head.parent!.getWorldQuaternion(parentQ);
  head.quaternion.copy(parentQ).invert().multiply(turnQ.setFromEuler(turn)).multiply(parentQ).multiply(headBase);
  head.updateWorldMatrix(true, false);
  p.u.uHeadInv.value.copy(head.matrixWorld).invert();
}

const tmp = new Vector3();

function driftView(p: Parts, mask: ReturnType<typeof maskReader>): DriftView {
  const { clientWidth: w, clientHeight: h } = p.renderer.domElement;
  const c = tmp.copy(p.avatar.target).project(p.camera);
  return {
    centre: { x: (c.x * 0.5 + 0.5) * w, y: (-c.y * 0.5 + 0.5) * h },
    edges: mask,
    faceSpot() {
      const r = p.avatar.regions[Math.floor(Math.random() * p.avatar.regions.length)];
      if (!r) return null;
      const q = r.clone().applyMatrix4(p.avatar.head.matrixWorld).project(p.camera);
      return { x: (q.x * 0.5 + 0.5) * w, y: (-q.y * 0.5 + 0.5) * h };
    },
  };
}

/** Her silhouette's left and right edge (CSS px) on one row, read back from the mask render. */
function maskReader(p: Parts) {
  let buf = new Uint8Array(0);
  return (y: number): [number, number] | null => {
    const rt = p.post.maskRT;
    const dpr = p.renderer.getPixelRatio();
    const gy = Math.round(rt.height - y * dpr);
    if (gy < 0 || gy >= rt.height) return null;
    if (buf.length !== rt.width * 4) buf = new Uint8Array(rt.width * 4);
    p.renderer.readRenderTargetPixels(rt, 0, gy, rt.width, 1, buf);
    let a = -1, b = -1;
    for (let x = 0; x < rt.width; x++) if (buf[x * 4]! > 128) { if (a < 0) a = x; b = x; }
    return a < 0 ? null : [a / dpr, b / dpr];
  };
}

function draw(p: Parts, dt: number, time: number, reduced: boolean, mask: ReturnType<typeof maskReader>, maskMat: ReturnType<typeof maskMaterial>) {
  p.u.uWT.value = reduced ? STILL_T.wire : time;
  p.spots.step(dt, reduced);
  p.post.still(reduced);
  const { holo, outline } = p.post;
  const { target } = p.avatar;
  holo.uniforms.uT!.value = reduced ? STILL_T.screen : time;
  holo.uniforms.uCx!.value = tmp.copy(target).project(p.camera).x * 0.5 + 0.5;
  outline.uniforms.uMidY!.value = tmp.y * 0.5 + 0.5;
  outline.uniforms.uTopY!.value = tmp.copy(target).setY(target.y + 0.1).project(p.camera).y * 0.5 + 0.5;
  p.renderer.setRenderTarget(p.post.maskRT);
  p.scene.overrideMaterial = maskMat;
  p.renderer.clear();
  p.renderer.render(p.scene, p.camera);
  p.scene.overrideMaterial = null;
  p.renderer.setRenderTarget(null);
  p.drift.step(dt, time, reduced, driftView(p, mask));
  p.post.composer.render(dt);
}

export async function openFace(canvas: HTMLCanvasElement, base: string): Promise<FaceView> {
  const p = await build(canvas, base);
  const maskMat = maskMaterial(p.u, OUTLINE.fadeLen);
  const mask = maskReader(p);
  const observer = new ResizeObserver(() => resize(p, canvas));
  observer.observe(canvas);
  resize(p, canvas);
  let input = FACE_AT_REST;
  let raf = 0, last = 0, time = 0, hiddenAt = 0;
  const frame = (now: number) => {
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    time += dt;
    pose(p, p.motion.step(input, dt));
    draw(p, dt, time, input.reduced, mask, maskMat);
    const gone = !input.visible && now - hiddenAt > FACE.transition.shrinkMs;
    raf = gone ? 0 : requestAnimationFrame(frame);
  };
  return {
    set(next) {
      if (input.visible && !next.visible) hiddenAt = performance.now();
      input = next;
      if (!raf && next.visible) {
        last = performance.now();
        raf = requestAnimationFrame(frame);
      }
    },
    dispose() {
      cancelAnimationFrame(raf);
      raf = 0;
      observer.disconnect();
      p.avatar.dispose();
      maskMat.dispose();
      p.drift.texture.dispose();
      p.post.dispose();
      p.renderer.dispose();
    },
  };
}
