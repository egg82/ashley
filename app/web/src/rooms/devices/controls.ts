// What of the house a person may pick on a device: the lights and scenes for a touch control, the speakers a reply plays on.
import { signal } from '@preact/signals';
import { getCatalogue } from '../../api/connectionSettings';
import { getConnections } from '../../api/connections';
import type { CatalogueEntityInfo } from '../../api/types';

export type Lights = { state: 'loading' } | { state: 'none' } | { state: 'failed' } | { state: 'ready'; lights: CatalogueEntityInfo[] };

export const lights = signal<Lights>({ state: 'loading' });
/** The house's `media_player` entities, in the same shape. */
export const speakers = signal<Lights>({ state: 'loading' });

/** Reads the entities in `domains` of the household's Home Assistant, or notes it has none or could not be read. */
async function fromHouse(into: typeof lights, domains: string[]): Promise<void> {
  into.value = { state: 'loading' };
  try {
    const held = (await getConnections()).connections.find((c) => c.kind === 'home_assistant');
    into.value = held ? { state: 'ready', lights: (await getCatalogue(held.id, domains)).entities } : { state: 'none' };
  } catch {
    into.value = { state: 'failed' };
  }
}

export const loadLights = (): Promise<void> => fromHouse(lights, ['light', 'scene']);
export const loadSpeakers = (): Promise<void> => fromHouse(speakers, ['media_player']);
