// A bench job's card, written by the job runner: who works on it, what state it is in, when it began and must end, the
// where it was handed off and why, the session a Claude Code job is running in, the pieces it made, and a Cancel while it is still going. A body that is not a job's is shown as the text it is.
import { useContext, useState } from 'preact/hooks';
import { cancelJob } from '../../../api/jobs';
import { moment } from '../../memory/facts';
import { showsSession, whereOf, type Handoff } from './jobWhere';
import { Photographed, Plan } from './plan';
import { JobSession } from './SessionView';
import { Foot, Status, type Tone } from './Status';

type Job = { job: number | null; worker: string; state: string; started: string | null; deadline: string | null; finished: string | null; outputs: number[]; files_refused: number; reason: string | null } & Handoff;

const STATES: Record<string, string> = { due: 'Waiting to start', waiting: 'Waiting for your machine', starting: 'Starting', running: 'Working', blocked: 'Waiting for you', done: 'Done', failed: 'Failed', timed_out: 'Ran out of time', cancelled: 'Cancelled' };
const WORKERS: Record<string, string> = { agent: 'Ashley’s worker', claude_code: 'Your Claude Code' };
const TONES: Record<string, Tone> = { due: 'off', waiting: 'wait', starting: 'on', running: 'on', blocked: 'wait', done: 'ok', failed: 'bad', timed_out: 'bad', cancelled: 'off' };
const ENDED = ['done', 'failed', 'timed_out', 'cancelled'];

function parsed(body: string): Job | null {
  try {
    const got: unknown = JSON.parse(body);
    return got && typeof got === 'object' && !Array.isArray(got) ? (got as Job) : null;
  } catch {
    return null;
  }
}

function Made({ ids }: { ids: number[] }) {
  const plan = useContext(Plan);
  if (!plan) return <p class="meta">Made {ids.length === 1 ? '1 piece' : `${ids.length} pieces`}</p>;
  const found = ids.map((id) => ({ id, piece: plan.find(id) }));
  const gone = found.filter((f) => !f.piece).length;
  return (
    <div class="job-made">
      <span class="meta">Made</span>
      <ul>
        {found.map(({ id, piece }) => piece && (
          <li key={id}>{piece.go ? <button class="linkish" type="button" onClick={piece.go}>{piece.title}</button> : piece.title}</li>
        ))}
        {gone > 0 && <li class="meta">{gone === 1 ? '1 piece that is' : `${gone} pieces that are`} not here any more</li>}
      </ul>
    </div>
  );
}

function Where({ job }: { job: Job }) {
  const got = whereOf(job);
  if (!got) return null;
  return (
    <dl class="job-where">
      {got.where && <><dt class="meta">Where</dt><dd>{got.where}</dd></>}
      {(got.rule || got.why) && <><dt class="meta">Why</dt><dd>{got.why && <span>{got.why}</span>}{got.rule && <span class="meta">{got.rule}</span>}</dd></>}
      <dt class="meta">Time</dt><dd>{got.time}</dd>
    </dl>
  );
}

export function JobView({ bench, body, closed }: { bench: number; body: string; closed: boolean }) {
  const job = parsed(body);
  const [busy, setBusy] = useState(false);
  const photographed = useContext(Photographed);
  if (!job) return <div class="pbody plain"><p>{body}</p></div>;
  const ended = ENDED.includes(job.state);
  const stop = () => {
    if (job.job === null) return;
    setBusy(true);
    void cancelJob(bench, job.job).finally(() => setBusy(false));
  };
  const status = (
    <Status tone={TONES[job.state] ?? 'unknown'} word={STATES[job.state] ?? job.state}>
      {WORKERS[job.worker] ?? job.worker}{job.started ? ` · began ${moment(job.started)}` : ''}{job.finished ? ` · ended ${moment(job.finished)}` : job.deadline ? ` · stops by ${moment(job.deadline)}` : ''}
    </Status>
  );
  const cancel = !ended && !closed && job.job !== null
    && <button class="btn sm" type="button" disabled={busy} onClick={stop}>{busy ? 'Cancelling…' : 'Cancel'}</button>;
  const session = showsSession(job, photographed)
    && <JobSession key={job.job} bench={bench} job={job.job} said={STATES[job.state]} />;
  const alone = !job.placed_by && !job.outputs.length && !job.files_refused;
  return (
    <div class="pbody pstack">
      {cancel && alone ? <Foot say={status}>{cancel}</Foot> : status}
      <Where job={job} />
      {session}
      {job.outputs.length > 0 && <Made ids={job.outputs} />}
      {job.files_refused > 0 && <p class="meta">{job.files_refused} returned {job.files_refused === 1 ? 'file was' : 'files were'} not taken</p>}
      {cancel && !alone && <Foot>{cancel}</Foot>}
    </div>
  );
}
