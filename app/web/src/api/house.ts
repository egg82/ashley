// A person's house routes: the household's lights and scenes, pressed from a signed-in screen, the house at a glance, and
// its printers.
import { answer } from './client';
import type { paths } from './schema';
import type { HouseFix, HouseGlance, HousePrinter, KioskControl } from './types';

type ControlDone = paths['/api/house/controls/{name}']['post']['responses'][200]['content']['application/json'];

/** The household's lights and scenes, each light with whether it is on (null when the house could not say). */
export async function getHouseControls(): Promise<KioskControl[]> {
  return (await answer<{ controls: KioskControl[] }>(await fetch('/api/house/controls'), 200, 'GET /api/house/controls')).controls;
}

/** Presses control `name` as the person; whether her tool reported it done. A 429 is the person's rate. */
export async function pressHouseControl(name: string): Promise<boolean> {
  const response = await fetch(`/api/house/controls/${encodeURIComponent(name)}`, { method: 'POST' });
  return (await answer<ControlDone>(response, 200, 'POST /api/house/controls/{name}')).done;
}

/** Who is home and what needs the person; a part that cannot be read is null. */
export async function getHouseGlance(): Promise<HouseGlance> {
  return answer(await fetch('/api/house/glance'), 200, 'GET /api/house/glance');
}

/** Runs the safe action on an attention row (lock or close) as the person; whether her tool reported it done. A 429 is the person's rate. */
export async function fixHouseAttention(fix: Pick<HouseFix, 'entity_id' | 'action'>): Promise<boolean> {
  const response = await fetch('/api/house/attention/fix', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ entity_id: fix.entity_id, action: fix.action }),
  });
  return (await answer<ControlDone>(response, 200, 'POST /api/house/attention/fix')).done;
}

/** The household's printers: empty with no printing manager, null when they cannot all be read now. */
export async function getHousePrinters(): Promise<HousePrinter[] | null> {
  return (await answer<{ printers: HousePrinter[] | null }>(await fetch('/api/house/printers'), 200, 'GET /api/house/printers')).printers;
}
