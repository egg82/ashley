// The removal routes of the people harness, over invented people.
import type { Person, RemovalPreview, RemovedPerson } from '../../src/api/types';

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const days = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString();

const gone = (id: number, name: string, ago: number, by: string | null): RemovedPerson => ({
  id, name, removed_at: days(-ago), removed_by: by === null ? null : { id: 1, name: by }, restorable_until: days(30 - ago), expired: ago > 30,
});
let removed: RemovedPerson[] = [gone(7, 'Juniper', 2, 'Maya'), gone(8, 'Bartholomew', 45, null)];

const MUCH: RemovalPreview = {
  private_chats: 14, projects: 2, own_facts: 31, own_connections: 1, own_reminders: 3, own_watches: 1,
  automations: [{ automation_id: 'a', name: 'Porch light at dusk' }, { automation_id: 'b', name: 'Greenhouse fan when it is hot' }],
  proton_mailbox: true, keep_days: 30,
};
const NOTHING: RemovalPreview = {
  private_chats: 0, projects: 0, own_facts: 0, own_connections: 0, own_reminders: 0, own_watches: 0, automations: [],
  proton_mailbox: false, keep_days: 30,
};

export function answerRemoval(path: string, method: string, q: URLSearchParams, people: Person[],
  keep: (next: Person[]) => void): Response | null {
  const asked = q.get('preview') ?? 'much';
  if (path === '/api/people/removed') return json({ removed_people: removed });
  if (/^\/api\/people\/\d+\/removal$/.test(path)) {
    if (asked === 'unread') return json({ code: 'unavailable', detail: '' }, 503);
    return json(asked === 'nothing' ? NOTHING : asked === 'unknown' ? { ...MUCH, automations: null } : MUCH);
  }
  const one = /^\/api\/people\/(\d+)$/.exec(path);
  if (one && method === 'DELETE') {
    if (q.get('refuse')) return json({ code: 'admin_only', detail: '' }, 403);
    const p = people.find((x) => x.id === Number(one[1]));
    keep(people.filter((x) => x !== p));
    if (p) removed = [gone(p.id, p.name, 0, people[0]!.name), ...removed];
    return new Response(null, { status: 204 });
  }
  const back = /^\/api\/people\/(\d+)\/restore$/.exec(path);
  if (back && method === 'POST') {
    if (q.get('refuse')) return json({ code: 'expired', detail: '' }, 409);
    const p = removed.find((x) => x.id === Number(back[1]))!;
    removed = removed.filter((x) => x !== p);
    const restored: Person = { id: p.id, household_id: 1, name: p.name, admin: false };
    keep([...people, restored]);
    return json(restored);
  }
  return null;
}
