// What a person does with a result, under its body: run a code or model piece and read what the latest run gave;
// approve an automation's install or take it out; start or stop its shadow run. Each button sends one command to the
// chat's bench and reads the chat back; one that is refused says why. Which controls show is `controls.ts`.
import { signal } from '@preact/signals';
import { useState } from 'preact/hooks';
import { applyCommand, runPiece } from '../../api/benches';
import { ApiError } from '../../api/client';
import type { BenchPiece, CommandRefused, CommandRequest, PieceKind, PieceRun, RunOutput, ShadowState } from '../../api/types';
import { moment } from '../memory/facts';
import { rules, unreachable } from '../workshop/model/benches';
import { Foot, Status, type Tone } from '../workshop/pieces/Status';
import { whyNot } from '../workshop/pieces/why';
import { ended, installControls, installSays, proposalSays, runControls, type InstallControls, type RunControls } from './controls';

/** The pieces this page has asked to run and not yet heard back about, so a result shown twice is busy in both. */
const running = signal<ReadonlySet<number>>(new Set());

function mark(piece: number, on: boolean): void {
  const next = new Set(running.value);
  if (on) next.add(piece);
  else next.delete(piece);
  running.value = next;
}

/** A run is the one command here sent against a version of the piece, so it alone is refused as stale. */
const STALE_RUN = 'Nothing ran. This changed since it was shown here. Try again.';

/** Sends one command and reads the page back; why it did not go through, or null. */
async function attempt(reread: () => Promise<void>, call: () => Promise<object | CommandRefused>): Promise<string | null> {
  try {
    const got = await call();
    await reread();
    if (!('reason' in got)) return null;
    return got.reason === 'stale_base' ? STALE_RUN : whyNot(got.reason);
  } catch (error) {
    if (error instanceof ApiError && error.status === 410) return whyNot('closed');
    return whyNot(unreachable(error) ? 'unreachable' : 'failed');
  }
}

interface Send {
  busy: boolean;
  send: (command: CommandRequest) => void;
}

function Stream({ label, text }: { label: string; text: string }) {
  if (!text) return null;
  return (
    <div class="rc-stream">
      <span class="meta">{label}</span>
      <pre><code>{text}</code></pre>
    </div>
  );
}

function Files({ out }: { out: RunOutput }) {
  const names = Object.keys(out.files);
  if (!names.length && !out.files_left_out.length) return null;
  return (
    <details class="pfold rc-files">
      <summary class="meta">{names.length} {names.length === 1 ? 'file' : 'files'} left{out.files_left_out.length ? ` · ${out.files_left_out.length} not kept` : ''}</summary>
      {names.map((n) => <Stream key={n} label={n} text={out.files[n] || ' '} />)}
      {out.files_left_out.length > 0 && <p class="meta">Not kept: {out.files_left_out.join(', ')}</p>}
    </details>
  );
}

function toneOf(ok: boolean | null): Tone {
  return ok === null ? 'unknown' : ok ? 'ok' : 'bad';
}

function LastRun({ last, version }: { last: PieceRun; version: number }) {
  const out = last.run_output;
  const older = last.piece_version !== version ? ` · of version ${last.piece_version}` : '';
  if (!out) {
    return <Status tone="unknown" word="No result recorded">started {moment(last.started_at)}{older}</Status>;
  }
  const end = ended(out);
  return (
    <>
      <Status tone={toneOf(end.ok)} word={end.text}>
        {moment(last.finished_at ?? last.started_at)}{older}{out.output_cut && ' · output cut'}{!out.stdout && !out.stderr && ' · printed nothing'}
      </Status>
      <Stream label="Printed" text={out.stdout} />
      <Stream label="Errors" text={out.stderr} />
      <Files out={out} />
    </>
  );
}

function Runs({ piece, shown, run }: { piece: BenchPiece; shown: RunControls; run: (language: string) => void }) {
  const busy = running.value.has(piece.id);
  const buttons = shown.languages.map((l) => (
    <button key={l} class="btn sm" type="button" disabled={busy || !shown.runnable}
      title={shown.runnable ? `Run as ${l}` : 'Nothing here that can be run'} onClick={() => run(l)}>
      {busy ? 'Running…' : shown.languages.length > 1 ? `Run ${l}` : 'Run'}
    </button>
  ));
  const status = shown.last ? null : <Status tone="off" word="Not run yet" />;
  const oneRow = status !== null && buttons.length === 1;
  return (
    <section class="rc" aria-label={`Runs of ${piece.title}`} aria-busy={busy}>
      {shown.last ? <LastRun last={shown.last} version={piece.piece_version} /> : !oneRow && status}
      {buttons.length > 0 && <Foot say={oneRow && status}>{buttons}</Foot>}
    </section>
  );
}

function Firings({ run }: { run: ShadowState }) {
  return (
    <>
      {(['would', 'did'] as const).filter((kind) => kind === 'would' || run.replaces).map((kind) => {
        const times = run.firings.filter((f) => f.kind === kind);
        const kept = kind === 'would' ? run.would : run.did;
        return (
          <div class="auto-sec" key={kind}>
            <b>{kind === 'would' ? 'Would' : 'Did'}</b>
            {times.length ? (
              <ul aria-label={kind === 'would' ? 'When the piece would have fired' : 'When the automation it replaces fired'}>
                {times.map((f) => <li key={f.at}>{moment(f.at)}</li>)}
                {kept > times.length && <li class="meta">and {kept - times.length} earlier</li>}
              </ul>
            ) : (
              <span class="meta">{kind === 'would' ? 'It has not fired yet' : 'It has not been triggered yet'}</span>
            )}
          </div>
        );
      })}
    </>
  );
}

const ENDINGS = { done: 'Done', refused: 'Refused', failed: "Didn't work", none: 'No ending recorded' };

function Install({ piece, shown, closed, busy, send }: { piece: BenchPiece; shown: InstallControls; closed: boolean } & Send) {
  const { proposal, last, shadow, uninstall, stop } = shown;
  return (
    <section class="rc" aria-label={`Installing ${piece.title}`} aria-busy={busy}>
      {last && (
        <>
          <Status tone={last.install_ending ? toneOf(last.install_ending === 'done') : 'unknown'} word={ENDINGS[last.install_ending ?? 'none']}>
            {installSays(last)} · {moment(last.finished_at ?? last.started_at)}
          </Status>
          {last.install_note && <p class="meta">{last.install_note}</p>}
          {!last.install_ending && <p class="meta">Check it in Home Assistant: it may be partly changed.</p>}
        </>
      )}
      {shown.notInstalled && <Status tone="off" word="Not installed" />}
      {shadow && (
        <>
          <Status tone={shadow.ended_at ? 'off' : 'on'} word={shadow.ended_at ? 'Shadow run ended' : 'Shadow run'}>
            {shadow.ended_at ? moment(shadow.ended_at) : `ends ${moment(shadow.ends_at)}`} · piece version {shadow.piece_version}
          </Status>
          <Firings run={shadow} />
        </>
      )}
      {shown.unanswered.map((event) => (
        <Status key={event} tone="wait" word="No wake rule">It sends <b>{event}</b>, and no wake rule in an open project or chat answers it.</Status>
      ))}
      {proposal && <p class="rc-row"><span class="pill her-meta">Ashley proposes</span><span class="meta">{proposalSays(proposal)}</span></p>}
      {(proposal || uninstall !== null || stop !== null) && (
        <Foot>
          {stop !== null && <button class="btn sm" type="button" disabled={busy || closed} onClick={() => send({ type: 'undo', seq: stop })}>Stop shadow run</button>}
          {uninstall !== null && <button class="btn sm" type="button" disabled={busy || closed} onClick={() => send({ type: 'undo', seq: uninstall })}>Uninstall</button>}
          {proposal && (
            <button class="btn sm" type="button" disabled={busy} onClick={() => send({ type: 'install', piece_id: piece.id, proposal: proposal.seq })}>
              {busy ? 'Installing…' : proposal.shadow ? 'Start shadow run' : 'Approve install'}
            </button>
          )}
        </Foot>
      )}
    </section>
  );
}

interface Props {
  bench: number;
  piece: BenchPiece;
  kind: PieceKind | undefined;
  /** The bench is closed, so it takes no command. */
  closed: boolean;
  /** Reads the page these are on back. */
  reread: () => Promise<void>;
}

export function ResultControls({ bench: at, piece, kind, closed, reread }: Props) {
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState<string | null>(null);
  const runs = runControls(piece, kind, rules.value, closed);
  const install = installControls(piece, kind, closed);
  if (!runs && !install) return null;
  const run = async (language: string) => {
    setSaid(null);
    mark(piece.id, true);
    setSaid(await attempt(reread, () => runPiece(at, { piece_id: piece.id, base_version: piece.piece_version, run_language: language })));
    mark(piece.id, false);
  };
  const send = async (command: CommandRequest) => {
    setSaid(null);
    setBusy(true);
    setSaid(await attempt(reread, () => applyCommand(at, command)));
    setBusy(false);
  };
  return (
    <>
      {runs && <Runs piece={piece} shown={runs} run={(l) => void run(l)} />}
      {install && <Install piece={piece} shown={install} closed={closed} busy={busy} send={(c) => void send(c)} />}
      {said && <p class="pedit-err rc-said" role="alert">{said}</p>}
    </>
  );
}
