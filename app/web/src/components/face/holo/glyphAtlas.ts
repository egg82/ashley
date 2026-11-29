// The glitch rows' glyphs: 32 small data marks (hex digits, brackets, a dot, a bar, a ring, dashes) in 12x18 cells,
// white on clear, 16 to a row.
import { CanvasTexture, LinearFilter } from 'three';

const CHARS = '0123456789ABCDEF[]<>:./|+-=#';
const CW = 12;
const CH = 18;

export function glyphAtlas(): CanvasTexture {
  const c = document.createElement('canvas');
  c.width = CW * 16;
  c.height = CH * 2;
  const g = c.getContext('2d');
  if (g) {
    g.fillStyle = '#fff';
    g.strokeStyle = '#fff';
    g.lineWidth = 1.5;
    g.font = 'bold 14px ui-monospace, Menlo, Consolas, monospace';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    for (let i = 0; i < 32; i++) {
      const x = (i % 16) * CW;
      const y = Math.floor(i / 16) * CH;
      const cx = x + CW / 2;
      const cy = y + CH / 2;
      if (i < CHARS.length) g.fillText(CHARS[i]!, cx, cy + 1);
      else if (i === 28) { g.beginPath(); g.arc(cx, cy, 2, 0, 7); g.fill(); }
      else if (i === 29) g.fillRect(cx - 2, y + 4, 4, CH - 8);
      else if (i === 30) { g.beginPath(); g.arc(cx, cy, 4, 0, 7); g.stroke(); }
      else g.fillRect(x + 2, cy - 1, CW - 4, 2);
    }
  }
  const t = new CanvasTexture(c);
  t.generateMipmaps = false;
  t.minFilter = LinearFilter;
  t.magFilter = LinearFilter;
  return t;
}
