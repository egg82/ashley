// A facts piece's body read as rows.
export type Row = {
  name: string; label?: string; value: number | string; unit?: string; source: string; tolerance?: number; ref?: string;
};

export const SOURCES = ['measured', 'stated', 'seen', 'datasheet', 'accepted', 'bound', 'guessed'];

function rowOf(raw: unknown): Row | null {
  if (!raw || typeof raw !== 'object') return null;
  const r = raw as Record<string, unknown>;
  const { kind, name, label, value, unit, source, tolerance, ref } = r;
  if (typeof name !== 'string' || typeof source !== 'string') return null;
  const choice = kind === 'choice' && typeof label === 'string' && typeof value === 'string';
  if (!choice && (kind !== undefined || typeof value !== 'number' || typeof unit !== 'string')) return null;
  return {
    name, source,
    value: value as number | string,
    label: choice ? (label as string) : undefined,
    unit: choice ? undefined : (unit as string),
    tolerance: typeof tolerance === 'number' ? tolerance : undefined,
    ref: typeof ref === 'string' && ref ? ref : undefined,
  };
}

export function rowsOf(body: string): Row[] | null {
  try {
    const got: unknown = JSON.parse(body);
    const items = got && typeof got === 'object' ? (got as { items?: unknown }).items : null;
    if (!Array.isArray(items)) return null;
    const rows = items.map(rowOf);
    return rows.every((r): r is Row => r !== null) ? rows : null;
  } catch {
    return null;
  }
}

/** A measurement's key as words: `stud_spacing` reads "Stud spacing". */
export function named(row: Row): string {
  const words = row.label ?? row.name.split('_').join(' ');
  return words.slice(0, 1).toUpperCase() + words.slice(1);
}
