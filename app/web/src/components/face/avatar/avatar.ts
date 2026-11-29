// Her head from the GLB, dressed as a hologram: every mesh is hidden and drawn instead by clones in the hologram's
// materials (sharing its skeleton and morph weights), and the strand hair rides the head bone.
import { Group, Quaternion, Vector3, type Bone, type Material, type Mesh, type Object3D, type Scene } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { eyeMaterial, holoHull, holoPatchWire, holoSurface, prepassMaterial } from '../holo/materials';
import type { Uniforms } from '../holo/uniforms';
import type { Strands } from '../strandFile';
import { colourEyes } from './eyes';
import { strandHair } from './hair';
import { isEye, placeLandmarks } from './landmarks';

/** Per mesh: surface alpha, whether it gets a silhouette hull, brightness. Brows and lashes are painted on the skin
 * instead; the GLB's own hair gives way to the strands. The face is the brightest thing on screen. */
const PARTS: [RegExp, { alpha: number; hull: boolean; gain: number } | null][] = [
  [/eyebrow|eyelash|tongue/i, null],
  [/teeth/i, { alpha: 0.12, hull: false, gain: 1 }],
  [/collar/i, { alpha: 0.22, hull: true, gain: 0.9 }],
  [/^Human$/, { alpha: 0.32, hull: true, gain: 1.55 }],
];
/** Below the jaw she fades out this far under the head's centre (m); the bald crown dims from just under its top. */
const FADE_DROP = 0.06;
const CROWN_DY = -0.015;
/** How much light a bald scalp keeps under strands. */
const CROWN_KEEP = 0.3;

export interface Avatar {
  head: Bone;
  /** The head bone's rest rotation, which the head's turn is applied on top of. */
  headBase: Quaternion;
  /** Where the camera looks: a little above the head bone. */
  target: Vector3;
  /** Morph names of the face mesh, which holds every unit. */
  names: string[];
  /** Each morphing mesh with its morph index → name index. */
  morphs: { mesh: Mesh; map: Int16Array }[];
  /** Face regions a wire patch starts on, head frame. */
  regions: Vector3[];
  dispose(): void;
}

function morphMap(m: Mesh, at: Map<string, number>): Int16Array {
  const dict = m.morphTargetDictionary ?? {};
  const map = new Int16Array(Object.keys(dict).length).fill(-1);
  for (const [n, i] of Object.entries(dict)) map[i] = at.get(n) ?? -1;
  return map;
}

function dress(m: Mesh, u: Uniforms, made: Material[]) {
  const add = (mat: Material, order: number) => {
    const c = m.clone();
    c.material = mat;
    c.frustumCulled = false;
    c.morphTargetInfluences = m.morphTargetInfluences;
    c.renderOrder = order;
    m.parent?.add(c);
    made.push(mat);
    return c;
  };
  if (isEye(m.name)) {
    m.geometry = m.geometry.clone();
    colourEyes(m.geometry);
    add(eyeMaterial(), 1); // after the skin's pre-pass, so the eyeballs never show through the skin around them
    return;
  }
  const part = PARTS.find(([re]) => re.test(m.name));
  if (!part || !part[1]) return;
  const { alpha, hull, gain } = part[1];
  add(prepassMaterial(), 0);
  add(holoSurface(u, alpha, gain, m.name === 'Human'), 1);
  if (hull) add(holoHull(u), 2);
  if (m.name === 'Human' || /collar/i.test(m.name)) add(holoPatchWire(u), 3);
}

export async function loadAvatar(glb: ArrayBuffer, strands: Strands, scene: Scene, u: Uniforms): Promise<Avatar> {
  const gltf = await new GLTFLoader().parseAsync(glb.slice(0), '');
  const holder = new Group();
  holder.add(gltf.scene);
  scene.add(holder);
  const found: Mesh[] = [];
  gltf.scene.traverse((o: Object3D) => {
    if ((o as Mesh).isMesh) found.push(o as Mesh);
  });
  const named = gltf.scene.getObjectByName('head');
  const head = named && (named as Bone).isBone ? (named as Bone) : null;
  const face = found.find((m) => m.name === 'Human') ?? found[0];
  if (!head || !face) throw new Error('face GLB has no head bone or face mesh');
  const names = Object.keys(face.morphTargetDictionary ?? {});
  const at = new Map(names.map((n, i) => [n, i]));
  const made: Material[] = [];
  const morphs = found.filter((m) => m.morphTargetInfluences).map((mesh) => ({ mesh, map: morphMap(mesh, at) }));
  for (const m of found) {
    dress(m, u, made);
    m.visible = false;
  }
  return finish(holder, head, found, strands, u, { names, morphs, made });
}

function finish(holder: Group, head: Bone, found: Mesh[], strands: Strands, u: Uniforms, built: { names: string[]; morphs: Avatar['morphs']; made: Material[] }): Avatar {
  holder.updateMatrixWorld(true);
  const target = new Vector3().setFromMatrixPosition(head.matrixWorld);
  target.y += 0.03;
  u.uFadeY.value = target.y - FADE_DROP;
  const regions = placeLandmarks(found, head, target.x, u);
  const hair = strandHair(strands);
  head.add(hair);
  u.uCrown.value.set(target.y + CROWN_DY, CROWN_KEEP);
  u.uPaint.value = 1;
  return {
    head, headBase: head.quaternion.clone(), target, names: built.names, morphs: built.morphs, regions,
    dispose() {
      holder.removeFromParent();
      holder.traverse((o) => (o as Mesh).geometry?.dispose());
      hair.traverse((o) => { (o as Mesh).geometry?.dispose(); ((o as Mesh).material as Material | undefined)?.dispose(); });
      for (const m of built.made) m.dispose();
    },
  };
}
