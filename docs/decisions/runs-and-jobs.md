# Code runs, bench jobs and errands

Work done outside her own turn: sandboxed script runs, bench jobs handed to workers, and errands she owes.

## She runs a script in a gVisor pod of its own

`run_code` runs a short script once, on-prem, and gives her what it printed; a bench's code piece runs the same way
("The workshop", a Run command). Each run is its own pod in namespace `ashley-sandbox` on whichever site she is answering from, under RuntimeClass `gvisor`
(gVisor's systrap platform, which needs no nested virtualisation, so virtual-machine nodes run it), and is
recorded in Postgres before and after (`ashley.runs`, "Code runs" in `systems.md`).

- **The pod can reach nothing and holds nothing.** The namespace denies all ingress and egress (no DNS either) and
  enforces Pod Security `restricted`; the pod mounts no token (`automountServiceAccountToken: false`, and the
  namespace's default ServiceAccount has none), uses no host namespace, gets no service links and no resolver, runs
  as nobody with no capabilities on a read-only root, with CPU and memory limits and two size-limited emptyDirs.
  Its image is pinned by digest in `app/ashley/runs/runs.json` (`python:3.13.18-alpine3.24`, the official image,
  standard library only) unless `PYTHON_IMAGE` gives the science image (`deploy/python-run/`: the same Alpine with numpy,
  scipy, sympy and trimesh at exact versions, from wheels), which replaces it under the same limits; unset, Python
  runs in the stock image. A separate slim image rather than the CAD image's contents: build123d adds about 1 GB the
  script runs do not use, and a library a run needs is a line in that Containerfile.
- **Seconds, not minutes.** The script is stopped after `script_timeout_s` (30 s) by the runner in the pod, which
  keeps what it printed; `activeDeadlineSeconds` (60 s, starting the pod included) is the hard stop. A pod that never
  starts in that time is `unavailable` and nothing ran. Each pod requests 500m CPU and 1 GiB and may use one CPU, the
  namespace's per-container maximum, and the quota admits four runs at once. The science image needs that size:
  importing numpy, `scipy.optimize`, sympy and trimesh took 11.3 s at half a CPU under gVisor and 5.7 s at one, with
  193 MiB resident before any work.
- **The job goes in through the pod spec, the output comes out through the log.** The script, input and files are
  environment variables, one per value (Linux caps one at 128 KiB); the runner prints one marked JSON line, which
  is re-checked and cut to the limits, since the script can print that line too. The app needs only to create, read,
  log and delete pods in that one namespace (and attach, for binary inputs, below). Rejected: a ConfigMap or Secret per run, another object to grant and
  clean up. Rejected: `exec` or attach to stream output, a wider grant and a connection held for the run.
- **A job's binary inputs are pushed into the pod's init container, which has no network either.** A job carries
  references to objects in the store (`InputFile`). The app waits for the pod's init container (`runs/unpack.py` on the
  language's own image, standard library, `stdin` and `stdinOnce`) to be running, then attaches to its standard input
  through the Kubernetes API (`pods/attach` over a WebSocket, `KubeApi.attach_stdin`) and streams one tar, a file at a
  time from the store (`runs/inputs.py`), within the pod's deadline. The init container extracts only the names the pod
  spec lists, each a plain file of exactly its size and sha256 (anything else fails the pod, reported `failed`: the
  script did not run) into an emptyDir of the profile's `input_bytes`, which the run container mounts read-only at
  `inputs/`. A failed attach, or an input the store no longer holds intact, is also `failed`. No pod is given a route,
  a link or a credential; the app needs `pods/attach` (create, get) in the sandbox namespace besides its pod rights.
  Podman reads the same references from the store and mounts them. The attach needs a server that closes stdin on
  request (`v5.channel.k8s.io`) or, on `v4`, treats the close as the end. Rejected: signed links the init container
  fetches (a NetworkPolicy opening the app's port to the pod, and the run container shares a pod's network). Rejected:
  relabelling the pod once the fetch ends, which waits on label propagation. Rejected: the bytes in the pod spec (a
  768 KiB ceiling).
- **What a read left out reaches her code as a kept file, named by a handle.** A read that shortens its answer can
  store its whole records, so `run_code` takes them as inputs. `run_code`'s optional `inputs` (at most `max_inputs`,
  `app/ashley/tools/run_inputs.json`) are the handles a read gave in its answer's `kept` (`ashley.tools.kept`, "A read
  that shortens its answer keeps the whole of it for her code" in `bench-files.md`); each is checked (signature,
  household, not expired, still in the store) and becomes an `InputFile` with `kept` set, so `runs/inputs.py` reads it
  from the kept prefix instead of the bench's, and the script finds it read-only at `inputs/<n>.jsonl`, n its place in
  the list from 1. The result names the paths. The files together must fit the Python profile's `input_bytes`, which
  Python's profile carries for this. One bad handle (forged, another household's, expired, gone, store unreachable) or
  too many bytes is an error that names the input, and nothing runs, so a run never starts on part of the data. A run
  given a file whose records can carry outside text is outside words (`ToolResult.outside`), and the turn is tainted
  like any read of them.
- **A language is a profile of the one Sandbox.** Every language, Python included, is a `Profile` under `runs.json`'s
  `languages` with its own timeout, deadline, CPU, memory, working-directory size, log size, `artifact_bytes` (the
  binary output it carries back) and `input_bytes` (the binary input it is given, 16 MiB for both Python and build123d; Python carries no artifacts), read the same way by every caller (`RunsConfig.profile`); only
  Python's carries its `image` in the file, since another language's is given at start. The top level keeps what a
  run shares whatever its language: namespace, RuntimeClass, the chars limits and file count (one reply shape) and
  the poll. Rejected: python as the top-level fields beside a `languages` map, two shapes for one idea.
  `build123d` is 60 s (`activeDeadlineSeconds` 240, which counts a node's first pull of the image: up to 75 s
  measured, and at 120 a sound script was stopped for it), 1 CPU, 1 Gi, in the CAD image
  (`deploy/cad/`) the app is given as `CAD_IMAGE`, pinned by digest. The pod is otherwise the code run's: no network, no
  token, read-only root, gVisor, deleted however it ends. A profile without an image is not offered, so with `CAD_IMAGE`
  unset the Sandbox runs Python only and a `build123d` Run is refused as a language it does not run; it never falls back
  to the Python image. Loose `run_code` stays Python (`tools.run_code.LOOSE`); `code_runs.language` allows both.
  `circuit` is the same shape (120 s, since a four-part board with its checks takes 62 s under gVisor against 8 s
  outside it, and 240 s; 1 CPU, 1 Gi) in the circuit image (`deploy/circuit/`), given as
  `CIRCUIT_IMAGE`; its log is 8 MiB and it carries back 8 MiB of the files its `artifact_suffixes` name. Its memory was measured: KiCad's rules check over a schematic
  whose project names only the libraries it uses stays near 300 MiB, where the stock table of every library takes it
  past 1 GiB.
  Rejected: a pod kind of its own, as media has, since the job is a script with no network.
- **The pod is always deleted**, however the run ends; one left by an app pod that stopped mid-run is deleted by a
  later run once older than twice the longest deadline of any language.
- **A run is a change.** Its tool reads nothing (`ToolSpec.reads` false), so the turn's checkpoint marks it started
  before it runs, and a resumed turn never runs it again; she is told it may or may not have run. Its record is
  written first, and nothing runs unless that write succeeded. One runner, `ashley.runs.once.run_once`, does that for
  every caller.
- **A run is asked for by a turn, a bench command, or both** (`code_runs` holds the conversation, turn and call, and
  the bench, command `seq`, piece and version): her `run_code` has a turn, a person's press of Run on a bench has
  only the bench, her `bench_run` has both.
- **Later turns carry a run in a compact form.** A turn stores only its text, so a run's script and output would
  be gone by the next message; her carried answer is followed by a block of each run its question asked for (language,
  how it ended, the script, stdout and stderr, the names of the files it made, never their contents), between
  `[code run: ...]` and `[end code run]` markers so it is not read as her words. The runs sit under the same answer the
  page shows them under (`ashley.conversations.answers.answer_of`), read with one `Runs.of_turns` per reply for the
  person turns carried, so only turns the hearer may hear bring any; a bench command's runs are its piece's and never
  come. The budgets (`carried_runs`, `run_script_chars`, `run_output_chars`) are per kind in `turns.json`, the script
  cut from its end and each stream from its start, since the end of a stream is where the error is. Unreadable runs
  are logged (`respond.runs_unavailable`) and the reply goes on without them. Rejected: replaying the tool
  call and its result, which a turn does not store. Rejected: stdin and file contents, which cost more than they
  help; she can run it again.
- **The app reaches the API with a token it reads from a file on every call**, a projected ServiceAccount token
  (`SANDBOX_TOKEN_FILE`, with `SANDBOX_CA_FILE`), since the app pod mounts no token by default. Unset, the Sandbox is
  its Null Object, which runs no language, and `run_code` is not offered.
- Rejected: each provider's own code tool. They differ (Anthropic keeps a container 30 days, OpenAI's dies after 20
  idle minutes, Gemini's runs only Python for 30 s), and a fallback mid-turn lands in another sandbox without the
  earlier files.
- Rejected: hosted sandboxes (E2B, a Firecracker microVM per sandbox, was the best of them), since the household's
  data would leave the house; and Kata, which needs nested virtualisation.

## She hands a bench job to workers and stays with the person

A job that takes many runs or a long loop is not done in her own turn. She hands it to a worker with `bench_hand_off`,
names the pieces it needs, says it is underway, and goes on talking. A worker's result reaches her as a short summary and
the pieces it made, never its transcript ("A call carries only what this reply needs").
- One call hands off one to three jobs (`max_group`), a group. Each is a worker, a title, a brief and the pieces it is given;
  all are checked before any is recorded, so one that is not startable fails the call with its reason and records
  nothing. Past a worker's `max_running` for the person the call is `too_many`.
- Two workers, chosen by a field she sets: `agent`, a sub-agent of hers with the job's bench tools (`look_up`'s
  pattern, its own task `bench_job`), and `claude_code`, a session on the person's herdr bridge that gets the named
  pieces as files in `in/` and returns `out/` as file pieces. `claude_code` needs the person's own bridge connection and
  a bridge that reports the `files` capability. A bench turn makes at most `max_runs_per_turn` runs of its own, counted from
  the runs recorded against the turn so a resume counts the same; past that, the run is refused `hand_off`.
- **A Claude Code job goes to the machine whose report fits it.** She states what it needs in fields, never in the brief:
  `needs` (tools on `PATH`, instruments by USB id, a GPU, memory), matched against each of the person's machines' live
  reports (`ashley.herdr.fit`), or `machine`, one of their labels. Among machines that fit, a free one goes first, then
  the one the call has given fewest jobs, so independent jobs of one call spread across machines, then the first made.
  A job naming neither runs on the first made, as before. The choice is kept on the row (`bench_jobs.machine_id`), so a
  retake on either site reaches the same machine, and a removed machine ends its job `not_connected` rather than moving
  it. A machine whose bridge cannot report (older than 0.5.0, or not answering) is unknown, never a machine that has
  nothing: no fit and some unknown is `machine_unknown`, and she may name that machine to send the job anyway; a named
  machine is refused only when its report shows a need missing (`machine_lacks`). An `agent` job takes neither field:
  the in-cluster run is the default for anything that fits it. What a session runs on that machine runs under the
  session's own permission mode, not her sandbox.
- Only the pieces she names go to a worker. A worker adds pieces and changes only its own (`not_yours` otherwise), so
  jobs running in parallel cannot contradict each other or her. She reconciles their results.
- **An agent job's worker looks at the image pieces it holds** (`bench_look`, `ashley.tools.bench_job_look`): the
  picture's own bytes, never the bench's page drawn, which would show pieces it was not given. Looks are rows against the
  job (`bench_job_looks`), so its cap (`max_looks`, over all its attempts) is counted the same on either site and no
  person turn's `max_looks_per_turn` moves. Rejected: rows in `bench_looks`, which is keyed by the turn and would count
  against hers and show as her own look.
- A job is a row in `bench_jobs` run by the `bench_jobs` singleton under a lease. An agent job whose pod
  dies is retaken from its brief and its own pieces: the bench is the checkpoint, and retaking is safe because nothing it
  can change lies outside them. A Claude Code job is stepped through `starting` (session started, files uploaded,
  prompted) to `running`, and survives a pod the same way: the session is reused and prompted again only when its
  state-change count has not moved. Deadlines and the group timeout are data (`jobs.json`).
- **A Claude Code job is finished when `out/RESULT.md` exists, not when its session goes quiet.** A worker may start
  long background work, end its turn and go `idle` while it runs, so `idle` or `done` without `RESULT.md` keeps the job
  `running` and its session open. A session that stays idle for `idle_nudge_s` without one is prompted once ("wait for
  the background work, then write it"); `idle_since` and `nudged_at` on the job row make that once across pods and
  sites. With `RESULT.md` present and the session stopped, the job is collected `done`. The deadline still collects
  whatever `out/` holds and ends `timed_out`, reason `deadline` with a result and `no_result` without, which her
  watch note turns into "stopped before writing its result; its work may be in its folder", not "empty". The worker's
  footer states the contract (finished only when `RESULT.md` is written; keep the work inside the job folder), and her
  hand-off guidance tells her to write briefs that stay inside it. A tick costs nothing extra while the session works
  and one `outputs` listing while it is idle or done.
- **A Claude Code job waits for a machine that is not answering.** A bridge that cannot be reached (`herdr_unavailable`:
  down, no TLS, or herdr stopped behind it) does not fail the hand-off or the start: the job is recorded `waiting`, with
  its deadline counted from the hand-off, and its card says so. The runner steps it each tick; when the bridge answers
  `sessions` it goes back to `due` and is started as any job. A job that never gets an answer ends `failed`, reason
  `herdr_unavailable`, at its deadline. A start that meets an unreachable bridge, after a reboot say, goes to `waiting` the
  same way. Her result says `waiting`, so she tells the person, and the group's watch wakes her when a waiting job starts
  or gives up. Any other refusal (`bad_token`, `wrong_person`, `pin_mismatch`) says the connection itself is wrong and
  waiting would not mend it, so it still fails at once (`bridge_refused`).
- **A Claude Code job's session is closed once the job has ended**, which is after its `out/` is collected, whatever the ending
  (`done`, `failed`, `timed_out`, `cancelled`). The runner keeps asking the bridge to close it until the bridge answers or
  refuses the connection for good, and records that it did (`closed_at`). The bridge keeps the newest
  twenty job folders (`keep_job_dirs`, a bridge setting) and removes older ones when a new job starts, never one a live
  session runs in; the files that matter were already taken into pieces. Rejected: leaving a finished session open for the
  person to step into, which left `done` tabs piling up in herdr; a person who wants to continue one prompts a new session.
- Its state is a `job` piece, a kind only the jobs' runner writes (`by_code`; any other author's Add or Edit is `bad_body`),
  so it is on Live and in the log. The person cancels from its card, her tool cancels it, and removing the piece
  cancels it.
- **A job keeps where it runs and why** (`bench_jobs.placed_by`, `handoff_why`, `estimate_minutes`, `machine_label`), so
  the choice can be judged later. There are two whys: the rule code placed it by (`named`, `free_fit`, `busy_fit`,
  `fit_busy_unknown`, `first_made`, `sandbox`), and her own line, data that code never reads and no log carries. Slow is
  a number she gives: the hand-off's result says `slow` when her `estimate_minutes` reaches `slow_min` (`jobs.json`), or
  the machine is busy or not answering, and `unknown` when she gave no estimate or the machine could not say, so she
  tells the person in the same reply. Rejected: reading her brief or reason for words that sound long.
- Its finish is one `bench_job` watch per group. It wakes her once, when the last job of the group ends, with every
  job's title, state, reason, summary and output pieces in one note; a job finishing first changes only its own piece. A
  Claude Code job that is blocked on a dialog wakes her at once, because only the person can unblock it. A group still
  unsettled at `group_timeout_min` has its unfinished jobs ended `timed_out`, and then wakes once. The result is outside
  text: the woken turn is tainted `watch`.
- `BenchJobs` lives in `errands` as its second job type; `tools` and `watches` call it, and `unfinished_of` reads a person's jobs that are not final.
- A bench turn that offers `bench_hand_off` and runs past `hand_off_after_s` or `hand_off_after_rounds` (`turns.json`) is
  told once, as an act note, that handing the work off is the way; the tool choice stays `auto`. A step on such a turn
  cut off at the token limit is asked again with the `too_big_hand_off` note instead of `too_big`, chosen by the tool
  being offered; a turn that has had that re-ask is not told the long-turn note too.
- Who may start one: a bench's talk where the reply reaches the speaker alone and nobody woke the turn, so a woken turn
  cannot chain jobs.
- Rejected: parallel turns on a bench, which contradicted each other. Checkpointing the worker's loop, whose tool results
  go stale and whose continuation is one provider's. Bench files pasted into the prompt. Reading the whole session cwd back
  (`out/` only). Choosing the worker from her words. A prompt nudge to hand off, since a stateless call keeps no rate.
  Rows in `errands`, which are one per turn and keyed by a source. A worker writing into her pieces.

## What she could not do for want of a source, she does once it answers, and says so next time

If she is asked to put something on the shopping list while Home Assistant is unreachable, she says she can't and
records that she owes it: an errand is an ask she could not carry out because one tool source was out of reach. A
singleton does it once that source answers, and its outcome is told to the asker in the next reply of hers that may
carry it.

- Fits into: Channels (`docs/systems.md`), which owes and tells errands; Errands is not a system of its own. Nothing
  there holds things to *do* later: the outbox holds things to *say* and deletes them as it takes them, and Memory
  holds what is true. The run reuses the turn loop's orchestrator (`ashley.channels.tool_loop.answer` over
  `ashley.inference.inference.Inference.step`), and the job is a singleton under `ashley.referee.lease.Lease` like the
  memory write job. Bench jobs, above, share the package and have their own system row.

**She records what she owes from a field.** `Reply` gains `owed` (`ashley.inference.reply.Reply.owed`): the
key of the source she needed (`house`, `search`) when she could not do what was asked because that source is out of
reach and doing it later is still what they want. Adding to a list or setting a reminder qualifies; "turn the light
on" does not. It is null otherwise, a bare statement included. Code keeps it only when the speaker is known (otherwise
there is no one to tell) and the key is in that turn's `ashley.tools.tools.Catalogue.unreachable`; anything else is
dropped and counted in `respond.done` as `owed_dropped`. Nor is an errand kept when the turn already ran a change
(`Steps.changed`: a call whose spec does not `read` began), since the job re-runs the whole ask and would do that part twice. When no source answered at all, the catalogue is absent, the
prompt names no source, and nothing is owed. A kept field stores one errand through the store below, keyed by the
person turn, so a turn owes at most once. It is stored before her answer is, so the answer brings the errand up beside
her words (`receipts.Shown` kind `errand`, `outside-words.md`); a retried turn finds the same errand.

**The store** is a service behind the locator, `ashley.errands.errands.Errands`, with a Postgres implementation
`ashley.errands.postgres.PostgresErrands` and a Null Object that raises `ErrandsUnavailable`:

| Method | Contract |
|---|---|
| `owe(household_id, asker_id, conversation_id, turn_id, source) -> int` | Stores a `due` errand; the same turn again returns the existing id. |
| `claim(answering, max_age_s) -> Errand \| None` | In one transaction, takes the oldest `due` errand whose source is in `answering` and is younger than `max_age_s`, `FOR UPDATE SKIP LOCKED`, and sets it `running` with `attempts + 1` and `claimed_at`; None when there is none. Two jobs racing the lease cannot both take one. |
| `due_sources(max_age_s) -> frozenset[str]` | The distinct sources of `due` errands younger than `max_age_s`: what a `claim` could take. |
| `release(errand_id, attempt, max_attempts) -> State` | A run that could not finish goes back to `due`, or to `given_up` with reason `attempts` once `attempt` reaches `max_attempts`. Changes nothing unless the row is still `running` at that attempt. |
| `finish(errand_id, attempt, result)` | Sets it `done` with its `result`, in one transaction, under the same condition. |
| `give_up(errand_id, attempt, reason)` | Sets it `given_up` with `reason` (`refused`), under the same condition. |
| `sweep(claim_s, max_age_s) -> Counts` | `running` errands claimed more than `claim_s` ago become `given_up`, reason `interrupted`; `due` ones older than `max_age_s` become `given_up`, reason `expired`. |
| `untold(hearer, limit) -> tuple[Done, ...]` | The hearer's `done` errands not yet told that `MAY_HEAR` lets them hear, oldest first. |
| `told(errand_ids, conversation_id)` | Sets `told_at` on each, and the conversation it was told in, once. |
| `held(asker_id, limit) -> tuple[Held, ...]` | The asker's errands that are `due`, `running`, or `done` and not yet told, newest first; a held answer is left out. |

**The job** is `ashley.channels.errand.job.ErrandJob`, a singleton under `Lease` named `errands`, started in
`ashley.wiring_singletons.singletons` beside the write job. Each tick (`tick_s`) it calls `sweep`. When anything is due, it reads
`Tools.catalogue()`; a source answers when the catalogue came back and its key is not in `unreachable`. It then claims
and runs up to `batch` errands:

1. The messages are the errand's conversation through its person turn, the last `context_turns` of them, rendered as the
   turn loop renders turns. The system prompt is the persona's errand section plus the catalogue's `# Tools`. The
   errand section says who asked, that they asked while the source was out of reach and it answers now, to do it with
   the tools, and that `text` is one sentence of what she did, to tell them later.
2. `tool_loop.answer` runs under a new task, `errand` (`ashley.inference.model.Task`, its routes in `app/ashley/inference/routes.json`, and
   the spend ledger's check widened), with its own limits from the data file and no hold. Its tools are behind
   `Outside` as a turn no person's message started, for the asker: each change is recorded in `outside_actions` under
   the person turn that asked, with the cause `errand` (the errand's id), which the errand's card lists with Undo, and
   the asker's own setting holds a change as in any such turn. Nothing waits for a yes, since the run reaches no one
   now: a held change is refused, and once a read carries outside words every change is refused, whatever its tier.
3. A reply with `owed` set (the source went again), or Inference unavailable, means `release`, and the tick claims
   nothing more from that source; Inference unavailable
   also ends the tick. A refusal means `give_up`. Otherwise the outcome is stored as a fact (below), then `finish`.

**The outcome stays on the errand.** `finish` stores the run's `Reply.text` as the errand's `result` in the same
transaction that sets it `done`, so a crash leaves either both or neither, and the next sweep calls a half-run errand
`interrupted`. The result is as heard as the ask was: the errand keeps the person turn's `visibility`, with the asker
as its owner, `shared` when the household could hear the ask and `private` when only the asker could.

**Code chooses what she tells, not the model.** `ashley.errands.errands.Errands.untold` returns the asker's
`done` errands not yet told, filtered by `ashley.hearing.MAY_HEAR` for the reply's hearer (the asker as owner), oldest
first, at most `tell_max`. `respond` reads it for a known speaker beside recall, and the prompt carries each as a
`# While they were away` line: you did this, say so briefly. Once her turn is stored (the answer's, for a held reply),
`ashley.errands.errands.Errands.told` sets those errands' `told_at` and `told_conversation_id`, in one statement. A
failure there is logged
`respond.told_unrecorded` and costs only saying it again. An unknown speaker carries none, and a private result waits
for a channel only its owner hears. Raising it unprompted is Initiative's job, through the outbox.

**The errand's card says where she told it** (`ErrandCard.told_in`), to the asker alone, as the card is theirs. It is
the conversation's channel and place, with a link when the conversation is in a chat of theirs that is not deleted. An
errand told before this was stored, or whose conversation is deleted (the key is set to NULL, so the errand and
`told_at` stay), says when and no place. The place is never worked out after the fact.

**An answer that outlived the outbox is held the same way.** A held answer ("let me check", then the answer) is queued
with the person turn it answers (`outbox.answers`). When `PostgresOutbox.take` removes one older than `stale_s` it
inserts, in the same transaction, a `done` errand for that turn (`ashley.errands.postgres.HOLD`: source `outbox`, the
answer as `result`, the ask's visibility, the ask's speaker as asker), so the asker's next reply tells it through
`untold` and `told` and no second path exists. Nothing is held when the turn has no known speaker or an errand already
exists for it; the outbox logs `outbox.stale_dropped` with `held` 1 or 0.

**The board's read model is `GET /api/work`**, one list in which each item says where it belongs (`WorkItem.lane`):
`waiting` (a proposal, a bench or check that needs the person), `doing` (errands in her hands, standing errands, benches
at work, live watches), `done_untold` (`Errands.held`'s `done` ones), `would_like` (a proposal whose stored `unasked`
is true; "Her proposals are one store" in `decisions/senses.md`) and `on_her_own`, every change she made for the person that no one asked for in that turn (kind
`action`, carrying its cause and undo; `decisions.md`, "What she did on her own is one record"). A lane follows the
item's `state`, except an action's, which is always `on_her_own`, and an unasked proposal's. Proposals, watches and actions come from
`Proposals.of`, `Watches.live` and `OutsideRecord.of_person` (`ashley.channels.board`, mapped by
`ashley.api.work_pending`), each system's own read; the board holds no table of its own. `kept_quiet` is one summary item
per person (kind and lane `kept_quiet`), from `OutsideRecord.quiet_of_person`: a title written by code from the count, `at`
the newest entry's, and `kept_quiet` with the `count` within the 7-day keep and the newest three entries (`why` code, `at`,
`cause`), never one item per entry (`decisions/senses.md`, Initiative). Where she told an errand's
result is not recorded: `held` returns only errands not yet told, so a `told_where` would be empty on every item the
list shows, and it waits for a list of what was told.

**Memory and Errands work together without sharing a table.** Memory holds what stays true; an errand holds what she
owed and how it went. Her turn telling the result is an ordinary turn, so anything lasting in it reaches Memory
through the write job.

**Settings are data**, `app/ashley/errands/errands.json`: `tick_s`, `batch`, `max_attempts`, `max_age_s`,
`claim_s`, `context_turns`, `max_tool_rounds`, `max_tool_result_chars`, `tell_max`.

**The tables:**

- `errands`: id, `household_id`, `asker_id`, `conversation_id`, `turn_id` (unique; foreign keys to people and to
  `turns (id, conversation_id)`, each with the household), `source`, `state` (`due`, `running`, `done`, `given_up`),
  `attempts`, `reason` (`attempts`, `expired`, `interrupted`, `refused`; set only when given up), `created_at`,
  `claimed_at` and `finished_at`, `result` (text, set only when `done`), `visibility` (`shared`, `private`) and
  `told_at`, with an index on `created_at` where `due` and one on `(household_id, asker_id)` where `done` and not told.
- `inference_calls`' task check gains `errand`.

**Logs:** `errands.tick` (swept, claimed, done, released, given_up, duration_ms); per errand, `errands.done`,
`errands.released` and `errands.given_up` with the errand id, attempt, reason, tool calls and duration_ms;
`respond.done` gains `owed` (the source key, or none) and `told` (the errand ids). Never the ask's text or the outcome's.

**Measured by an eval**, `python -m ashley.evals` over cases in data: an ask while its source is down sets `owed` to that
source; the same ask while it answers, a bare statement, and an ask that only makes sense now all leave it null.

- **Rejected: retaking an interrupted errand.** A run cut off mid-tool-call (by a failover, or by a deploy, which also
  moves the lease) may already have acted. A toggle done twice undoes itself, and a list gets two of everything. A gap
  is the lesser harm, as with the outbox, and runs last seconds, so it is rare. An open-ended errand continues after
  a failover (below); this one-shot ask has no plan to continue from.
- **Rejected: noticing the owed ask from her words** ("I can't reach the house"). Behaviour keys on fields.
- **Rejected: the result as a fact of the asker's with a `told` field.** Memory holds what stays true, and "I put
  milk on the list" is an event, not a truth; it would sit on the person card beside lasting facts. What lasts
  reaches Memory through the turn she tells it in.
- **Rejected: letting the prompt pick the moment** ("mention it when convenient"). A stateless call keeps no rate, so
  code carries every untold result up to the cap, and the model only says it.
- **Rejected: resuming the original loop** from a stored `Held`'s entries. They carry tool results gone stale by the
  time the source returns, and one provider's continuation data; the ask is re-run from the turns instead.
- **Rejected: waiting on HA's own reconnect** (Senses) rather than reading the catalogue each tick. The catalogue is
  the one answer to "does this source answer" for every source, and a tick costs one catalogue read, only when
  anything is due.

**An open-ended errand is a reminder that sets its own next check.** "See what you can do to help me wake up" is
carried out over time: she looks, tries something, and looks again until it is done or its time is up. Each look is a
**check**, one occurrence of a reminder (`ashley.senses.wakes.Reminder`) whose `ends_at` makes it an errand. Fits into:
Senses, the `wakes` queue ("Reminders are wakes she sets for herself": there is no second scheduler). A check is
already what a reminder that names its tools does: a turn at a time, taken up by the `wakes` singleton under `Lease`,
its wake id the turn's `source`, its tools agreed through `Proposals`. What an errand adds is that the turn, not a
`Repeat`, says when the next one falls, and that a plan is carried from one check to the next.

- **She sets the next check with a tool, by field.** A check's turn is offered `check_again` (`minutes`, at least
  `min_gap_minutes`, and `plan`, what she has done and seen, up to 500 characters), from
  `ashley.tools.errand_step`, beside its tools as narrowed and never narrowed itself (`Inbound.errand`). It calls
  `ashley.senses.wakes.Wakes.follow_up`, which stores the next occurrence at once, carrying the ask, tools, route,
  end and the new `plan`, keyed by the occurrence it follows (`follows`, unique): calling it again moves that next
  check instead of adding one. So the next check exists from the moment she decides it, whichever pod finishes the
  turn: a check whose runner was killed is handed in again, settled by the next sweep while its work is the
  resumer's, and the resumed turn still stores its next check on the settled occurrence. A cancelled occurrence, a
  next check that has fired, and a time past `ends_at` are refused, and she is told it has ended.
- **It always ends.** Not calling `check_again` ends the errand with that check, and no check falls after `ends_at`,
  which `remind` sets from `errand_hours` (at most `max_hours` after its first check, `app/ashley/tools/errand.json`).
  An errand never repeats by rule.
- **A check speaks only when there is something to tell.** Its turn is not `promised`: Initiative decides from her
  `says`, so a check with nothing new stays quiet (the push records `kept_quiet`), and the one where it is done, or
  cannot be, goes out by its route like any reminder.
- **The check reads the ask, its plan and its end.** The stored message is the ask, what she noted at the check before
  (`Reminder.plan`, "first check" when none) and the errand's end in the household's zone; never a model's earlier
  tool results, which are stale by the next check. An errand is listed and cancelled as a reminder is, with its end
  shown (`errand_until`), on the board as one row however many of its checks are listed (the newest, standing in at the most
  urgent state among them) and offering Cancel on that live check.
- **The tables:** `wakes` gains `ends_at`, `plan` (1 to 500 characters) and `follows` (references `wakes`, set null
  when that occurrence is pruned, unique where set). A check requires every one of them null, or `ends_at` set on a
  `time` reminder with no repeat. It also gains `first_check`, the id of the occurrence the errand began with (a plain
  integer, not a key, so pruning an old check does not erase the errand), set to its own id when a reminder is stored
  and copied by `follow_up` and by a standing errand's next round. It is the errand's identity: the board lists one row
  per `first_check` (`errand_id`), the live check's id being what cancels it, and an action's cause names the errand by it.
- **An errand's card is one more read of those records.** `GET /api/work/errands/{kind}/{id}` (`errand`, by the errand's
  id; `open_errand`, by its `first_check`) returns the person's words, her own wording of the ask, its end, each check
  still stored (what she noted at it, held on the next check's `plan`; the changes its turn made, from `outside_actions`
  by the check's cause, with Undo as that record says; what her answer to it cited, `Turn.shown`), the proposals made in
  those turns that wait for a yes, and whether it was told. A pruned first check sets `earlier_pruned`, so the card
  says earlier checks are not kept rather than showing nothing. Only the asker reads it: another person's, an unknown id
  and a standing errand are the same 404, and the words are shown only when that turn is kept and they may hear it. On
  the web it is the `errand` part: an errand's board row opens it (under the row on the Desk, over the list on the
  Pocket), it reads again whenever the board's list does, and a kiosk layout naming it is refused like any person kind.
  The turn that starts an errand brings it up under her line, folding to a chip once the talk moves on.
- **What she assumed is a field, confirmed by the errand's person.** `remind` with `errand_hours` takes `assumed`, up
  to three vague parts of the ask, each as the person said it and as she took it (`said`, `taken_as`). She goes ahead
  on her reading, and the card shows it hatched as unconfirmed under what she understood. `wakes.assumed` holds it,
  stored with the first check and copied by `follow_up`, as the brief is; anything that is not an open-ended errand
  refuses it. `POST /api/work/errands/open_errand/{id}/confirm` sets `assumed_confirmed_at` on every stored check of
  the errand (a later check copies it) and answers with the card; only the person it is for can, and an errand that
  assumed nothing is `nothing_assumed`. To correct her, the person tells her, and she changes the errand with
  `change_reminder`, which takes `assumed` too: the change sets the live check's reading to what she gives (none when
  she gives none) and clears its confirmation when the reading changed, and the next check copies it. The card shows
  the newest check's reading and wording, so it never shows one she has abandoned, and confirming confirms that
  reading. The hatching comes only from these fields: nothing reads her brief or plan to decide it.
  Measured by `app/tests/test_errand_assumed.py`, `app/tests/test_errand_assumed_route.py` and
  `app/tests/test_errand_assumed_change.py`.
- **Logs:** `tools.call` for `check_again` with its outcome and the next check's wake id; `wakes.settled` per check.
  Never the ask or the plan.
- **Measured by** `app/tests/test_errand_store.py` (the store's contract) and
  `app/tests/errand_checks/test_errand_checks_run.py`: a check sets the next with its plan and the next sees it, one
  that sets none ends it, one past the end is refused, a check killed on one pod is finished on another that still
  sets the next, and of two sites under `PostgresLease` only the holder runs checks, the next taken by whichever
  holds the lease then.
- **An automation she writes on a check waits for the person's yes.** A check may find that an automation, script or helper
  would do the job better than looking again. It writes it with `house_change`, which on a check is
  `ashley.tools.errand_house.ErrandHouseTools`: a config write is tier `asks`, so `Outside` holds it by its one hold path
  whatever the approvals or taint, with the whole config shown, and it reaches the house only from the person's own turn,
  a tap or a yes in words. A check whose tools don't name `house_change` is offered it for that alone, beside its
  narrowed tools, unless it is a look (`next_reply`) or its reply may reach others. Fits into: the proposals store and
  `house_change`; no second store and no second installer.
- **The next check is told the answer, and an errand asks once.** `wakes.asked` keeps the held proposal's id, its tools
  and the answer (`ashley.senses.asked`), written in the transactions that store and take the proposal, never its text.
  The check's note says yes, no or no answer recorded. After a no, or with no answer, a later check is refused another
  house change it would have to ask for; after a yes it may ask for the next. A proposal another turn's held call replaced, or one a release
  before `wakes.asked` took, reads as no answer. Measured by `app/tests/errand_checks/test_errand_house.py`.
- **Rejected: `bench_propose_install` from a check**, which needs a bench and a piece the errand has not got; **and keeping
  answered rows in `proposals`**, which the release before would read as still waiting and carry out again.
- **Rejected: a store of its own** (a plan table with due times and its own leased job). It would be a second
  scheduler beside the `wakes` queue, copying its claim, resume-by-`source`, refire and delivery, and a second list
  for the person beside their reminders.
- **Rejected: a Watch.** A watch's check has no model in it by design ("Watches wake her when what a read returns
  changes, until a condition or a time"); an errand's check is her turn with tools. An errand that waits on something
  the house reports can arm a watch from its check.
- **Rejected: extending the one-shot errand's table.** Its run is `tool_loop.answer` outside the turn loop, and an
  interrupted run is given up rather than retaken, since it is not checkpointed; a check needs the turn loop's
  checkpoint and resume, which the reminder turn already has.
- **Rejected: storing the next check when the occurrence settles** (as a repeating reminder's next is). A runner that
  hands a killed check in again settles it before the resumed turn decides, and the errand would end silently.
- **Rejected: rescheduling one row in place.** One occurrence is one row and one turn; a moved row would give every
  check the same `source`, which the turn loop takes for the same turn.
- **Rejected: a `Reply` field for the next check.** Every turn's reply schema would carry it; a tool offered only on a
  check costs nothing elsewhere.

**A slow ask is an errand held for her next reply.** "Look into X" can take longer than a turn may run: a chat turn must
answer by its `deadline_s`, and what goes on behind a held reply is that same turn. She calls `look_into`
(`ashley.tools.look_into`) and says she is on it. It sets an open-ended errand whose first check is due now, with the route
`next_reply`. Fits into: the errand above, whose lease, checkpoint, resume, card and Cancel it uses unchanged.

- **Offered to a known speaker who is waiting** (`ashley.channels.turn_tools.look_into_of`), never on an unprompted
  turn. A slow ask by voice from someone only a voice match names is not built: what a look finds is private and is told
  only to a turn's known speaker (`ashley.channels.owed.untold`), so someone who only talks to her by voice would be told
  she is on it and never hear the answer.

- **It only reads.** It names no tools, so its checks have the reads alone and start tainted when the ask was. A change it
  finds worth making is said in what she found, and made only once the person says so.
- **Its last words are held, whatever her `says`** (`Inbound.tells_next`, `ashley.channels.storing.held`), in the
  transaction that stores her turn (`ashley.errands.postgres.HOLD_LOOK`, source `look`), and nothing is pushed. A check
  that set a next one holds nothing, nor does a cancelled one. A look that ended with no words, was refused at its last
  try, or was given up by the resumer is held as a line code writes, so it never ends in silence.
- **Told once.** A reply claims the results it is given (`ashley.errands.errands.Errands.telling`), so of two at once one
  tells each. A claim lapses after `tell_hold_s` (600 s, as `claim_s`: longer than any turn's deadline), so a reply that
  failed does not lose it. The claimed ids are in the checkpoint, so a resumed reply marks them told too.
- **On the board and card** it is the `open_errand` it is, with Cancel; what it found shows on its last check, and it
  stays under done, not yet told, until she tells it.
- **Its limits are data**, `app/ashley/tools/look_into.json`: `hours` 0.5, since an answer much later is a reminder's
  job, which with `min_gap_minutes` 5 is at most seven checks, each within a chat turn's rounds, and that is the bound on
  what it spends; `max_running` 2 for a person, since the `wakes` singleton runs checks one after another and reminders
  wait behind them.
- **Measured by** `app/tests/errand_checks/test_look_into.py`.
- **Rejected: the one-shot errand's table and job.** Its run is not checkpointed, and an interrupted one is given up.

**A standing errand is a repeating reminder that names her method.** Work done for good on a schedule ("each morning,
look for new listings near the park") is a team of workers behind her, never beside her: nobody talks to a bot, and
what the work finds reaches a person through her. Fits into: the `wakes` queue and Skills. A reminder that names its
tools is already a worker's turn, run by the `wakes` singleton under `Lease`, checkpointed and resumed by `source`,
its tools agreed through `Proposals`; a Skill is already a method document per kind of work. A standing errand is the
two together: `ashley.senses.wakes.Reminder.method` names the household's kind of work, and the reminder must repeat
and has no `ends_at`, so it never finishes.

- **Its method loads as a bench's skill does.** The reminder turn sets `Inbound.method`, and
  `ashley.tools.standing_method.StandingMethodTools` reads the household's skill of that kind when the turn's tools are
  built and places it in its instructions, beside the turn's tools as narrowed and never narrowed itself, so it sits in
  the stable part of the prompt and is never stored in the conversation's history. Read at each round, so an edit to
  the skill reaches the next round, and a round resumed on another pod reads it again. A skill that cannot be read or
  has no body gives one fixed instruction to carry out nothing this round and say nothing.
- **Its findings take an errand's path.** Its turn is not `promised`: Initiative decides from her `says`, so a round
  with nothing new stays quiet and one that finds something goes out by the reminder's route, as an open-ended
  errand's check does.
- **A finding Initiative keeps quiet is held, not lost.** A round carries the person's own quiet hours at its due
  time (`Inbound.quiet`), so one that found something while they hold is stored as her staying quiet. When her `says`
  was not `none` and the turn did not go out, `ashley.channels.storing.held` hands the outbox a `Pushed` with `held`
  set, which `PostgresOutbox.answer` turns into the stale answer's `done` errand (`errands.postgres.HOLD`, source
  `outbox`) in the transaction that stores her turn. Her next reply to the person tells it through `untold` and
  `told`, as above; no second holding path exists. The errand is keyed by the round's person turn, which is stored
  once per wake, so a round finished by another pod or site holds one finding. Logged `outbox.held` (conversation,
  turn, `held` 1 or 0). Rejected: a hold of its own beside the errands table, which would be a second place a reply
  waits.
- **She sets one with `remind`'s `method`** on the person's ask, beside a repeat: a person asks her as they ask for any
  reminder, the tools it names are proposed and agreed as any acting reminder's, and it is listed, changed and
  cancelled as one (`method` shown in the list). A method naming no kind of the household's with a body is refused,
  naming the kinds it has; a change that would stop it repeating is refused (cancel ends it).
- **The table:** `wakes` gains `method`, a slug of `app/ashley/skills/skills.json`'s shape, allowed only on a
  repeating `time` reminder with no `ends_at`; each next occurrence carries it on.
- **Logs:** `skills.loaded` with the kind, version and length, or `skills.unavailable` with the kind; never the body.
- **Measured by** `app/tests/test_standing_errand_store.py` (the store and the tools) and
  `app/tests/errand_checks/test_standing_errands_run.py`: a round follows the seeded method, is offered only its named
  tool, tells what it found and stays quiet when there is nothing new, its next round carries the method, a method
  that cannot be read says to carry out nothing, and a round killed on one pod is finished on another with its method.
- **A house wake can carry the method.** A wake rule's optional `method` (`ashley.workshop.wake_rule`, the same slug
  shape) makes the wake's turn a round of a standing errand: `Inbound.method` loads the skill as above, the turn is
  not `promised`, and a finding kept quiet is held. It is the wake path extended by one field: one event id is one
  wake, taken by the `wakes` singleton under `Lease`, and the wake's id is the turn's `source`, so a round runs once
  across both sites and is resumed by whichever pod holds it. A rule with a method names no speaker or device and does
  not greet, since findings go to the phone. Rejected: a link from a reminder to an event (a second event path beside
  the wake rules and the deposit-armed reminders).
- **A watch can carry the method.** `watch` takes an optional `method`, checked as `remind` checks it
  (`ashley.tools.standing_method.named`), and the watch stores it (`watches.method`, the slug shape `wakes.method` has).
  Its woken turn sets `Inbound.method`, so the turn is a round of the errand as a house wake's is. It is the watch path
  extended by one column: the watch's check stores one `wakes` row per change, the wake's id is the turn's `source`, and a
  watch with an unsettled wake is not checked again, so a round runs once across both sites. A re-arm of a live watch
  replaces its method as it does its brief. Findings go where a watch's turn goes: the bench's talk, else the phone.
- **A person sets one through the API.** `POST /api/reminders` sets a reminder for the signed-in person and
  `PATCH /api/reminders/{id}` sets or clears the `method` of one of theirs still to fire (whoever may cancel it may change it).
  Both check the method through `skills.method.named`, as `remind` does, and refuse one on a reminder that does not
  repeat (422 `refused`); a client offers `WorkshopKinds.work_kinds`. A method decides neither taint nor judging, so
  the route adds no tool and sets no taint.
- **Rejected: a bot store** (Rakazo's agents, each with its own inbox and schedule). It would be a second scheduler and
  a second kind of method beside the `wakes` queue and Skills, which already hold both halves.
- **Rejected: bots messaging each other** (Rakazo's `message_bot`, with a hop counter against loops), until two
  standing errands actually need to; a sub-agent inside one turn (`look_up`'s pattern) covers handing off work.
- **Rejected: the method's text in the reminder's message.** Every round would add the skill's body to the push
  thread's history, which later turns read again.
- **Rejected: a `remind` enum of the household's kinds.** Every turn offering `remind` would read the kinds to build
  it; a refused call names them instead.
