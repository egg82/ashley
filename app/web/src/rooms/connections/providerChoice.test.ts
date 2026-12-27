import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ModelCatalogueProvider } from '../../api/types';
import { pick, pickable, type Pickable } from './providerChoice.ts';

const PATTERN = '[a-z0-9][a-z0-9_-]{0,39}';

function listed(provider: string, name: string, api: string | null): ModelCatalogueProvider {
  return { provider, name, api, model_count: 3, overridden_count: 0, has_connection: null, listed_upstream: true, provider_overrides: [] };
}

const providers = [
  listed('openrouter', 'OpenRouter', 'https://openrouter.ai/api/v1'),
  listed('anthropic', 'Anthropic', null),
  listed('groq', 'Groq', 'https://api.groq.com/openai/v1'),
];
const from = pickable(providers);
const empty = { provider: null, address: '', label: '' };

function offered(id: string): Pickable {
  const found = from.find((p) => p.provider === id);
  assert.ok(found, id);
  return found;
}
const groq = offered('groq');
const openrouter = offered('openrouter');

test('a name the person typed survives picking another provider', () => {
  const typed = { provider: 'groq', address: 'https://api.groq.com/openai/v1', label: 'fast' };
  assert.deepEqual(pick(typed, openrouter, from, PATTERN), { provider: 'openrouter', address: 'https://openrouter.ai/api/v1', label: 'fast' });
});

test('back to a custom address clears what the pick filled and keeps what the person typed', () => {
  const picked = pick(empty, groq, from, PATTERN);
  assert.deepEqual(pick(picked, null, from, PATTERN), empty);
  const edited = { ...picked, address: 'https://eu.groq.test/v1', label: 'mine' };
  assert.deepEqual(pick(edited, null, from, PATTERN), { provider: null, address: 'https://eu.groq.test/v1', label: 'mine' });
});
