// The Discord connection's server and her home channel, picked from what the bot sees now. An admin changes them; a member
// sees the fields hatched and disabled. When the bot cannot be asked the lists are unknown, never empty.
import { useEffect, useState } from 'preact/hooks';
import { getDiscordChannels, getDiscordChoice, getDiscordServers, putDiscord } from '../../../api/connectionDevices';
import type { DiscordChoice } from '../../../api/types';
import { AdminTag } from '../../../components/AdminTag';
import { canSave, said, type Seen } from './pick';

async function seen(read: Promise<{ names: { discord_id: string; name: string }[] }>): Promise<Seen> {
  try {
    return { state: 'ready', names: (await read).names };
  } catch {
    return { state: 'unknown' };
  }
}

function Select({ value, onChange, seenNames, blank, stored, disabled }: {
  value: string; onChange: (v: string) => void; seenNames: Seen; blank: string; stored: string | null; disabled: boolean;
}) {
  const names = seenNames.state === 'ready' ? seenNames.names : [];
  const listed = names.some((i) => i.discord_id === value);
  return (
    <select value={value} disabled={disabled || seenNames.state !== 'ready'} onChange={(e) => onChange(e.currentTarget.value)}>
      <option value="">{disabled || seenNames.state === 'unknown' ? '—' : seenNames.state === 'loading' ? 'Reading…' : blank}</option>
      {value && !listed && value === stored && seenNames.state === 'ready' && <option value={value}>Not one the bot sees</option>}
      {names.map((i) => <option key={i.discord_id} value={i.discord_id}>{i.name}</option>)}
    </select>
  );
}

export function DiscordPick({ id, admin }: { id: number; admin: boolean }) {
  const [stored, setStored] = useState<DiscordChoice | null>(null);
  const [servers, setServers] = useState<Seen>({ state: 'loading' });
  const [channels, setChannels] = useState<Seen>({ state: 'ready', names: [] });
  const [server, setServer] = useState('');
  const [channel, setChannel] = useState('');
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ tone: 'ok' | 'bad'; text: string } | null>(null);
  const [again, setAgain] = useState(0);
  const lookIn = async (guild: string, keep: string) => {
    setChannels({ state: 'loading' });
    setChannel(keep);
    setChannels(await seen(getDiscordChannels(id, guild)));
  };
  useEffect(() => {
    if (!admin) return;
    let live = true;
    setServers({ state: 'loading' });
    void (async () => {
      const [choice, listed] = await Promise.all([getDiscordChoice(id).catch(() => null), seen(getDiscordServers(id))]);
      if (!live) return;
      setStored(choice);
      setServers(listed);
      setServer(choice?.server_id ?? '');
      if (choice?.server_id && listed.state === 'ready') await lookIn(choice.server_id, choice.home_channel_id ?? '');
    })();
    return () => { live = false; };
  }, [id, admin, again]);
  const save = async () => {
    setBusy(true);
    const got = await putDiscord(id, { server_id: server, home_channel_id: channel });
    setBusy(false);
    if (typeof got === 'string') return setNote({ tone: 'bad', text: said(got) });
    setStored(got);
    setNote({ tone: 'ok', text: 'Saved. She answers there from the next message.' });
  };
  return (
    <section class="pk-sec" aria-label="Discord server and home channel">
      <span class="label">Where she is {!admin && <AdminTag />}</span>
      <fieldset class={`pk-fields${admin ? '' : ' hatched'}`} disabled={!admin || busy}>
        <label class="pk-field"><span class="meta">Server</span>
          <Select value={server} seenNames={servers} blank="Pick a server" stored={stored?.server_id ?? null} disabled={!admin}
            onChange={(v) => { setServer(v); setNote(null); if (v) void lookIn(v, ''); else { setChannel(''); setChannels({ state: 'ready', names: [] }); } }} />
        </label>
        <label class="pk-field"><span class="meta">Her home channel</span>
          <Select value={channel} seenNames={server ? channels : { state: 'ready', names: [] }} blank={server ? 'Pick a channel' : 'Pick a server first'}
            stored={stored?.home_channel_id ?? null} disabled={!admin || !server} onChange={(v) => { setChannel(v); setNote(null); }} />
        </label>
        {admin && <button class="btn sm" type="button" disabled={busy || !canSave(server, channel, channels, stored)} onClick={() => void save()}>Save</button>}
      </fieldset>
      {admin && (servers.state === 'unknown' || channels.state === 'unknown') && (
        <div class="dc-act">
          <span class="unk">couldn’t ask Discord what the bot sees</span>
          <button class="btn sm ghost" type="button" onClick={() => setAgain(again + 1)}>Try again</button>
        </div>
      )}
      {admin && stored && !stored.server_id && servers.state === 'ready' && <p class="meta">No server chosen yet, so she answers on Discord only in DMs.</p>}
      {note && <p class={`dc-note ${note.tone}`} role="status">{note.text}</p>}
    </section>
  );
}
