// The Home Assistant connection's settings for the shell harness, with cameras to turn. `?turns=none|set|both|gone` sets
// what is stored; `noturners` is a house with no device that pans or tilts; `refused` refuses a save because the house
// stopped offering the picked device, and `unanswered` fails it as a house that does not answer.
const CAMERAS = [['camera.porch', 'Porch camera'], ['camera.bench', 'Bench camera'], ['camera.hall', 'Hall camera']];
const TURNERS = [{ device: 'mount-1', name: 'Porch mount' }, { device: 'mount-2', name: 'Bench mount' }];

const list = (key: string, ids: string[]) => ({ key, ids, per_action: [] });
const cameraList = { type: 'entity_list', domains: ['camera'] };
const SETTINGS = [
  { key: 'look_cameras', field: cameraList, decides: 'taint' },
  { key: 'camera_turns', field: { type: 'device_per_entity', domains: ['camera'] }, decides: 'tier' },
  { key: 'camera_invert_pan', field: cameraList, decides: 'plain' },
  { key: 'camera_invert_tilt', field: cameraList, decides: 'plain' },
];

function stored(as: string) {
  const turns = (device: string) => ({ key: 'camera_turns', ids: [], per_action: [{ action: 'camera.porch', ids: [device] }] });
  const both = [list('camera_invert_pan', ['camera.porch']), list('camera_invert_tilt', ['camera.porch'])];
  return [
    list('look_cameras', ['camera.porch', 'camera.bench']),
    ...(as === 'set' ? [turns('mount-1')] : as === 'both' ? [turns('mount-1'), ...both] : as === 'gone' ? [turns('mount-0')] : []),
  ];
}

let refused = false;

export function connectionSettings(path: string, method: string, as: string): { body: unknown; status?: number } | null {
  const of = /^\/api\/connections\/1\/(settings|catalogue|settings\/history)$/.exec(path)?.[1];
  if (of === 'settings' && method === 'PUT') {
    refused = as === 'refused';
    return refused
      ? { body: { code: 'refused', key: 'camera_turns', reason: 'bad_id', detail: '' }, status: 422 }
      : { body: { code: 'unavailable', detail: '' }, status: 503 };
  }
  if (of === 'settings') return { body: { connection_id: 1, kind: 'home_assistant', revision: 2, settings: SETTINGS, values: stored(as), updated_at: null, updated_by: null } };
  if (of === 'settings/history') return { body: { changes: [], next_before: null } };
  if (of !== 'catalogue') return null;
  const turners = as === 'noturners' ? [] : refused ? TURNERS.slice(0, 1) : TURNERS;
  const entities = CAMERAS.map(([entity_id, name]) => ({ entity_id, name, domain: 'camera', device_class: null }));
  return { body: { entities, actions: [], turners, read_at: '2026-11-27T10:00:00Z' } };
}
