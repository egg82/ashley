// Drifting glyph lines, drawn each frame on a small 2D canvas (CSS pixels) that the screen pass reads by channel:
// red lines start inside her silhouette and slide straight out left or right; green ones lift off her face; blue ones
// are born at her edge. Each line fades toward its far end and stutters once on the glitch rows' fast clock.
import { CanvasTexture, LinearFilter } from 'three';

/** Rates are lines per second; max lines at once; flick: the stutter clock (Hz); font/gap in CSS px. */
const DRIFT = { bgRate: 1.6, faceRate: 0.7, edgeRate: 3, max: 24, flick: 22, stutter: 0.4, font: 8, gap: 6, edgeFont: 6, edgeGap: 5, chars: '0123456789ABCDEF<>[]:/.+-=#|' };
const FONT = 'px ui-monospace, Menlo, Consolas, monospace';
const RGB = { bg: '255,0,0', face: '0,255,0', edge: '0,0,255' } as const;

type Kind = keyof typeof RGB;

interface Line {
  x: number;
  y: number;
  /** Heading: 0 right, pi left. */
  a: number;
  v: number;
  life: number;
  age: number;
  kind: Kind;
  ch: string[];
  id: number;
  /** When its one stutter starts. */
  st: number;
}

/** Where she is on screen this frame, CSS px. */
export interface DriftView {
  centre: { x: number; y: number };
  /** Her silhouette's left and right edge on one row, or null where the row misses her. */
  edges(y: number): [number, number] | null;
  /** A random face region, projected; null before her regions are known. */
  faceSpot(): { x: number; y: number } | null;
}

const char = () => DRIFT.chars[Math.floor(Math.random() * DRIFT.chars.length)]!;
const hash = (n: number) => {
  const s = Math.sin(n) * 43758.5453;
  return s - Math.floor(s);
};

export class Drift {
  readonly texture: CanvasTexture;
  private readonly canvas = document.createElement('canvas');
  private readonly g: CanvasRenderingContext2D | null = this.canvas.getContext('2d');
  private readonly lines: Line[] = [];
  private readonly due = [0, 0, 0];
  private nextId = 0;

  constructor() {
    this.texture = new CanvasTexture(this.canvas);
    this.texture.generateMipmaps = false;
    this.texture.minFilter = LinearFilter;
    this.texture.magFilter = LinearFilter;
  }

  resize(w: number, h: number) {
    this.canvas.width = w;
    this.canvas.height = h;
  }

  /** `off`: draw nothing (reduced motion). */
  step(dt: number, time: number, off: boolean, view: DriftView) {
    const g = this.g;
    if (!g) return;
    g.globalCompositeOperation = 'source-over';
    g.fillStyle = '#000';
    g.fillRect(0, 0, this.canvas.width, this.canvas.height);
    if (!off) {
      this.spawn(dt, view);
      this.draw(g, dt, time);
    }
    this.texture.needsUpdate = true;
  }

  private born(x: number, y: number, left: boolean, v: number, life: number, kind: Kind, n: number) {
    this.lines.push({ x, y, a: left ? Math.PI : 0, v, life, age: 0, kind, ch: Array.from({ length: n }, char), id: this.nextId++, st: Math.random() * life });
  }

  private spawn(dt: number, view: DriftView) {
    const h = this.canvas.height;
    const { centre } = view;
    this.due[0]! += dt * DRIFT.bgRate;
    this.due[1]! += dt * DRIFT.faceRate;
    this.due[2]! += dt * DRIFT.edgeRate;
    for (; this.due[0]! >= 1; this.due[0]!--) {
      if (this.lines.length >= DRIFT.max) continue;
      const y = centre.y + (Math.random() - 0.5) * h * 0.5;
      const e = view.edges(y);
      const n = 5 + Math.floor(Math.random() * 8);
      if (!e) continue;
      const left = Math.random() < 0.5;
      const inset = 4 + Math.random() * 12;
      this.born(left ? e[0] + inset + n * DRIFT.gap : e[1] - inset - n * DRIFT.gap, y, left, 8 + Math.random() * 10, 6 + Math.random() * 3, 'bg', n);
    }
    for (; this.due[1]! >= 1; this.due[1]!--) {
      const p = this.lines.length < DRIFT.max ? view.faceSpot() : null;
      if (!p) continue;
      const x = p.x + (Math.random() - 0.5) * h * 0.05;
      const y = p.y + (Math.random() - 0.5) * h * 0.05;
      this.born(x, y, x < centre.x, 6 + Math.random() * 8, 2 + Math.random() * 1.5, 'face', 3 + Math.floor(Math.random() * 3));
    }
    for (; this.due[2]! >= 1; this.due[2]!--) {
      if (this.lines.length >= DRIFT.max) continue;
      const y = centre.y + (Math.random() - 0.5) * h * 0.6;
      const e = view.edges(y);
      if (!e) continue;
      const left = Math.random() < 0.5;
      this.born(left ? e[0] + DRIFT.edgeGap : e[1] - DRIFT.edgeGap, y, left, 6 + Math.random() * 6, 1.5 + Math.random(), 'edge', 3 + Math.floor(Math.random() * 4));
    }
  }

  private draw(g: CanvasRenderingContext2D, dt: number, time: number) {
    g.globalCompositeOperation = 'lighter';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    const tick = Math.floor(time * DRIFT.flick);
    for (let i = this.lines.length - 1; i >= 0; i--) {
      const p = this.lines[i]!;
      p.age += dt;
      if (p.age >= p.life) {
        this.lines.splice(i, 1);
        continue;
      }
      p.x += Math.cos(p.a) * p.v * dt;
      p.y += Math.sin(p.a) * p.v * dt;
      const edge = p.kind === 'edge';
      let x = p.x;
      const k = Math.min(1, p.age / (edge ? 0.15 : 0.5)) * Math.pow(1 - p.age / p.life, 1.5);
      const dx = Math.cos(p.a) * (edge ? DRIFT.edgeGap : DRIFT.gap);
      const n = p.ch.length;
      g.font = (edge ? DRIFT.edgeFont : `bold ${DRIFT.font}`) + FONT;
      if (p.age > p.st && p.age < p.st + DRIFT.stutter) {
        const r = hash(tick * 13.1 + p.id * 7.7);
        if (r < 0.4) continue;
        if (r > 0.8) {
          x += r > 0.9 ? 5 : -5;
          p.ch[Math.floor(r * 97) % n] = char();
        }
      }
      for (let c = 0; c < n; c++) {
        g.fillStyle = `rgba(${RGB[p.kind]},${k * Math.pow(1 - c / n, 1.3)})`;
        g.fillText(p.ch[c]!, x + dx * c, p.y);
      }
    }
  }
}
