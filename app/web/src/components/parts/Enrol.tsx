// Enrolling the person's voice on a speaker, in the Your voice section: pick a speaker that can hear, say her wake word
// to it, and see what the server and her prints say. A speaker armed is waiting, never enrolled, until a print arrives.
import { useEffect } from 'preact/hooks';
import { type EnrolState, instruction, speakerName } from './enrolView.ts';
import type { PersonSource } from './sources';

const POLL_MS = 3000;

export function Picker({ source }: { source: PersonSource }) {
  const list = source.speakers.value;
  return (
    <div class="enrol-pick" role="group" aria-label="Pick a speaker to enrol on">
      {list === undefined && <p class="meta">Looking for speakers…</p>}
      {list === null && (
        <div class="person-card-unk" role="alert">
          <span class="unk">unknown</span>
          <span class="meta">Couldn't read the household's speakers just now.</span>
          <button class="btn sm" type="button" onClick={() => void source.pickSpeaker()}>Try again</button>
        </div>
      )}
      {list && !list.length && <p class="meta">No speaker has been set up to hear you yet.</p>}
      {list && list.map((d) => (
        <button class="btn sm enrol-speaker" type="button" key={d.id} onClick={() => void source.enrolOn(d)}>{speakerName(d)}</button>
      ))}
      <button class="btn sm ghost" type="button" onClick={source.leaveEnrolment}>Cancel</button>
    </div>
  );
}

function Status({ state, source }: { state: EnrolState; source: PersonSource }) {
  const done = () => <button class="btn sm ghost" type="button" onClick={source.leaveEnrolment}>Done</button>;
  switch (state.step) {
    case 'arming':
      return <p class="meta" role="status">Getting {speakerName(state.device)} ready…</p>;
    case 'armed':
      return (
        <p class="enrol-say" role="status">
          <b>{instruction(state)}</b>
          <span class="meta"> Listening until {new Date(state.until).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}. Nothing is saved until she has heard you.</span>
        </p>
      );
    case 'done':
      return <p class="enrol-say" role="status"><b>She has your voice from {speakerName(state.device)}.</b> {done()}</p>;
    case 'lapsed':
      return (
        <p class="enrol-say err" role="alert">
          <b>{state.heard ? `She heard you ${state.heard} of ${state.wakes} times, then it timed out.` : `She didn't hear you on ${speakerName(state.device)}.`}</b>
          <button class="btn sm" type="button" onClick={() => void source.enrolOn(state.device)}>Try again</button>
          {done()}
        </p>
      );
    case 'refused':
      return (
        <p class="enrol-say err" role="alert">
          <b>{state.why}</b>
          {state.device && <button class="btn sm" type="button" onClick={() => void source.enrolOn(state.device!)}>Try again</button>}
          {done()}
        </p>
      );
    default:
      return null;
  }
}

export function Enrol({ source }: { source: PersonSource }) {
  const state = source.enrolment.value;
  const armed = state.step === 'armed';
  useEffect(() => {
    if (!armed) return;
    const timer = setInterval(() => void source.watchEnrolment(), POLL_MS);
    return () => clearInterval(timer);
  }, [armed, source]);
  if (state.step === 'idle') {
    return <button class="btn sm" type="button" onClick={() => void source.pickSpeaker()}>Enrol on a speaker</button>;
  }
  if (state.step === 'picking') return <Picker source={source} />;
  return <div class="enrol-state"><Status state={state} source={source} /></div>;
}
