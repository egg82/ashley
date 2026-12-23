// The bytes behind the gallery's file, image and audio samples, by name. Invented, and small enough to write here.

/** One page of large text, with the offsets a reader needs. */
function pdf(text) {
  const draw = `BT /F1 26 Tf 60 700 Td (${text}) Tj ET`;
  const parts = [
    '<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    `<< /Length ${draw.length} >>\nstream\n${draw}\nendstream`, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ];
  let out = '%PDF-1.4\n';
  const starts = parts.map((p, i) => { const s = out.length; out += `${i + 1} 0 obj\n${p}\nendobj\n`; return s; });
  const table = out.length;
  out += `xref\n0 6\n0000000000 65535 f \n${starts.map((s) => `${String(s).padStart(10, '0')} 00000 n \n`).join('')}`;
  return `${out}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${table}\n%%EOF\n`;
}

/** Three seconds of quiet 8 kHz tone. */
function wav() {
  const n = 24000;
  const b = Buffer.alloc(44 + n, 128);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(8000, 24); b.writeUInt32LE(8000, 28); b.writeUInt16LE(1, 32); b.writeUInt16LE(8, 34); b.write('data', 36); b.writeUInt32LE(n, 40);
  for (let i = 0; i < n; i++) b[44 + i] = 128 + Math.round(20 * Math.sin(i / 3));
  return b;
}

const rows = Array.from({ length: 80 }, (_, i) => `2026-05-${String((i % 28) + 1).padStart(2, '0')},Box ${(i % 2) + 1},${31 + (i * 7) % 30},"${i % 9 ? 'fine' : 'dry, watered'}"`);

const log = Array.from({ length: 3000 }, (_, i) => `${String(i).padStart(4, '0')} soil read, pump off`).join('\n');

export const FILES = {
  'pump-log.txt': log,
  'shelf-wall.svg': '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 520"><rect width="900" height="520" fill="#8fa3b0"/><rect y="450" width="900" height="70" fill="#574a40"/><rect x="620" y="60" width="200" height="260" fill="#dcebf5"/><path d="M720 60v260M620 190h200" stroke="#6b7d8a" stroke-width="8"/><rect x="90" y="150" width="420" height="22" fill="#b0773f"/><path d="M150 172v70h50zM410 172v70h50z" fill="#33414d"/><rect x="190" y="90" width="26" height="60" fill="#b2483c"/><rect x="222" y="80" width="30" height="70" fill="#3e6f8e"/></svg>',
  'balcony-notes.md': '# Balcony watering\n\nThe sensor reads every **10 minutes** and says `dry` when it crosses the line.\n\n- pump bracket printed in PETG\n- 4 mm tubing, 2 m\n\n| box | sun | holds |\n|---|---|--:|\n| 1 | morning | 9 L |\n| 2 | all day | 6 L |\n\n<img src=x onerror="document.title=\'injected\'">\n',
  'moisture.py': '# Soil moisture: "dry" over MQTT\nimport time\n\nDRY = 2600\n\ndef read(adc):\n    """The middle of five readings."""\n    got = sorted(adc.read(0) for _ in range(5))\n    return got[2]\n\nwhile True:\n    if read(adc) > DRY:\n        mqtt.publish("balcony/soil", "dry")\n    time.sleep(600)\n',
  'readings.csv': `day,box,moisture %,note\n${rows.join('\n')}\n`,
  'packing.txt': 'Tent, poles, pegs\nStove and one gas canister\nWillow: the blue sleeping bag\n\nBen brings the water.\n',
  'pump.pdf': pdf('Pump: 5 V, 240 mA, 1.2 L/min'),
  'bench-note.wav': wav(),
};
