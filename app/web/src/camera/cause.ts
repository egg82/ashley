// Why a camera card is up, as the line under its title: what raised it and when. Built from the feed's `cause` (a
// detector's class, or `asked` when she put it up) and `at`, never from anything she said. A class with no label here
// is shown as itself rather than hidden; a feed shown before the fields were kept has neither and gets no line.
const LABELS: Record<string, string> = {
  ring: 'Rang',
  camera_person: 'Person seen',
  asked: 'Asked for',
};

export const causeLabel = (cause: string): string => LABELS[cause] ?? cause;

export function causeLine(cause: string | null, at: string | null, clock: (when: Date) => string): string | null {
  if (!cause) return null;
  const when = at === null ? null : new Date(at);
  return when === null || Number.isNaN(when.getTime()) ? causeLabel(cause) : `${causeLabel(cause)} · ${clock(when)}`;
}
