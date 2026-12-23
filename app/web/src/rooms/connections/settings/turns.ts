// What turns a camera: the device a person picks for each camera she may look through, and whether its picture moves
// against the device's own left/right or up/down. Pure over the catalogue and the draft, so it is tested without the page.
import type { SettingsRefused } from '../../../api/types';
import { idsOf, LIST, toggled, withIds, type Draft } from './draft.ts';
import { cameraLines, type House, type Line } from './house.ts';

export const TURNS = 'camera_turns';
export const INVERT_PAN = 'camera_invert_pan';
export const INVERT_TILT = 'camera_invert_tilt';

export interface TurnLine extends Line {
  /** The device picked for it, or '' for none. */
  device: string;
  /** The picked device is not among those the house has now. */
  gone: boolean;
  options: { device: string; name: string }[];
  pan: boolean;
  tilt: boolean;
}

export interface Turning {
  /** Why some or all cameras have no picker, or null. */
  note: string | null;
  lines: TurnLine[];
}

function turnLine(house: House, draft: Draft, camera: Line): TurnLine {
  const device = idsOf(draft, TURNS, camera.id)[0] ?? '';
  const offered = house?.turners ?? [];
  const gone = house !== null && device !== '' && !offered.some((t) => t.device === device);
  const kept = device !== '' && !offered.some((t) => t.device === device);
  const stored = { device, name: gone ? 'Picked device (not there now)' : 'Picked device' };
  return {
    ...camera, device, gone, options: kept ? [...offered, stored] : offered,
    pan: idsOf(draft, INVERT_PAN).includes(camera.id), tilt: idsOf(draft, INVERT_TILT).includes(camera.id),
  };
}

function noteOf(house: House, cameras: number): string | null {
  if (house && house.turners.length === 0) return 'No device in Home Assistant pans or tilts, so there is nothing to turn a camera with.';
  if (cameras === 0) return 'Switch a camera on above to pick what turns it.';
  return house ? null : 'The devices that can turn a camera aren’t known yet.';
}

/** A line per camera of `domain` she may look through that has a device to pick from or one already picked. */
export function turning(house: House, draft: Draft, domain: string): Turning {
  const cameras = cameraLines(house, idsOf(draft, 'look_cameras'), domain).filter((l) => l.only);
  const lines = cameras.map((c) => turnLine(house, draft, c)).filter((l) => l.options.length > 0);
  return { note: noteOf(house, cameras.length), lines };
}

/** The draft with `device` turning `camera`; '' is none. */
export function withDevice(draft: Draft, camera: string, device: string): Draft {
  return withIds(draft, TURNS, camera, device ? [device] : []);
}

/** The draft with `camera` added to or taken from the inverted list `key`. */
export function flippedAxis(draft: Draft, key: typeof INVERT_PAN | typeof INVERT_TILT, camera: string): Draft {
  return withIds(draft, key, LIST, toggled(idsOf(draft, key), camera));
}

/** Whether a refused save was for a device the house no longer offers. */
export function deviceGone(refused: SettingsRefused): boolean {
  return refused.key === TURNS && refused.reason === 'bad_id';
}
