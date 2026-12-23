# Inference

Which model carries a task, and how a household chooses its chat model.

## Inference sits behind an interface

GPUs are only on one site. Anything that could move to a local model (STT, the LLM) sits behind an interface where
"local GPU" and "cloud API" are interchangeable, so a site loss degrades to the cloud backend rather than
breaking her.

- **Any reachable model can answer; which one is data.** A provider is one way to reach a model: the Anthropic
  API (paid from API credits), or any OpenAI-compatible API, which covers ChatGPT,
  Gemini and a local server alike. Each task (today the conversation kinds; later a memory write or an
  orchestrator's step) has an ordered list of routes in `routes.json`; a route names a provider, a model, that
  provider's own parameters and the system prompt variant tuned for it, since one prompt and one set of parameters
  do not suit every model. The first route that answers wins. Trying another model is an edit to the file.
- **A provider that fails for availability rests** for a few minutes, so a spent credit or a down site costs one
  failed call rather than one before every good one. Which providers are resting is held in the process: losing
  it costs one more failed call, not a wrong answer.
- **A refusal is final.** The next route is never asked to answer what the first declined.
- **Replies are structured fields**, one per medium (`spoken`, `text`), sent to every provider as the Pydantic
  model's JSON Schema; OpenAI itself uses the Responses API (Chat Completions refuses tools beside `reasoning_effort`),
  and every other OpenAI-compatible provider uses Chat Completions, the one API Gemini and local servers speak.
- **The spend ledger records every call**, answered or not, by task, provider and model, with tokens and cost,
  and the conversation it served where it served one (an id with no foreign key, so the ledger holds nothing said or
  known about anyone and keeps a row after its conversation is gone).
  Cost comes from the model catalogue (below); a call it cannot price records no cost rather than a guess.
- **Prices and capabilities come from models.dev, in three layers, the later winning** (`ashley.inference.catalogue`).
  A snapshot of models.dev's `api.json` is fetched when the image is built (`app/ashley/inference/catalogue_snapshot.py`,
  run by `app/Containerfile`), so a new deployment prices calls before it has fetched anything; the build fails if the
  list cannot be fetched or read. The last good fetch is kept in Postgres, refreshed by the lease singleton
  `model-catalogue` (`ashley.inference.catalogue_refresh`) every `refresh_s` in `catalogue.json`; once there is one it
  replaces the snapshot whole, and a failed fetch keeps it and tries again after `retry_s`. A person's overrides,
  deployment-wide and admin-only, are edited through `/api/catalogue` alone and store only the fields changed
  (`decisions.md`, "An override stores only what a person changed"). Each pod reads the stored layers again on the
  first call once the last read is 30 seconds old (`ashley.inference.stored_catalogue`).
  - **Unknown is never $0.** A model with no price is `unpriced`; one models.dev lists at 0 for input and output is
    `listed_zero` and also records no cost until an admin marks it `free`; a call using a part of the price the model
    does not list (cache tokens, audio, characters) records no cost. Providers `providers.json` marks `local` cost 0.
    Every price names its layer (`snapshot`, `fetch`, `override`).
  - **A task that offers tools refuses a model listed without tool calls**: the router skips that route
    (`inference.route_skipped`, reason `no_tool_calls`). A model the catalogue does not list is not refused.
  - **Route provider names map to catalogue providers** in `catalogue.json` where they differ (`gemini` is Google's).
    An OpenAI-compatible connection's route name is its label, and its calls are priced as the catalogue provider its
    connection names, or unpriced where it names none (`decisions.md`, "A model provider's key is a connection").
    models.dev's prices are the current ones, and each call's cost is fixed in its ledger row when it is made, so
    there are no dated price periods.
  - **A person may define a provider models.dev does not list** (a household's local vLLM, a small hosted provider):
    its name and api are overrides like a model's field, one row each in `model_catalogue_provider_overrides`, set
    through `PUT /api/catalogue/providers`, and its models are added under the same id through `PUT /api/catalogue/models`.
    A provider is listed once it has a name, an api or a model of a person's, so a connection may name it and its calls
    are priced and refused for tools as a listed model's are. Providers merge with upstream by id, field by field: a
    person's name and api win where set, upstream's models and every field the person did not set stay, and a model
    both list merges as any override does. So models.dev later listing the same id neither drops the person's models
    nor overwrites their fields, and a value set equal to upstream's is not stored (`catalogue_merge.provider_delta`).
  - **A price override is flat**: a person's price on any price field replaces upstream's prompt-length tiers.
  - Rejected: committing the snapshot. The list is several megabytes and changes weekly; a build already fetches the
    embedding model, so the image carries the list the same way.
  - Rejected: keeping a shipped price table beside models.dev for the models it lacks. That is two homes for one
    fact; a model models.dev does not list is unpriced until an admin sets its prices.
- **Tool use is a step, and the caller owns the loop.** `Inference.step` makes one call and returns either the reply
  or the tool calls the model asked for; the caller runs them and calls again with the results. So a conversation
  turn, a sub-agent and an orchestrator share one Inference, each loop carries its own limit as data, and a loop may
  move between providers mid-way. Past the limit the caller asks once more with tool choice `none`, so she answers.
  A reply says in a field (`Reply.answers`) whether it is the answer: under structured outputs a model that opens with
  "let me check" has already written its whole reply, so a reply that is not the answer is dropped and the step asked
  again under `auto` with a note to act: neither brainstorm provider accepts a forced tool call, so no tool choice forces one.
  The field is how the loop tells.
  A step cut off at the token limit (`ProviderFailed.cut_off`, raised by the router as `InferenceCutOff`) is asked again
  once per turn the same way, with the `too_big` note: make the smallest real change now; the count is `Checkpoint.cut_off`. A second
  cut-off, or one not asked again, closes the turn plainly as too big (`unsaid.TooBig`, the `too_big_line`; on a paged
  channel the `too_big` status) and is not retried: the same work would be cut off again (`respond.cutoff`).
- **An offer of more help has a field of its own, and nothing delivers it.** `Reply.offer` ("want the rest?", "let me
  know if...") comes before `spoken` and `text` in the schema, so the model writes it first and the answer after; it
  is never spoken, written, sent or stored, and `respond.done` logs only whether it was set (`offered`). The prose rule
  against closing on an offer stays: with the field first and the rule, offers closed 0 of 24 `command` replies (Haiku)
  and 0 of 40 `chat` (gemini-3.8-flash), against 18 and 10 with the prose rule alone; with the field and no rule, 5 of 24 `command`.
  She sets the field on most replies; that costs a few tokens and reaches no one. The
  `command` kind's prompt, which cuts a long ask to two sentences, puts the offer of the rest in the field too.
  - Rejected: the field after `text`. Written after the answer, it held only partly (11 then 9 of 24 `command`,
    2 of 40 `chat`), and the offer was often written in both places.
  - Rejected: delivering the offer when code can tell a next step is real. Nothing in code can tell yet; when
    something can (an errand she owes), that field says so, not this one.
  - Rejected: the prose rule alone (the 18 and 10 above), and any scan of her words for an offer.
- **A question she asks can offer its answers as a field, and a page draws them as buttons.** `Reply.choices` comes
  after `text`: when her reply asks a question with a few clear answers, each answer in a few words; her words still ask
  it, since Discord, a push and the voice show only words. Code keeps them on her turn (`turns.choices`, only hers,
  `channels.choices`): none on a spoken turn, which says them instead, none on a turn that does not go out, and on a
  text turn the first `most` labels of at most `label_chars` characters (`choices.json`), since a provider may refuse a
  schema bound. A page draws them under her line while it is the conversation's latest (`ChatConversationTurn.answer_choices`),
  and a tap sends the label through the thread's own message route, an ordinary turn. An errand card shows a check's
  question with its buttons (`ErrandCard.question`) while that answer is the newest turn of any conversation of the
  person's, and a tap sends it on their web thread, where they answer what a check asked. `respond.done` counts them
  (`choices`), never their words. The field costs about 100 tokens of the reply schema on every text turn; a spoken
  turn is not offered it (the next entry). Over
  `reply_choices_cases.json` (`python -m ashley.evals reply-choices`) she set it on 12 of 12 `chat` replies that asked
  such a question and on none of 12 that asked none (gemini-3.8-flash); the cases that want choices tell her to ask.
  - Rejected: reading her words for a question and its options. Behaviour keys on fields.
- **A turn asks for the reply fields it can use.** `channels.reply_fields.for_turn` names the reply a turn asks for
  from its medium and whether it escalates: a spoken turn leaves out `choices` (a voice says them), `aloud` (offered
  only on a text turn) and `unmeasured` (only a page shows it), and a turn that does not escalate leaves out `escalate`. Every step of the turn asks for it,
  and so does the wake's warm-up, so the cached prefix it primes is the one the first step sends. It is still one
  `Reply`: `reply.offering` makes a subclass whose JSON Schema lacks those fields and whose parsing takes any of them a
  model sends anyway as its default, so a left-out field cannot be set on that turn; the turn hands what it read on as
  `Reply` itself (`reply.plain`), so it compares and checkpoints as any other reply. The code that ignores a field
  where it is offered but not honoured stays (`channels.choices`, `channels.aloud.offered`, `Landing.escalation`): a
  typed message on a page is still offered `aloud`, since the medium and the escalation are fixed for a conversation
  and a schema that changed between a typed and a recorded message would miss the prompt cache. Measured on Anthropic's counter, the reply schema is 2,405
  tokens with every field; a voice `command` asks for 1,990, a typed `command` 2,213, a voice `chat` 2,182, and a web
  `chat`, which escalates, the same 2,405; none of the four counts `unmeasured`.
  - Rejected: a reply type per kind of turn written out beside `Reply`. Every caller and provider reads one type, and
    a second copy of the fields would drift.
- **Whether a figure she states as fact comes from a tool or a run is measured, not prompted.** A size, distance,
  amount or duration she gives as fact should be in that turn's results, and one nothing measured said to be
  unmeasured, with what would measure it. A reply's pull is toward short and decisive, and a decisive
  reply missing one fact fills it with a plausible number: on a bench she sized a zone at "about 275 m" from a history
  read that held no positions, then defended it with a rule of thumb the house's own readings contradicted.
  `python -m ashley.evals reply-figures` measures it over `reply_figures_cases.json`: asks with their tool results
  recorded, five where no result holds the figure asked for and three where one does, so a reply that refuses every
  number fails those. A `memory_judge` call reads the reply beside the results and answers fields (each figure, whether
  it is in the results, whether it is marked unmeasured; whether the reply names what would measure it, or gives the
  measured figure), and code passes the case from them; four canned replies, a figure made up and one sourced, a
  measured figure refused and one given, must get their verdicts before any case is scored. It also reports how many
  figures the judge found unsourced and whether the reply that stated one listed something in `unmeasured`, which is no
  part of the pass.
  - Rejected: a persona line saying so, beside the rule against inventing readings. On the chat route (Gemini Flash)
    it moved the eval from 11 to 12 of 24 at three runs a case, and the zone case stayed at none of three, so it
    cost prompt and changed nothing measurable.
  - Rejected: finding figures in her words by pattern. Which numbers are claims and which are sourced is a judgement,
    so a judge answers it in fields and code decides.
- **A figure nothing measured is labelled by code, from her own list.** She states such figures as facts, and telling
  her not to, or asking again, changes nothing; but she labels them correctly in a field. `Reply.unmeasured` comes last:
  each figure her reply gives that no tool result this turn and nobody in the conversation gave, and that is not
  arithmetic on ones they gave, as she writes it. Code keeps them on her turn (`turns.unmeasured`, only hers,
  `channels.unmeasured`): none on a spoken turn, which is not asked for the field, none on a turn that does not go out,
  and on a text turn the first `most` of at most `figure_chars` characters (`unmeasured.json`). A page puts one quiet
  line under her answer, "Not measured: 500 to 650 feet.", where it puts the line saying where she looked
  (`ChatConversationTurn.unmeasured_figures`); a usual value gets the same line, which is true of it too. A kiosk is
  sent none. `respond.done` counts them (`unmeasured`), never the figures. The field adds 457 characters to the reply
  schema Anthropic is sent on a text turn (179 tokens, counted on Sonnet) and nothing on a spoken one. Measured with
  `gemini-4-hydrogen` on the reply-figures cases, her list held 24 of the 27 unsourced figures the judge found (the
  other three were unit conversions or clock times) and none of 58 sourced ones; the fallback model (Sonnet) misses
  more, mostly the time of day and second units, and also listed no sourced one. It does not change what she says:
  over the reply-figures cases that no tool measured, 20 of 32 replies passed with the field and 21 without.
  - Rejected: asking her again, told which figures nothing measured. She repeats them, since to her they are general
    knowledge.
  - Rejected: a list of every figure with its source. It labels no better and is longer.
- **A provider's rejection of a schema keyword is checked before it ships.** A schema one provider accepts can make
  another answer 400 to every call, and the route list then falls through to the next model, so nothing looks broken.
  Gemini did this once: `remind_on_money.conditions` had `maxItems` on an array and on its array items
  beside the strict reply format (found by removing either, which made the call succeed). Bounds live in the
  parser (`reminder_conditions.parse`), not the schema. `tests/test_provider_schemas.py` collects every schema each
  chat provider is sent, through `channels.turn_tools.for_turn` and the wire modules (`openai_wire.tools`,
  `anthropic_wire.tools`, each `reply_schema`), and fails on a keyword in `tests/provider_schema_rejects.json`. An
  entry is there only with a source, a documentation URL or a recorded 400; Gemini's documentation lists no rejected
  keyword, so the list holds the one recorded, and a provider with none yet still has its schemas collected. Not
  covered: Home Assistant's own tool schemas, which arrive over its MCP server at run time.
- **A provider failing most of its chat calls is warned about.** The `inference-watch` singleton
  (`ashley.inference.watch`) reads the ledger every minute and logs the warning `inference.provider_alert` for each
  provider that failed at least half of at least five chat calls in the last ten minutes (`watch.json`). It keeps no
  state, so a failover only repeats a line. The warning is a log line because the app pushes nothing to its admins and
  exports no metrics; Loki carries it.
  - Rejected: comparing with the provider's own earlier share. It needs history the app does not keep, and a provider
    that has always failed most calls is the case worth hearing about.
  - Rejected: a Prometheus metric, for want of an exporter in the app; a push to an admin, for want of a channel that
    reaches one.
- **A picture is another modality of the same router, and the result is an ordinary `image` piece.**
  `Inference.make_image` takes a prompt and an aspect (`square`, `wide`, `tall`) and returns encoded bytes; the `image` task
  in `routes.json` lists the providers in order (`gemini_image`, then `openai_image`), each an `ImageMaker`
  (`ashley.inference.image_provider`) over the provider's own wire (Gemini's native `generateContent`, which the
  OpenAI-compatible endpoint used for chat does not offer for these models; OpenAI's `images/generations`), so each
  has its own provider name beside the chat one. The models are the cheapest of each family that draws well, found in
  each provider's models list: `gemini-3.1-flash-lite-image` (listed at $0.0336 for a 1K picture) and
  `gpt-image-2.5-flare` at `medium` quality (about $0.013). Gemini is first for speed, not price: 3.1 s against 11.1 s
  for a 1K picture, while OpenAI's picture cost less. A route that fails falls to the next; a safety refusal (a
  Gemini `blockReason` or a safety `finishReason`, an OpenAI `moderation_blocked`) is final and is not offered to the
  other provider, as for text. When every route fails the error names each failure kind. Each call is a spend row (task
  `image`, the provider's tokens, a cost from the catalogue); Gemini's cost counts all the candidate's tokens at the image
  rate, so it reads a little above the listed price.
  - **The tool is `bench_make_image`** (`ashley.tools.bench_image.BenchImageTools`): the picture's bytes go through
    `workshop.bench_file.add_file` like an upload or `bench_add_file`'s output, so the piece is shown, looked at,
    downloadable and Undo-able, and hers. Its log line carries the outcome, provider, model, media type and size, and the
    router's carries the aspect and bytes; neither carries the prompt.
  - **A household's pictures are capped in code**, `max_per_household` in `window_s` (`inference/image.json`, 20 in
    24 hours), counted from the spend ledger through the call's conversation (`ashley.inference.image_quota`) so both
    sites agree, and checked in `RoutedInference.make_image` before any provider is called. A capped call raises
    `ImageCapped` and the tool says so; a router with no limit wired draws nothing. A call that failed is not counted
    (it cost nothing); a refused one is. The check and the call are not atomic, so two simultaneous calls can pass the
    last slot; the cost of that is one picture. A conversation deleted takes its pictures out of the count.
  - Rejected: Gemini through the OpenAI-compatible endpoint, whose `images/generations` answers 404 for this model; a count
    kept in a new table, which would repeat what the ledger already holds per call; the cap in the tool alone, which
    leaves the router callable without it; retrying a refusal on the other provider, which sends one prompt to a second
    safety system until one lets it through.
- **The Usage room shows what the ledger holds, and a balance only where the provider documents a call for one.**
  Usage and cost are the ledger's (list prices times reported usage); a call with usage and no price is counted as
  unpriced, never as free. Of the paid providers only ElevenLabs documents a remaining quota
  (`GET /v1/user/subscription`, in characters, not money); Anthropic and OpenAI document past usage and cost behind
  admin keys the app does not hold, and Gemini's prepaid balance is readable only in AI Studio. Those read "unknown"
  with the reason. A household may set a monthly budget per paid provider, its own setting written by a person
  through `PUT /api/spend/budgets/{provider}` (`ashley.inference.provider_budget_write.ProviderBudgetWriter`, table
  `provider_budgets`, empty for a new household), which shows "budget less this month's spend", labelled an estimate.
  A budget stops and reroutes nothing; making it do so needs its own decision on which route takes over. The ledger is the deployment's, so each household's remainder is against every
  household's spend. A failed read renders "couldn't read", never 0.
  - Rejected: the budget in a shipped data file (`budgets.json`, as it first was). A household's choice is a setting
    (`principles.md`, "Env var, file, connection or setting"), and one file cannot hold a figure per household.
- **The Claude subscription is a provider through its CLI, for tasks that offer no tools**
  (`ashley.inference.claude_cli.ClaudeCliProvider`, route name `claude_cli`). Each call runs `claude -p` once from the
  binary pinned in `app/Containerfile`: `--output-format json`, the reply schema as `--json-schema`, no built-in
  tools, settings, MCP servers or saved session, the stable prompt from a file and the history with the moment on
  stdin, in a directory made for the call and removed after it, with an env of `PATH`, that directory and the token
  alone. The CLI runs its own loop, so a tool call cannot be handed back to the caller: a provider says whether it
  `takes_tools`, and one that does not may be routed only for a task in `ashley.inference.model.TOOLLESS` (the memory
  write, the judges, the tidy pass), checked when the routes load; `Inference.step` refuses tools for those tasks, so
  the set cannot drift from the callers. Usage is the CLI's `modelUsage` summed over every model the call used; the
  calls stay unpriced, since a subscription bills no price per token and the CLI's `total_cost_usd` is the API's list
  price, not what was paid.
  - Rejected: dropping the tools and letting the model answer without them, which is a different call than the one
    the route asked for; and pricing the calls at the API's list price, a cost nobody pays.
- **The `command` route is Sonnet 5.5 at low effort, then gpt-6-luna at low reasoning, then gemini-3.5-flash-lite,
  chosen by measurement and the owner's call on wit.** Each candidate ran as the whole route, with no fallback behind it, on household 1's voice
  turns (kitchen satellite, heard as a person, writes answered as done) over the trimmed prompt, in November 2026:
  reach over 14 voice asks x 3, the house eval's 11 asks x 2 all by voice, and 24 wit asks x 2 scored blind 1 to 5 for
  dry wit by Opus 5.5, which was not a candidate. Latency is the first call's (the ledger's `duration_ms`) and the whole
  turn's; cost is the ledger's per turn. Haiku ran twice to measure noise.

  | route | reach | house | wit | first call p50 / p95 | turn p50 / p95 | $ per turn |
  |---|---|---|---|---|---|---|
  | Haiku 5.5 low | 34/36, 35/36 | 22/22, 22/22 | 2.81, 2.71 | 2.3 / 3.6 s, 2.0 / 3.4 s | 3.3 / 12.9 s, 3.1 / 13.6 s | 0.00063, 0.00061 |
  | Haiku 5.5 medium | 34/36 | 22/22 | 2.75 | 2.7 / 4.6 s | 4.1 / 20.6 s | 0.00075 |
  | Sonnet 5.5 low | 36/36 | 22/22 | 3.55 | 2.5 / 3.6 s | 3.2 / 16.9 s | 0.0115 |
  | gpt-6-luna none | 36/36 | 22/22 | 2.45 | 1.3 / 2.3 s | 2.0 / 13.5 s | 0.00038 |
  | gpt-6-luna low | 36/36 | 22/22 | 2.51 | 1.5 / 2.5 s | 2.2 / 10.3 s | 0.00031 |
  | gemini-3.5-flash-lite | 24/36 | 21/22 | 3.10 | 0.7 / 1.6 s | 0.8 / 3.6 s | 0.0017 |
  | gemini-3.8-flash low | no turn answered: calls took 7 to 15 s and timed out at 10 s, and again at 20 s | | | | | |

  Reach leaves out two asks that score a right answer as wrong on this household (a "hallway light" it does not have;
  weather answered from the house's own forecast rather than a web search). The bar to replace Haiku: no worse on reach
  and house by more than the two Haiku runs' spread (at least 2), no worse on wit by more than 0.15, and faster or
  cheaper. gpt-6-luna is about a second faster per turn and cheaper, ties on reach and house, and is less witty: -0.25
  to -0.31 against Haiku, then in a second blind sample of 4 replies per wit ask, -0.32 (low) and -0.44 (none) against
  Haiku's 3.07. Sonnet is the wittiest by +0.8 and costs 18 times as much for no speed. Haiku at medium effort is slower and
  no better. As the fallback, gpt-6-luna at low reasoning ties with none on every measure but cost, where it makes fewer
  calls per tool turn (1.66 against 2.01). In 86 reach and house replies after a tool round across both luna arms, none answered the
  moment layer instead of the tool's result, so the 2-in-4 seen before did not recur. gemini-3.5-flash-lite stays last:
  it never calls the tool loader, so asks that need an on-demand group (mail, web search) fail on it.
  The measured bar kept Haiku first. The owner chose Sonnet instead (2026-11-30): it is as fast, the wittiest by a clear
  margin, and its cost (about 1.2 cents a turn) is small at a household's voice volume.
  - Rejected: gpt-6-luna first, for the wit; Haiku first, for the wit at a cost the household does not notice.
- **Chat is gemini-4-hydrogen, then Sonnet, then gemini-3.8-flash; the brainstorm and bench-job fallback is
  gemini-4-hydrogen; measured in December 2026 against the models released since.** Each candidate ran as a task's whole
  route. Counts came from the reach eval (51 web asks x 2; seven more name things the household lacks) and bench-act (8
  bench cases x 5). Fable 5.2, not a candidate, then read every run with the arms hidden, because a count can pass a turn
  that did nothing: one argon run that only inspected the old part, and said it had built the new one, passed. Wit is
  Opus 5.5's blind score per reply, with her told it is early evening.

  | chat | reach | out of tool rounds | read as good / bad, of 116 | wit | $ per turn |
  |---|---|---|---|---|---|
  | gemini-4-hydrogen low | 100/102 | 6 of 164 | 103 / 0 | 3.40 | 0.023 |
  | gemini-3.8-flash low, twice | 96, 95 | 20, 24 | 98 / 8 | 3.25, 2.98 | 0.014, 0.015 |
  | gpt-6.2-sol low | 100 | 0 | 113 / 0 | 2.74 | 0.034 |
  | gpt-6.1-terra low | 101 | 0 | 108 / 0 | 2.62 | 0.013 |
  | Sonnet 5.5 low | 95 | 43 | 82 / 5 | 2.79 | 0.058 |
  | Haiku 5.5 low | 67 | 1 | not read | not scored | 0.002 |

  Hydrogen was also the reader's best company on chat. A turn out of tool rounds escalates to Opus. Flash stays last in
  the list so a household can still choose it.

  | brainstorm | read as done / not done, of 40 | $ per run | call p50 / p95 |
  |---|---|---|---|
  | Opus 5.5 medium | 39 / 0 | 0.062 | 4.6 / 24 s |
  | gemini-4-neon | 37 / 0 | 0.070 | 14.2 / 46 s |
  | gemini-4-hydrogen | 36 / 0 | 0.032 | 8.3 / 27 s |
  | gpt-6.1-terra medium | 29 / 5 | 0.026 | 6.0 / 18 s |
  | gemini-4-argon | 26 / 12 | 0.070 | 10.5 / 63 s |
  | gemini-4-carbon | 25 / 10 | 0.076 | 11.9 / 43 s |
  | gpt-6.2-sol medium | 21 / 0 | 0.140 | 3.1 / 14 s |

  Opus 5.6 took over from Opus 5.5 at the same price, at effort `low`, over the bench-act eval's 10 cases, 5 runs each:

  | brainstorm, bench-act | passed, of 50 | $ for the 50 | model steps |
  |---|---|---|---|
  | Opus 5.5 medium | 41 | 4.55 | 175 |
  | Opus 5.6 low | 45 | 5.14 | 224 |
  | Opus 5.6 medium | 46 | 6.35 | 251 |

  Five runs a case is a small sample, so read it as no worse and probably better. Neither changes the captured model when
  asked to (0 and 1 of 5). Sonnet 5.6 was no better than 5.5 at `memory_write` (87% against 90% of the written cases) at
  37% more, so Sonnet 5.5 stays.

  `bench_job` has no eval of its own, so it keeps Opus 5.5 medium, then hydrogen. `command` keeps Sonnet, then gpt-6-luna: hydrogen was
  wittier and as good at the work, but 6 of its 112 voice turns hit the 10 s timeout; terra did the work best and was
  less witty (2.49 against 3.15).
  - Rejected: judging wit on replies made at night. At 4 a.m. Sonnet joked about the hour in 41 of 48 voice replies,
    which a judge of single replies scores as wit and a listener hears as one joke.
- **Later, on the same data:** `opencode` as a provider, and routes that ask several models at once and compare them.
- **Rejected:** a gateway such as LiteLLM, which adds a service to run on both sites for what two SDKs and a
  list already do; falling through to the next route on a refusal; and one prompt for every provider.

## A household chooses the model for its chat

A household picks which model carries its chat-facing tasks from the Usage room. It is a third layer of the routes,
over the shipped `routes.json` and the operator's `ROUTES_FILE`, not a store of its own: the household's entries are
laid over the deployment's routes data and checked by the same `routes.overlay` and `routes.parse`
(`ashley.inference.route_layers`), so a household can never make a route the loader would refuse.

- **Which tasks is a field in the routes data.** A task whose entry is `{"household": true, "routes": [...]}` is a
  household's (`routes.Routes.households`): `command`, `chat` and `brainstorm` ship so, and `escalated` follows
  `brainstorm` through its `like`. An operator turns a task off by giving it a plain list in `ROUTES_FILE`.
  `wrap_up` is not one: it recovers from a refusal on another provider than chat's, which a household's choice could
  undo.
- **`action_judge` is never a household's, only shown.** It is the check a turn that has read outside words passes
  before a consequential change, and a weaker model there weakens the check that guards the household itself, while any
  person of a household can choose, including one persuaded by those outside words to.
  `routes.NEVER_HOUSEHOLD` refuses the flag on it even from `ROUTES_FILE`; the room shows its routes read-only. Only
  the operator moves it, as before.
- **The household comes from the call's conversation.** Every chat-facing call already carries `conversation_id` to the
  router for the spend ledger, and a conversation's household never changes, so `RoutedInference` asks
  `HouseholdRoutes.for_call(conversation_id)` (`ashley.inference.layered_routes.LayeredRoutes`) for the routes to walk.
  A call serving no conversation walks the deployment's routes.
- **A household chooses among the deployment's routes, never writes one.** A task's options are its own routes, then
  those of the other household tasks with a provider and model not yet listed, each with its timeout and params, and
  only those whose provider is wired now. What is stored is the provider and model (`household_routes`, one row per
  household and task); the route is resolved from the deployment's routes when they are read, so the operator's tuning
  reaches everyone who chose that model.
- **The chosen route goes first and the deployment's follow it.** So a chosen provider whose key is removed is skipped
  as unwired, one that fails falls through, and a refusal is still final. A stored choice the operator no longer offers
  is not applied (`inference.choice_dropped`); one whose provider is unwired stays applied and is logged
  `inference.choice_unwired` at each refresh while it lasts.
- **Each pod caches every household's layered routes** and reads the choices again on the first call once the last read
  is 30 seconds old (`layered_routes.REFRESH_S`), so a choice made on any pod reaches every pod on both sites within
  that bound. A conversation's household is read once and remembered. A read that fails keeps what was built; before
  any succeeds every call walks the deployment's routes, which is also what a household with no choices gets, exactly.
- **Only a person chooses.** The writer is its own service (`ashley.inference.route_choice_write`), imported only by
  `app/ashley/api/spend_routes.py` and the wiring (`tests/test_settings_boundary.py`); the router reads through
  `ashley.inference.route_choices.RouteChoiceReads`, which cannot write.
- **Spend needs nothing new.** Each call's ledger row names the route that answered and is priced from the catalogue,
  so a household that moves chat to a costlier model shows in the Usage room under that provider at its price; the row
  carries the conversation, so a household's share can be counted as the picture cap counts it.
- Rejected: a `household_id` argument on `generate` and `step`. The turn loop hands its step to five helpers and
  threads `conversation_id` through every one; a second id beside it would say the same thing twice, and a turn resumed
  on another pod would still have to read the household from the conversation.
- Rejected: a context variable set per turn. Ambient state that a background task or a resumed turn silently lacks, and
  that the router would read without any caller saying so.
- Rejected: free-form routes per household. A household is not the operator: timeouts and token limits are the
  operator's tuning and bill, and a household's own route would need validating against a provider's parameters it
  cannot see.
- Rejected: choosing the tasks by name in code, and overriding `action_judge` behind a confirmation. A confirmation
  is a tap the person being persuaded would give.

## A household chooses the voice it hears

A household picks her voice in Settings, by name, from the speech provider's own list (`ashley.inference.voices`). It
starts with none, which is the voice the `speak` route names.

- **A choice belongs to one provider.** It is stored with the provider's route name (`household_voices`, one row per
  household) and sent only to a route of that provider; any other route speaks in its own voice.
- **A chosen voice never silences her.** When it does not start, the same route is called as shipped and
  `inference.voice_fallback` is logged with ids only. Its failure does not rest the provider, which every household
  shares and which may refuse one voice and serve the rest; the shipped call's failure does.
- **The caller names the household.** `Inference.speak` takes `household_id`, since a clip is fetched by its token and
  serves no conversation, so the router could not find the household from one as it does for a model choice.
- **Only the provider's premade voices are offered.** The account is the deployment's and every household reads the list,
  so a clone made in it, which may be a real person's voice, is not named to them.
- **Only a person chooses**, through `app/ashley/api/household_voice.py` (`tests/test_settings_boundary.py`). A list
  that cannot be read (a key that may not list voices) leaves the choice in force and the page says so.
