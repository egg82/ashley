// What needs the person: things waiting on them, a house that isn't answering, printer faults. A part that could not be
// read shows as unknown beside its name.
import { FIX_LABEL, attentionView } from './attentionView';
import type { AttentionSource, ControlState } from './sources';

const SHOWN: Record<ControlState, string> = { running: '…', done: 'Done', failed: "Didn't work", busy: 'Too many, wait' };

export function Attention({ source }: { source: AttentionSource }) {
  const read = source.attention.value;
  const view = attentionView(read);
  const states = source.fixStates?.value ?? {};
  return (
    <section class="k-attention" aria-label="Needs attention">
      <h2 class="label">Needs attention</h2>
      {read === undefined ? <span class="meta">Reading…</span> : (
        <ul class="k-attn">
          {view.needs.map((l) => (
            <li key={l.key} class="k-attn-needs">
              {l.text}
              {l.fix && source.fix && (
                <button type="button" class="btn sm k-attn-fix" disabled={states[l.fix.entity_id] === 'running'}
                  onClick={() => void source.fix?.(l.fix!)}>
                  {states[l.fix.entity_id] ? SHOWN[states[l.fix.entity_id]!] : FIX_LABEL[l.fix.action]}
                </button>
              )}
            </li>
          ))}
          {view.unknown.map((l) => <li key={l.key} class="k-attn-unk">{l.text} <span class="unk">unknown</span></li>)}
          {view.clear && <li class="k-attn-clear">Nothing needs you</li>}
        </ul>
      )}
    </section>
  );
}
