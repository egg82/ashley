// The voice the household hears her in, chosen by name from the speech provider's own list.
import { useEffect, useState } from 'preact/hooks';
import type { HouseholdVoice } from '../../api/types';
import { loadVoice, saveVoice, voice, voiceSaid, voiceSaving, voiceState } from './voice';
import { chosenValue, voiceNote, voiceOptions } from './voiceLine';

const SAID: Record<NonNullable<typeof voiceSaid.value>, string> = {
  saved: 'Saved. She goes by it from her next reply.',
  not_offered: "That voice isn't offered now. Nothing changed.",
  failed: "That didn't go through. Nothing changed.",
};

function Choice({ v }: { v: HouseholdVoice }) {
  const stored = chosenValue(v);
  const [picked, setPicked] = useState(stored);
  return (
    <form class="cn-form hh-voice" onSubmit={(e) => { e.preventDefault(); void saveVoice(picked || null); }}>
      {(v.listing !== 'unwired' || stored !== '') && (
        <label>
          <span class="meta">Ashley's voice</span>
          <select value={picked} onChange={(e) => { setPicked(e.currentTarget.value); voiceSaid.value = null; }}>
            {voiceOptions(v).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
      )}
      <p class="meta">{voiceNote(v)}</p>
      {(picked !== stored || v.listing === 'unreadable') && (
        <div class="hh-voice-acts">
          {picked !== stored && <button class="btn sm primary" type="submit" disabled={voiceSaving.value}>Save</button>}
          {picked !== stored && <button class="btn sm ghost" type="button" onClick={() => setPicked(stored)}>Undo</button>}
          {v.listing === 'unreadable' && <button class="btn sm ghost" type="button" onClick={() => void loadVoice()}>Try again</button>}
        </div>
      )}
    </form>
  );
}

export function VoicePanel() {
  useEffect(() => {
    void loadVoice();
    return () => void (voiceSaid.value = null);
  }, []);
  const v = voice.value;
  const said = voiceSaid.value;
  return (
    <section class="panel hh-voicep" aria-labelledby="hh-voice-h">
      <div class="ph"><h3 id="hh-voice-h">Her voice</h3></div>
      <div class="dc-body">
        {voiceState.value === 'failed' && (
          <p><span class="unk">couldn't read her voice</span>{' '}
            <button class="btn sm ghost" type="button" onClick={() => void loadVoice()}>Try again</button></p>
        )}
        {voiceState.value === 'loading' && <span class="meta">Reading her voices…</span>}
        {voiceState.value === 'ready' && v && <Choice key={`${chosenValue(v)}|${v.listing}|${v.voices.length}`} v={v} />}
        {said && <div class={said === 'saved' ? 'dc-note' : 'dc-note bad'} role={said === 'saved' ? 'status' : 'alert'}><span>{SAID[said]}</span></div>}
      </div>
    </section>
  );
}
