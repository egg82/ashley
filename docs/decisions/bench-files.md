# Bench files

Files, photographs and 3D on a bench: the object store, uploads, looks and model runs.

## Benches carry files, photographs and 3D

- **Uploads and downloads are large pieces**: `image` and `file` kinds (above); a person uploads by dropping or attaching
  a file in a chat or on Home (where one drop starts one new chat,
  `rooms/chat/drop.ts`), and downloads any file piece. A PDF or a zip is a `file` piece; `document` stays Markdown in Postgres.
  - **An upload is the request's raw bytes** (`POST /api/benches/{id}/files`, `ashley.api.bench_files`), judged and
    kept by `ashley.files.intake.take` and added by an ordinary Add (`ashley.workshop.bench_file.add_file`), so the piece
    is live, logged and undoable like any other. The name and the type the browser gave ride in the headers `X-File-Name`
    (percent-encoded) and `X-File-Type`, never in the URL or the logs; the body type is `application/octet-stream`,
    which a cross-site form cannot send (`ashley.api.person.Uploading`). The size is bounded: `max_bytes`, 100 MiB,
    enough for several minutes of phone video; a longer request is 413, by `Content-Length` or as its body streams in. Serving has no such bound: `GET /api/files/{token}`
    streams from the store (`ObjectStore.size` and `ObjectStore.stream`, an S3 ranged GET), so a download or a seek
    never holds the file in the pod.
  - **An upload is never whole in the pod** (`ashley.files.intake.take_stream`, `ashley.files.staging`). Its key is its
    hash, known only at the end, so each full 4 MiB part is an ordinary object under `staged/` until then; the file is
    hashed and judged as it passes (`ashley.files.sniff.Sniffer`; a zip's member is found by walking its directory,
    `ashley.files.zip_directory`). Then one PUT per site streams it back out of the parts to its key
    (`ObjectStore.put_stream`), its length and hash told first, so the server keeps nothing cut short or altered. A file
    of one part or less is never staged. What she makes is in hand already and goes through `take`, judged by the same
    rules.
    - Parts go to one site, the first that takes one (`ObjectStore.put_one`): they are scratch, and with the other site
      unreachable every mirrored part would wait out a timeout. If that site fails before the end the upload is a 503.
    - Parts are deleted when the upload ends, however it ends; what a dead pod or store leaves goes by age, at
      `kept_ttl_s`, in the kept files' sweep (`sweep.expire_staged`). Logs: `files.staged_left` (parts),
      `files.staged_swept` and `files.staged_sweep_failed`, as the kept files'.
    - Rejected: a temporary file, since the pod's one writable place is a 64 MiB `/tmp`; an S3 multipart upload, which
      needs its key at the start and, left unfinished, is in no listing a sweep reads; one staging object and a server-side
      copy, since a PUT must state its length and a body need not.
  - **Content decides the type, not the client** (`ashley.files.sniff`, signatures and limits in
    `ashley/files/files.json`): a signature of the config (PNG, JPEG, GIF, WebP, PDF, zip), else UTF-8 text with no
    control characters (`text/plain`, or `text/csv`, `text/markdown` or `application/json` when the client named it), else
    415. A file that says it is a type the config knows and is another is 415 too. The type stored is the sniffed one, so
    markup uploaded as `text/html` is a `text/plain` file. Rejected: uploaded SVG and HTML as images or files, which run script
    when opened; trusting the declared type; a content-sniffing library, which adds a dependency for seven signatures.
  - **A large piece is made only from bytes, and its bytes never change.** `decide` refuses an Add whose body is not a
    stored file of the kind (an image's media type is an image's) and an Edit that changes the body (`bad_file`); the
    commands route and her `bench_add` refuse an Add of a large kind outright, since a body they wrote names bytes no
    one uploaded. An Edit may retitle the piece.
  - **A bench viewer reaches the bytes through a link of the app's own**, `GET /api/files/{token}` (`ashley.files.links`):
    a token signed under the deployment's link key (`ashley.connections.deployment_secrets`), shared by every pod, naming household, hash, media type, whether to show it
    in place and when it ends. It is the only credential, so an `<img>` and a saved download need no session, and it
    carries no file name. A bench read hands out links ending at the end of the next half-`link_ttl_s` window (900 s), so
    the address is stable within a window and the browser keeps the image; the page reads the bench again 30 s before
    the earliest ends. Served with the sniffed type, `nosniff` and `Content-Security-Policy: sandbox`, in place only for
    images, as an attachment otherwise. Rejected: presigned S3 URLs, which point a browser at the NAS; the session
    cookie as the credential, which an `<img>` in another tab, a download manager and later `bench_look` would each need
    to carry; the file name in the token, which the access log would then hold.
  - **She adds and reads files** (`ashley.tools.bench_files.BenchFileTools`, offered while a store is wired):
    `bench_add_file` makes a file piece from text she writes or from what a code piece's latest run gave (its output, or
    a file it left), its type chosen by the name's extension and checked against the bytes like an upload. Her
    `bench_read_piece` on a text file piece reads the file's text in windows; on any large piece `bench_read` gives its
    name, size and type, never its hash. Her edits and moves of a file piece are the ordinary ones.
  - **Logs** carry household, size, media type, copies, counts and durations (`files.stored`, `files.refused`,
    `files.served`, `files.copy_failed`, `files.read_failed`, `files.repaired`, `files.repair_failed`, `files.sweep_started`,
    `files.sweep_store`, `files.swept`, `files.sweep_list_failed`, `files.sweep_delete_failed`, `files.sweep_failed`), never a name,
    a token or a byte.
  - **The sweep takes each prefix with its own reader of names** (`ashley.files.sweep.run`): `bench/` from the benches and
    runs (`ashley.workshop.file_references`), `look/` from `bench_looks` and `bench_job_looks`
    (`ashley.looks.file_references`), so a picture goes however its last row went. One pass, one grace period, one table
    of candidates, whose keys carry their prefix. Names that cannot be read delete nothing under that prefix and keep
    its candidates; the other prefix is swept. Both counts are logged per prefix.
    - A look's bytes are stored and its row written in the same call (`ashley.tools.bench_picture`), a turn's or a bench
      job's, so the gap is one store write and one insert, far inside `sweep_grace_s`.
    - The same picture has the same key, so a look can store again a key a pass has already condemned. Before the bytes,
      `Looks.storing` takes the key out of the candidates; the sweep deletes a key only while
      holding its candidate row. A bench's upload does not write this way yet.
    - A repair running beside a delete can copy a key back from the site not yet deleted from. The copy is newly written,
      so it goes again after `sweep_grace_s` and two passes, about 36 h.
    - The first pass after this shipped only records candidates. A later one deletes all that was orphaned before, with
      no cap: one delete at a time, each site stopping at its first failure. A restart runs a pass at once, so the two
      passes can be close together.
    - Rejected: recording a look's keys as its rows are deleted, which every way a row goes (cascades included) would
      have to do and survive an interruption.
- **A read that shortens its answer keeps the whole of it for her code.** A tool whose answer leaves records out hands
  all of them to `ashley.tools.kept.keep`, which stores them as JSON lines under `kept/<household>/<sha256>`
  (`ashley.files.kept`) and returns `{"kept", "rows", "fields"}` for the answer: a handle, the row count and the field
  names, which are exactly the file's keys: an object value is spread one level into `key.inner` keys
  (`ashley.tools.kept.flat`), since a name listed but nested in the file read as a key and found nothing. The shortened answer is what she reads; the file is what
  her code works through (`run_code`'s `inputs`, in `runs-and-jobs.md`). `house_history` is the first to hand records
  over. The handle is `<payload>.<mac>`, as a file link is: the payload names household, sha256, whether the records
  can carry outside text (`outside`) and when the handle ends (`kept_ttl_s`, 6 h, in `files.json`), and the mac is
  HMAC-SHA256 under the deployment's link key over `kept:` and the payload, so a file link is never a handle nor a
  handle a link. Taint travels with the handle: a read that included a thing in `outside_domains` gives a handle
  marked `outside`, and a run over it is tainted. There is no handle when the deployment has no link key, the read is
  empty or the store fails, and the read itself still succeeds. The file is scratch, and nothing names it:
  `sweep.expire_kept`, run by `sweep.run` after each pass under the sweep's lease, deletes it from every site once its
  newest copy on any site is `kept_ttl_s` old, by age alone, so it lives at least the time to live and at most that
  plus a sweep interval, and is never taken early. Logs: `kept.stored` (rows, bytes, copies, ms), `kept.refused`
  (reason), `kept.unavailable` (kind), `files.kept_swept` (counts, ms) and `files.kept_sweep_failed`; never a record,
  a handle or a key. Rejected: the `bench/` prefix, under which the sweep's `sweep_grace_s` and two-pass rule would
  delete the file 30 to 36 hours on, and nothing could tell a kept file from an upload; the price of its own prefix is
  that data she puts on a bench gets its own `bench/` copy. Rejected: expiry inside `run_once`, which judges only
  the prefixes it has a reader of names for. Rejected: adding the prefix to `REPAIRED_PREFIXES`, since a read falls through to the
  other site's copy and a repair would reset the age the expiry counts from.
- **`bench_look` gives her eyes on the bench** (`ashley.tools.bench_look.BenchLookTools`, on a bench's talk while an
  object store is wired): a piece (`piece_id`) or the whole bench, returned as an image in the tool result
  (`ashley.inference.model.ToolResult.images`: an Anthropic `tool_result` holds image blocks; Chat Completions, which
  Gemini and OpenAI share, takes a tool message as text only, so the pictures follow it in a user message, each after a
  line naming its call; a checkpoint keeps them as base64). An image piece is always given from its own bytes, never
  drawn: oriented by its EXIF, cropped to her optional `region` (fractions of the oriented picture, taken from the
  original pixels before the scale), scaled to `max_image_px` on its longest side and re-encoded as a JPEG under
  `max_image_bytes` (`ashley.looks.pictures`, Pillow; a source over `max_image_pixels` is refused `too_large` before it
  is decoded). Everything else (a document, code, a design, a model, the whole bench) is a JPEG screenshot of the bench's page taken by headless Chromium in a pod of the sandbox namespace
  (`ashley.looks.kubernetes.KubernetesLooker`, one pod per look, deleted however it ends, no state on a node, so
  either site takes any look; a warm pod takes it first, below). The pod opens `/look/<token>`, the client's own page (`rooms/workshop/look/`) drawing
  the pieces read-only in one column, as the chat view draws results, and waits for `body[data-look="ready"]`; its data is `GET /api/look/{token}`.
  The token (`ashley.looks.links`) names household, person, bench and optionally a piece, lasts `link_ttl_s`
  and is the only credential; it is a different purpose from a file link. With no browser wired
  (`LOOK_IMAGE`, `LOOK_APP_URL`) only an image piece can be looked at.
  - **The picture is kept with the turn.** Its bytes go in the object store under `look/<household>/<sha256>`
    (`ashley.looks.keys`), never under the files' `bench/` prefix, since what names a picture is its
    row, not a piece; an image piece's own bytes are copied there for the same reason. The row
    (`ashley.looks.looks.Looks`, table `bench_looks`, unique per turn and call) names it, and the conversation routes
    serve it under her final answer as `ChatTurn.looks` with a picture link (`GET /api/looks/{token}`, a third
    purpose, ending in the files' `link_ttl_s` half-windows like a file link, not the look's own `link_ttl_s`). The files repair singleton keeps both prefixes whole on every site (`ashley.wiring_singletons.REPAIRED_PREFIXES`), so a look taken
    on one site is served after a failover; the sweep deletes a picture once no look's row names it (above).
  - **A look need not be on a bench**: a still from a camera (`docs/decisions/connections.md`, "Cameras are looked through a
    neutral port") is kept the same way with a null `bench_id` and `piece_id`.
  - A model piece takes a `view` (`ashley/looks/views.json`, matched by the client's `SIDES`): the look's address carries
    `?view=<side>` and the page draws that one side where it would draw the four-view sheet, which stays the answer
    when she names none. `region` also crops a screenshot, though that holds no more detail than the screenshot.
  - Limits are data (`ashley/looks/looks.json`): the screenshot's size, `max_image_bytes`, `max_looks_per_turn` (counted
    from `bench_looks`, so any pod agrees; a call run again after a resume replaces its row), the pod's deadline and
    limits. A screenshot over `max_image_bytes` is refused (`too_large`) like any look that cannot be taken, and kept nowhere.
    Each look logs `tools.call` with bench, piece, `how` (`piece` or `screenshot`), `region` (0 or 1), `view`, bytes and `px` (the longest side, `-` when unread), and the pod
    logs `looks.pod`; never the picture, the token or the page's content.
  - Rejected: a screenshot of an image piece, which costs a pod to give her bytes already in the store. Rejected:
    pictures in Postgres, which puts them through WAL and both sites' replication. Rejected: rendering the bench in
    Python, which would be a second, drifting copy of the client's piece components. Rejected: extending the code
    sandbox's `Job`, which is a text script with no network and text output; a look needs a browser image and one
    route to the app, so it is its own Strategy beside the sandbox, sharing its API client, namespace and RuntimeClass.
  - **Cluster side** (the cluster repo): a pinned browser image (Python with Playwright and Chromium), a network policy
    letting pods labelled `ashley.yggdrasil.pub/look` resolve DNS and reach the app's Service port only, a quota for
    one 1 CPU and 1 Gi pod beside code runs, and the app's `LOOK_IMAGE` and `LOOK_APP_URL`. The warm pod adds a Service
    `ashley-look-warm` (port 8080, selecting `ashley.yggdrasil.pub/look-warm`), a policy letting the app's pods reach that
    port, the app's `LOOK_WARM_URL`, a quota for a second look pod beside it, and the PriorityClass `ashley-spare`
    (below 0, evicting nothing itself), without which the API server refuses the warm pod.
  - **A warm pod takes the look first.** A cold look spends about 40 s starting its pod, so each cluster keeps one
    (`ashley.looks.warm_pod.WarmPod`, named `look-warm`, the look pod with a server in place of a page: `shooter.serve`).
    `ashley.looks.warm_looker.WarmLooker` sits in front of the same `KubernetesLooker` (an Object Pool of size one, not a
    second looker): it posts the page's address to the pod's Service and gets the same marked line back. The pod takes one
    look at a time; a call that finds it busy (503), missing, unreachable, timed out or broken (`browser`, no picture)
    is taken in a pod of its own as before, so a look is never lost to the warm pod. A page that never drew
    (`not_ready`) or a picture too large is the answer and is not tried again.
    - **Held per site, under the lease.** The pod lives in one cluster, so its keeper is a singleton per site
      (`Lease.run_on_site`, key `look-warm@<site>`), unlike the others, which run on the active site alone: the standby
      site's app pods take looks too and reach only their own cluster's pod. Any app pod on the site uses the pod; the
      holder creates it when there is none, replaces it when it ended, was made for another image or limits (an
      annotation holds a hash of the spec) or is older than `warm_max_age_s`, and otherwise leaves it, so a new holder
      adopts the pod it finds. A look is a request, not a session, so nothing is lost when the holder changes.
    - **Nothing one look held reaches the next.** Each look launches its own browser process and closes it, so
      no cookie, storage or cache outlives the look; whatever a look left in `TMPDIR` is removed before the next is
      taken. The pod opens only addresses under the app's look page (`ASHLEY_LOOK_PREFIX`), judged after resolving the
      address as a browser does (tabs and newlines dropped, `\` as `/`, percent-encoded dot segments removed) and
      handing the browser the resolved address; the cold pod takes the app's own address and checks nothing. It has the look pod's
      account-less, read-only, gVisor spec and the same network policy, and is reached only by the app's pods.
    - **It gives way.** The pod holds 1 Gi while idle, so it has the lowest priority: when a node is full, the scheduler
      evicts it for a pod that must run, the app's own next one in a rollout above all. The keeper makes it again, it
      waits until there is room, and looks meanwhile take a pod of their own.
    - **Limits are data** (`looks.json`): `warm_tick_s`, `warm_max_age_s`, `warm_connect_s`. Logs: `looks.warm` (outcome,
      bytes, duration), `looks.warm_fallback` (reason), `looks.warm_started`, `looks.warm_adopted`, `looks.warm_replaced`
      (reason), `looks.warm_failed`; never the page's address or content.
    - Rejected: an etcd lease on the active site for the keeper, which leaves the standby site's pod unkept. Rejected:
      one warm pod for both sites, which every look from the other site would reach across the link. Rejected: reusing
      one browser across looks, which saves about a second and shares a profile between households. Rejected: an
      exec into the pod, which wants `pods/exec` for the app's account.
- **She drives a page for a session of minutes** (`ashley.tools.browser_session.BrowserSessionTools`, `browser_snapshot` and
  `browser_act`, on any turn that has a conversation): a browser for services with no API, the look pod's image
  and spec given a long life (`ashley.looks.session.BrowserSessions`, `ashley.looks.kubernetes_session.KubernetesSessions`,
  program `ashley.looks.driver`), not a third kind of Code runs pod: a run is a script's seconds with no network and a log
  read at the end, a session is minutes of back and forth with egress, which is the look pod's browser, its sweep and its
  network policy.
  - **One pod per session, held by its labels.** The first `navigate` creates the pod (`FETCH_LABEL` for public HTTPS, and
    `SESSION_LABEL` with the household and conversation under `SESSION_KEY_LABEL`, never `LABEL`, whose sweep is a look's
    45 s); any app pod of either site finds it by those labels and talks to its address, so no state is in the app. The pod
    holds the clock and the action count itself, ends at either cap and Kubernetes ends it a little after
    (`activeDeadlineSeconds`); the app deletes the pod on `end`, a cap, a bad answer or a pod that never came up, and
    `PodLog.sweep` removes any left by a stopped app pod. `max_sessions` run at once, else `busy`. The pod's token is its
    name signed with the link key, so nothing is stored.
  - **She acts on references, never positions.** A snapshot names each interactive element `e<n>`; before every action the
    pod snapshots again and the element must be there under the same role, name and place among its twins, or the action is
    refused `stale_ref` and she snapshots again.
  - **She never types a password, one-time code or card number.** The snapshot marks those fields `secret` and the pod refuses
    `type` into them (`secret_field`); the tool's contract says so. Page text is outside words: a snapshot taints the turn
    and `browser_act` is a change at tier `judged`. Logs carry the action, outcome, counts and durations.
  - **Limits are data** (`looks.json`): `session_max_s`, `session_max_actions`, `session_step_s`, `max_sessions`,
    `snapshot_nodes`, `snapshot_name_chars`, `type_chars`. Later slices, each its own change: the browser's profile kept in the
    object store between sessions, code typing credentials over CDP, a person taking over the page from the web app. The
    cluster repo must let the app reach `SESSION_LABEL` pods on `driver.PORT`, as it does the warm pod's Service.
  - Rejected: a record table per session, since the pod and its labels already are the record and a second copy
    would drift; a screen-coordinate action; Rakazo's Teach, a recorded demonstration replayed.
- **She watches a video and listens to audio** (`ashley.tools.bench_media.BenchMediaTools`, on a bench's talk while a
  store and a media worker are wired).
  - **A video file is a `clip` piece and an audio file an `audio` piece**, large kinds chosen by the bytes' media type
    (`piece` in `files.json`'s `types`: MP4 and QuickTime by their `ftyp` brand, WebM, MP3, M4A, Ogg, WAV, FLAC), played
    by the page's own `<video>` and `<audio>` from the file link, which answers one `Range` (206, else 200; 416 past the
    end) so the controls scrub. `video` stays the embedded provider kind. A cue (`bench_cue`) drives any of the three; the
    page says what she did in a line of text beside the player, which needs no motion.
  - **A transcript is a reader piece beside the recording**, one `[m:ss] text` line per segment, with no address (a
    reader's `url` may be empty: text from no page). `bench_transcribe` takes captions first: a `.srt`/`.vtt` file piece
    she names (`captions_piece`, parsed in the app), else the captions inside the file, else the sound. The sound is cut
    into windows of `window_s` seconds, each sent to the speech service and stamped by its start, so a time is exact to a
    window, not a word; a window of near silence is not sent, since whisper invents words for it.
  - **A transcript names its recording** in the reader body's `recording` (`ashley.workshop.reader.Recording`): the
    recording piece's id and the second each line starts at, written by `bench_transcribe` and served as
    `BenchPiece.reader.recording`. Nothing is read back from the title or the `[m:ss]` text, which stay for people and
    for her. A body whose lines no longer number its starts (it was edited) serves no `recording`, since a time then
    belongs to no line. An older transcript has none and its lines do not play.
  - **A click on a transcript line plays the recording from there, and the line being spoken is marked.** The client's
    cue path is the one mechanism: her `bench_cue` arrives as `BenchCued` and a person's click is `cueBenchPlayer`
    (`app/web/src/session/live.ts`), a seek then a play to the same listeners (`MediaView`'s `driveFile`), tagged by
    whom so the line under the player says only what she did. A person's click is no Command and no network call: a
    cue is no change to the bench, a person's own controls already drive the player directly, and a server round trip
    would add a delay and a log row for a seek. The player reports its place (`model/playhead.ts`, this page only) and
    the transcript marks the line at that second (`model/transcript.ts`, `lineAt`) while it plays and keeps it in view
    inside its own scroll box. Rejected: a person's click as a `Cue` Command, which is hers alone and would put the
    person's seeks in the log. Rejected: parsing the stamps out of the text, which an edit can break.
  - **A transcript and its recording are two results**, each drawn where its own turn put it. The relation is the
    structured `reader.recording`; nothing groups the two on screen. The marked line follows a recording the page itself
    plays (a clip or audio piece) while both are on the page; a YouTube embed reports no playhead (that is its player
    API, not built), so its transcript lines seek and play it but no line is marked. Rejected: a `transcript` field on
    the recording piece, which makes the server store one fact twice.
  - **`bench_frames` is one picture, a sheet** of up to `max_frames` frames at the moments she names, left to right
    then down, kept and counted exactly like a look (one row per call), so it needs no new table and the page shows what
    she saw under her answer.
  - **Both run in a media pod, not the app pod**: `ashley.runs.media.Media`, a second use of the sandbox namespace's pod
    machinery beside Code runs and Looks. The code sandbox cannot do it: it is text in and text out, with no network and
    no ffmpeg. The pod resolves names, reaches the app (to fetch the file by a `files` link of `link_ttl_s`, checked
    against the size and sha256 the piece names) and the speech service, and prints one marked line. No bytes pass through
    the app pod and no state is on a node.
  - **Limits are data** (`ashley/runs/media.json`): frames per call, cell width, JPEG qualities, the longest sound
    taken (`max_audio_s`), the window, the silence threshold, each task's pod deadline. Logs: `media.frames` and
    `media.transcribed` with the household, counts, bytes and durations, and `media.pod`; never a link, a picture or a word.
  - Rejected: whisper inside the app pod, which puts ffmpeg and minutes of CPU in the process that serves people.
    Rejected: one row per frame in `bench_looks`, which wants a migration and a changed key for a picture the model
    sees once. Rejected: a `transcript` kind, which would be the reader again. Rejected for now: streaming beyond
    `max_bytes` ([#147](https://github.com/egg82/ashley/issues/147)); a range is served from the bytes read whole, so a 25 MiB video is the ceiling.
- **A repo reaches a bench as a snapshot** (a zip, or one file) from the person's own code host connection ("A
  household connects its own services"). Anything beyond a snapshot is [#155](https://github.com/egg82/ashley/issues/155)'s Codebases VM.
- **3D is her work, seen by the person**: she models in code (kind `model`, format `code`, language `build123d`), the
  piece shows its latest run in 3D, STL, 3MF and GLB leave through downloads, and she photographs the view with
  `bench_look` so the person can point out issues. Rejected for now: a
  cooperative editor where the person edits the same model; no embeddable open-source one exists ([#147](https://github.com/egg82/ashley/issues/147)).
  - **A model run's meshes come back in the run's line and are kept as objects.** A profile whose `artifact_bytes` is
    above 0 (build123d: 16 MiB, in a log of 8 MiB) lets the runner carry the files ending `.glb`, `.stl` or `.3mf`
    as base64 of deflated bytes, in name order while their sizes fit the budget and the line fits the log; the rest are
    named in `skipped`. The envelope inflates each against what is left of the budget, so a forged line cannot expand
    past it. `ashley.runs.artifacts.keep`, called by `run_once` for a bench run only, judges each by its bytes against
    the type its suffix says (GLB by its `glTF` header and version, binary STL by `84 + 50 × triangles = size`, 3MF as
    a zip holding `3D/3dmodel.model`; the checks are data in `files.json`) and stores it as a file piece's bytes are,
    under `bench/<household>/<sha256>`. The run records `{name, sha256, size, media_type}` for each in
    `code_runs.artifacts`. One that is not what its suffix says, or that the store cannot take, is named in `skipped`,
    and the first store failure ends the keeping. The sweep's references include the artifacts of the runs that
    remain, so pruning a run lets its meshes go; repair mirrors them as it does any file. A chat run keeps none.
    Rejected: the pod uploading its outputs to the app, which would give her script a network route. Rejected:
    keeping the bytes in Postgres.
  - **An existing model is a file piece a model run starts from** (`ashley.workshop.model_inputs`). A person uploads an
    STL, 3MF or STEP as a file piece; a `build123d` run is handed the ones its `bench_run` names in `inputs` (a list
    of piece ids; the person's Run button names none, so it takes every such piece that is not shelved), in layout
    order while the bytes fit the profile's `input_bytes` (16 MiB), as the job's binary `inputs`: references to the stored
    files, which the app pushes into the pod's init container (see "Code runs") and the
    run container sees read-only as `inputs/<piece id>.<ext>`, never carried back as output. The bytes are not recorded
    with the run: its files hold `inputs.json`, the index (piece id, name, path, size, sha256, and `left_out` with why:
    `too_large` or `unavailable`), without the last run's. A script names a piece by id, `ashley_cad.existing(7)`; the
    reply names the ones the run was not given. `inputs` omitted keeps every model file a candidate, and `[]` is none. A
    named piece that is not a model file on the bench, cannot be read, or does not fit the cap together with the other
    named ones refuses the run before it is logged (`bad_inputs`, naming the piece), where an unnamed one is left out.
    The ceiling is therefore on what a script uses, not on what the bench holds, so two versions of one design do not
    shut each other out. Her script text is never read for `existing(...)`. The cap is 16 MiB, the size a run may
    carry back (`artifact_bytes`), so a model one run makes can be an input to the next, and about 300,000 STL
    triangles. Rejected: the bytes in the pod spec, deflated into environment strings, which Kubernetes held to about
    768 KiB in all, too little for two ordinary STLs. Rejected: an init container that reaches the store or the app, which
    gives the pod a network. Rejected: a field on the model piece naming its
    inputs, a second place beside the pieces for the same fact. Rejected: finding `existing(...)` calls in the script
    text, which is regex over what she wrote.
  - **`existing` makes a mesh into a solid that can be changed.** build123d's `import_stl` gives one face with no volume,
    which nothing can be joined to. An STL (binary, told by its size matching its triangle count, so a binary file whose
    header begins `solid` is read right, or ASCII) is written as a 3MF with shared vertices joined, and `Mesher` reads
    that as a solid of its triangles; a 3MF reads the same way, converted from the unit it declares; a STEP is imported
    as it is. An STL's unit is not in the file, so `existing(piece, unit=)` says it (default `mm`). A mesh that does not
    close, or whose faces point inward, is refused. `joined` and `cut_away` do the boolean and fail when the result
    lost or invented volume, because a boolean on a real IMU mesh returned only the added box.
    Rejected: trusting `+` and `-` on a mesh. Rejected: a mesh boolean library, which the image would have to carry
    for a repair that the person's STEP export avoids.
  - **The page shows the view, the downloads and the checks.** A model piece's card is the latest run's `model.glb`
    drawn with three.js (pinned in `app/web`, imported only by `ModelCanvas`, so it is a chunk no other page loads),
    turned and scaled from glTF's metres and Y-up to build123d's millimetres and Z-up so the frame is the script's, fitted
    to the bounds, and orbitable; the extent in millimetres is written under it. Under that: STL, 3MF and GLB links
    from the run's artifacts, saved under the piece title as a slug; every check with its verdict (a fail outlined,
    an unconfirmed one hatched as a guessed measurement is) and what it rests on; the source folded. A piece never
    run, or whose run kept no model, says which in the picture's place. A browser that cannot draw WebGL, or a file
    that will not load, says so there and keeps the downloads and the checks. The Run button of a model kind offers
    `build123d` alone.
  - **`bench_look` on a model piece is a sheet of four views** (isometric, front, top, right, orthographic) drawn once
    by the same component on one canvas, which the look page's `ready` waits for: it is set after every model on the
    page has drawn its frame, or failed. Headless Chromium draws WebGL with SwiftShader, with no GPU and no new launch
    flag. Rejected: a continuous render loop, which a still photograph and an idle page do not need.
- **A circuit is her work too, written in code and checked by KiCad**: kind `circuit` (format `code`, language
  `circuit`), SKiDL source that ends with `ashley_circuit.finish` in the circuit image (`deploy/circuit/`: KiCad's
  command-line image, SKiDL, ngspice). `finish` writes the netlist, the KiCad schematic and project, the SVG and
  `out/report.json`: KiCad's ERC counted per rule and severity, a comparison of the drawn schematic's netlist with the
  script's, the BOM from KiCad, and each SPICE value asked for as a number. `ashley.workshop.circuit_report` reads it
  and computes `done`: no ERC error, no net one side has that the other lacks, every SPICE value back, and the board, when
  the run asked for one, passed (below); `not_done`
  names what failed and warnings never stop it. Her `bench_run` carries it as `circuit` and the wire as
  `RunOutput.circuit`; a run in another language that leaves the same file gets none, so a Python script cannot claim
  a clean circuit. Her method is the `electronics` seed skill, which says what needs a person (layout past simple
  two-layer boards, RF, high-speed, power stages) and that the person tests a board from her test plan.
  - **Every net is drawn as labels on its pins.** SKiDL's router drew a wire through a divider that shorted its input
    to its output and left an ESP32 module's stacked ground pins on no net; a label joins pins by name alone. The
    netlist comparison stays, so a drawing that disagrees is counted, never trusted.
  - **`lib_symbol_mismatch` is off in the project**: SKiDL writes its own copy of each symbol, so the rule fired on every
    part of every schematic. The readout lists it under `ignored`.
  - **A circuit run's files come back as a model run's meshes do** (above): the profile's `artifact_suffixes` are
    `.svg`, `.net`, `.kicad_sch` and `.kicad_pro`, and a board's `.kicad_pcb`, `.glb`, `.zip` and `.csv`, within 8 MiB, errors or not. The piece's card draws each sheet, lists
    the parts from the readout's BOM and offers the files as downloads; no image, facts or file piece is made of them.
    A run starts without the last run's files of those suffixes, so it hands back only what it made. The
    `sym-lib-table` stays a text file of the run: it names only KiCad's stock libraries, which an install already lists.
  - **The drawing is the one SVG the app keeps** (`ashley.runs.artifacts`), and it can hold script. It is typed
    `image/svg+xml` only as a run's artifact; an uploaded SVG stays `text/plain`. Its link is served as every
    link but an image's is, as an attachment, `nosniff`, under `Content-Security-Policy: sandbox; default-src 'none'`,
    and the page draws it with `<img>`, where a browser runs no script and loads nothing. Rejected: putting its markup
    in the page; a blob address made by the page, which would be this site's own origin; a sanitiser, which would be
    the one thing standing between her script's output and the page.
  - **The card shows the app's verdict**: passed or not, the rules broken with their counts (errors shown, the rest
    folded), a drawing that differs from the script, and each SPICE value with the unit the script gave it (`units` in
    `ac.spice`; the app never guesses one from a name or an expression). A run with no readout, or one that can't be
    read, says so. The SVG leaves out KiCad's drawing sheet and is cut to what is drawn, so it reads on a phone;
    a drawing the helper can't measure keeps KiCad's page.
  - **The image can lay the circuit out as a two-layer board, and the app judges it.** A script asks with
    `finish(name, board=ac.board(width, height, place={...}, rules={...}))`; one that doesn't gets the files and readout
    it always got. The outline is a rectangle. Parts she places stay exactly where she put them, code places the rest,
    Freerouting (its native command line, pinned by hash, with its analytics off) routes, and KiCad's design rules check
    judges what came out. The readout's `board` section holds the rules broken per rule and severity, the rules KiCad
    ignored, KiCad's comparison with the schematic (`parity`), the connections left unrouted, the nets the board and the
    schematic disagree on, the minimums checked against, and the versions. A `reason` says why a board is not routed and
    checked, and what was not found out is null, never 0.
    - **The verdict is the app's** (`ashley.workshop.board_report`): a board has not passed while it has a `reason`, a design
      rule error, an error in KiCad's comparison with the schematic, an unrouted connection, or a net the two disagree on.
      A section of another shape, a total that disagrees with its rules, or a null in a board said to be finished is no
      readout at all. A run that asked for no board is judged on its schematic alone.
    - **A minimum below KiCad's own is named with both numbers**, to her (`lowered`) and on the card, since a script can lower
      one until the check passes. KiCad's defaults are data (`app/ashley/workshop/board_minimums.json`), read from the pinned
      image with pcbnew. A test compares the image that file names with the circuit image's Containerfile, so moving KiCad
      fails until they are read again. A readout from another KiCad version says the comparison is not known.
    - **The card draws the board in the 3D view beside the schematic** and says it in words, with no parts shown. The fab zip
      and the pick-and-place table are downloads only, and under a board that did not pass the card says not to send it.
    - **The circuit image with the board is pinned only once this app runs on both sites.** An older pod drops the section and
      calls the run done on its schematic alone.
    - **Nothing is moved, rerouted or excused after the check.** The minimums are KiCad's defaults unless the script sets
      them, and the readout lists every one, so a looser rule shows: KiCad's own ESP32 module footprint has 0.2 mm holes,
      which its default minimum of 0.3 mm refuses until the script says the fab drills 0.2.
    - **The files are `.kicad_pcb`, `.glb`, `.zip` (Gerbers and drill) and `.csv` (pick and place).** The last two are made
      only for a board routed whole and checked, a broken rule or not. The Gerbers go in one zip, since a run hands back
      16 files at most. The 3D board has no part bodies: KiCad's image ships no part models.
    - **It fits the run's limits**: the ESP32 board took 15 s of CPU and 645 MiB at its peak in a container held to 1 CPU
      and 1 GiB. The design rules check loads every footprint library the tables name and was killed at 1 GiB with the
      stock ones, so for a board the tables are cut to the libraries used.
    - **Under gVisor the cost is system calls and start-up**: a run of a four-part board took 62 s, 7.8 s outside it at
      the same 1 CPU. Three things were most of the difference. KiCad's rules checks grew and shrank their threads' heaps
      a page at a time (`MALLOC_TOP_PAD_` keeps the memory); SKiDL's import loaded matplotlib for a `plot` no run calls
      (it loads when called); the schematic generator ran a rules check of its own and only logged the result (the
      readout's check reads the same file at every severity). With `kicad-cli version` asked once, the same board takes
      31 s and a 20-part one 48 s, down from 74 s. The image also lists its fonts once, which only a new image can show.
      No check or severity changed. Not done: running `kicad-cli` jobs side by side, since the time is CPU on one CPU
      and two rules checks do not fit the memory.
    - Left out: a copper pour, parts on the back, any other outline, and a placer that knows what a decoupling capacitor
      is for. She places what matters.
- **Measurements are structured data, each with its source** (kind `facts`, format `facts`,
  `ashley.workshop.facts`). The body is JSON: `{"items": [{"name", "value", "unit", "source", "tolerance",
  "ref", "given"}]}`. `name` is an identifier unique within the piece. `value` is finite. `unit` is `mm`, `deg`,
  `count`, `g`, `ml` or `min`, with lengths always in millimetres, masses in grams, volumes in millilitres and durations
  in minutes (she converts what she is told). `source` is `measured` (the person measured, counted or stated it, or a
  file embodies it), `datasheet`, `accepted` (she asked and the person said to go with the value), `bound` (something
  soft or varying whose true size is the range `value` ± `tolerance`, so a bound row carries a tolerance above 0 and the
  part is built to work over the whole range) or `guessed`; every source but `guessed` is confirmed. `tolerance` is an
  optional ± of 0 or more in the unit. `ref` is optional text up to 200 characters (the datasheet's address, what was
  measured with, the photo piece a form was seen in). `given` optionally names a choice row
  of the same piece the number belongs to (a strap's width is given the strap's form). Anything else is refused
  `bad_facts`. The room shows a table with each value's source, a guess hatched, a choice
  by its label. Either side edits it like any piece, so a correction is logged and undoable. An edit of hers that changes
  what a confirmed row holds (a number's value, unit or tolerance; a choice's value) while keeping where it came from (a
  number's source and ref; a choice's source, turn and piece) is refused `confirmed_measurement`: a confirmed row
  changes only with a new answer from the person or a new source, and the row says which. The piece goes on any bench:
  the numbers a plan rests on (headcount, amounts, times) are rows too, under the bench guidance every bench gets.
  Rejected: a table of its own, since facts belong to the project and a piece already gives edit, undo, Live
  and the log. Rejected for now: facts as memory facts shared across benches, until a second bench wants the
  same object's numbers. Rejected: a source of its own for a size read off a photo; a photo settles what kind of thing an
  object is and its cross-section (a choice row, `seen`), while a size read off it stays guessed until the person gives
  or accepts it.
  - **A choice is a row too** (`"kind": "choice"`; a row with no `kind` is a number, so stored bodies need no
    migration): what kind of thing something is, in plain words (a flat strap or a round cord, gas or electric). It has
    `name`, `label` (up to 60 characters, for the person, since `name` is an identifier), `value` (up to 80), optional
    `options` (2 to 6, `value` one of them), `source` (`stated`, `seen`, `datasheet`, `accepted` or `guessed`; `bound`
    and `measured` are number-only), `turn` only with `stated` or `accepted`, `piece` only with `seen` or `datasheet`,
    and `ref`. A citation is checked where its context is: a choice row she adds or changes as `seen` or `datasheet`
    names a piece on the bench, layout or shelf, of an image, file, reader, site or recipe kind (`decide`), and one as
    `stated` or `accepted` a person's turn on the talk her tools serve (`ashley.tools.bench_citations`, since the talk
    is not the Workshop's); either is refused `bad_citation`. A person's edit needs no citation, since the log says
    who wrote it, and a row kept as it was is not judged again. `facts.confirmed` is the one test of a confirmed
    row, read by a check's verdict, the guard on her edits and the carry into later turns. Rejected: a form told by
    which rows exist, which is shape-sniffing (one bench's rows flip-flopped and "superseded" lived in a `ref`);
    free-text values code branches on (code keys on `source`, the citation and `rests_on`; a script compares
    `chosen()` only to the row's own `options`). Rejected for now: `piece` on numbers, so that a number of hers whose
    `ref` cites a photo could be refused as `measured`.
  - **Each choice she sets is shown to the person once, by code**, beside her reply and never in it, whatever its
    source, so a wrong form she recorded as seen or stated is in front of the person too. So is a guessed number that
    an unconfirmed check of the turn's own run rests on (`model_report.open_guesses` of the turn's latest bench run of
    each piece, `Runs.bench_runs_of_turn`): by its name read as words, its value and unit (`facts.shown_value`),
    with no options, so the card shows it and the person answers in the talk. As a bench turn closes with
    a reply that is said, every such row of the bench's facts pieces that no `Surfaced` names by its current
    name and shown value is recorded shown, one `Surfaced` of hers per piece (`ashley.workshop.surface.surface`), and goes
    into `Receipts.facts` (bench, piece, name, label, value, options), stored with her turn like any receipt and
    carried into her history on the app's line. `Surfaced` is a non-piece Command read back from the log as `Point`
    is (`BenchView.surfaced`): it changes no piece, is never undone, and moves neither the bench's last change, the
    undo walk nor her reactions; a row whose value or name changes is shown again. A turn that stays quiet records
    nothing, so its rows wait for the next reply, and a turn closed again after a steer shows the same ones. The
    card beside her reply offers the row's options as buttons, and a tap is the person's Edit of the row (`PUT
    /api/benches/{id}/pieces/{piece_id}/choices/{name}`, `ashley.workshop.choice_tap.tapped`): a new value
    `stated`, her guess `accepted`, a row whose source changes losing its citation; a value off the options is 422
    and logs nothing. Their own `Surfaced` of the new value follows, so it is not shown back to them. A piece of an
    outside kind or one a tainted turn wrote is never shown (`decide` refuses its Surfaced `bad_rows`): its labels
    and options are not household words, so it gets an ids-only line in the moment layer instead (piece id and its
    count of unconfirmed rows, `ashley.tools.bench_now.now`). A number a run does not rest on is not shown, so the card never lists every guess on the bench; the moment layer
    lists each open number with `shown`, from the log, so a later turn knows what is in front of the person. Rejected:
    her asking in words and marking the row asked, which leaves the person's seeing the row to her words and a flag
    every edit of hers must carry right (the flag is gone, and a migration turned each stored one into a `Surfaced`); a
    Live-only notice, which a reload loses.
- **A diagram is Mermaid source in a stored piece** (kind `diagram`, format `diagram`, up to 20000 characters). The
  server keeps the text as written and checks nothing about it; the client draws it (`DiagramView.tsx`) with Mermaid,
  imported on first use, so a bench with no diagram never loads it, and bundled, because the look pod's browser has no
  internet. Mermaid runs at `securityLevel: 'strict'` with HTML labels off, so a label is text and a click callback
  is dropped. Its colours are read from the house tokens at draw time. A body Mermaid cannot read shows Mermaid's
  message and the source beneath it. The drawing registers with `tracked`, so `bench_look` photographs it drawn.
  Rejected: a diagram kind per chart type, since Mermaid already names its type on the first line, and a drawing
  library of our own.
- **A model is checked against them by the numbers, and the app does the comparing.** A run in `build123d` starts with
  the bench's facts pieces that are not shelved, merged in layout order as `facts.json` (a name a later
  piece repeats keeps its first value; none when the bench has none), recorded with the run's files as any input is, and
  without the last run's `facts.json`, `inputs.json` and `out/report.json`, so a report read back is this run's.
  `ashley.workshop.model_report.report_of` parses `out/report.json` of a run that `ran` with exit 0 into a
  `ModelReport` (parts with bounding box and volume, triangles, checks) and judges each check from its numbers:
  `==` within ±`tolerance`; `<=` and `<` against target + tolerance; `>=` and `>` against target - tolerance. A check
  that holds is `pass`, or `unconfirmed` when a measurement it rests on is `guessed` or is not in the run's
  facts; one that does not hold is `fail` whatever it rests on. A report not of the shape the helper writes is
  none, never a partial one. `BenchPiece.last_run.run_output` and `RunApplied` carry `artifacts` (with download links
  of the files' kind, ending at the half-`link_ttl_s` window) and `report`; her `bench_run` and `bench_last_run` carry
  the artifacts by name, type and size (no link: her tools hold no link key and a link lasts minutes) and the report.
  Rejected: judging a fit from the picture, which is for the person to point at; trusting a pass flag the script
  printed. Rejected: marking a failing check unconfirmed, which would hide a measured disagreement behind a guess.
  - **A stand-in names its form, and a fit against it rests on that form.** A `reference` part is shown as
    `(name, shape, "reference", form)`, `form` a choice row of the run's facts; one without it, or naming a row
    that is not a choice, fails the run before anything is written, with a message naming the fix, and the report's
    part carries `form`. `chosen(name)` reads a choice and records the read as `measured` does, and `measured` of a
    number with `given` records that choice too, so a check that leaves out `rests_on` rests on the form. Every pair of
    compared parts with a reference part gets a `parts_apart` check (the volume they share against none), overlapping
    or not, resting on the forms its reference parts name; so on a guessed form the stand-in's fit is `unconfirmed`,
    never a plain pass (one bench read "18/18 checks pass" against a round stand-in for a flat strap). Pairs without a
    reference part still get one only when they overlap. Rejected: making only a formless stand-in's checks
    unconfirmed, a softer signal of the kind she had already read past; a failed run cannot be missed and costs one
    re-run.
- **A weak-points study is a linear static finite-element solve inside the CAD image, in its helper, and says when it has
  no answer.** A script declares `study(part, material, fixed, loads)` on faces of the part's own shape; in a simulation
  run `show` meshes that part with gmsh into second-order tetrahedra and solves it with scikit-fem (`deploy/cad/ashley_fea.py`, `ashley_fem.py`), writing the
  report's `fea` section (peak von Mises stress and its point and nearest named face, largest deflection, the mesh, a safety
  factor as a low-to-high range), `out/stress_<part>.glb` (the surface coloured by stress, kept as any GLB artifact is) and
  the check `fea_safety_factor:<part>`. Materials are `deploy/cad/materials.json`, each value from a maker's data sheet
  (the URL beside it) or marked `assumed`. Heat deflection, creep, impact strength, water uptake and UV behaviour, which
  the study does not read, are lists of readings, each with its test standard, conditions, orientation (null where the sheet
  gives none) and URL; two sheets that differ are both kept, and a figure no source states is `value: null` with a note,
  never a number borrowed from another material. Prints are weaker across layers, which stack along Z as the print check
  models them: the solve takes the along-layer stiffness and the safety factor is against the strength across layers.
  The maker's sheets measure that two ways that disagree by about half: a pulled Z-axis bar (its yield, in the older
  sheets) and interlayer adhesion by the maker's own undescribed method (in the newer). Which one a print fails at is not
  known, so `low` is the lower of the two, each less its tolerance, and `high` the bar's yield. A study that cannot be answered (`too_large` past the run's node limit,
  `mesh_failed`, `not_solved` when the residual exceeds `1e-6`, `over_time`, `face_not_found`, `unknown_material`, or
  `not_asked`) carries a `skip_reason` and a `detail` and no number, and adds no check.
  A simulation run is one with a `sim.json` in the script's working folder, `{"profile": "fea", "max_nodes": n,
  "budget_s": n}`; without it `show` solves nothing and lists each declared study as `not_asked`. A `sim.json` that
  cannot be read, names a profile the image does not run or gives a limit that is not a positive whole number within the image's ceiling
  fails the run, never a default. The image's ceilings are 6000 mesh nodes and 40 s. Under the `build123d` profile's
  1 GiB and one CPU (its `memory.peak`, on a workstation, not yet under gVisor on a node), bulky solids of 5,900 nodes
  peaked at up to 790 MiB and took up to 23 s a study; at 7,500 the peak reached the 1 GiB limit (the worst solid
  tried), and at 3,000 it was 580 MiB and 7 s. The solver runs one BLAS thread: with one for each host core a solve
  that takes 19 s ran past 150 s. `budget_s` covers all of a run's studies: a solve is started only if 25 s, scaled by
  its nodes over 6000, are left, because it cannot be stopped. The solver is held to a cantilever's closed-form tip
  deflection and root stress (`deploy/cad/test_ashley_fea.py`). All FEA-specific code is in the CAD image, so a
  simulation run (`bench_simulate`, #147) stays a script, an image and a place, and FEA is its first profile.
  Built here: the helper and `sim.json`. An image with this helper solves nothing until the app writes `sim.json`, so it
  is pinned (`CAD_IMAGE`) only after that. A run has a purpose (`code_runs.purpose`, `ashley.runs.model.DESIGN` or a simulation's name), and
  a piece's latest run, the files its next run starts with and the prune are keyed on it, so a simulation never stands for
  the design run; `Runs.sims_on_bench` reads the simulations. A pod from before the purpose takes a newer simulation for
  the design run and prunes the design run for it, so nothing may make a simulation until every pod on both sites reads
  the purpose: `bench_simulate` lands in a later rollout than this.
  - **`bench_simulate` runs a model piece for a profile** (`ashley.tools.bench_simulate`, offered beside `bench_run`,
    under the same per-turn cap and tier). Profiles are data (`app/ashley/workshop/sims.json`): the script's language,
    the node ceiling and seconds its `sim.json` gives the helper, and the part roles it is meant for, checked at load
    against `print.json` and `runs.json`. The helper solves only with `sim.json`, which a simulation's run alone is
    given and no bench run's files keep (`ashley.runs.once.run_once`); without it a study is listed as `not_asked`, and
    the design run's readout says so in one line. The roles are the latest design run's: the run is refused as a
    mismatch only when every part's role is known and none is the profile's, and `despite_mismatch` goes ahead; with no
    design run of the version it is refused saying so. She gets each study's numbers or its skip reason
    (`ashley.workshop.fea_report`, a section with both being none at all), the checks the app judged and the version run.
  - **Either rollout order is harmless.** An image that does not know `sim.json` leaves it an unread file and solves in
    both runs. An image that does, under an app with no `bench_simulate`, lists studies as `not_asked`, so no study is
    solved until the app has it; nothing else changes. Rejected: an argument of `bench_run`, which would make a
    simulation the piece's latest run; a flag in the script, which would solve on every design run again.
  - **The card shows each simulation under the model.** `BenchPiece.simulations` carries each profile's latest run beside
    the design run (`ashley.api.bench_sim_models`), one read for the bench: per study its numbers or its skip reason, the
    run's checks as the app judged them, and whether the version is older than the piece. A study section that cannot be
    read gives no number. The card says one line a study, with the stress-coloured view as a download.
  Not built: the view as a bench piece.
  Her method for asking for and reading one is the `engineering` seed skill, which the `3d` skill points to.
  Rejected: CalculiX, which Debian 13 no longer packages (`calculix-ccx` has no candidate; only its test files are
  there), leaving a source build in a slim image. Rejected: a solver of our own, when scikit-fem is maintained and
  measured against the same closed form. Rejected: first-order tetrahedra, which lock in bending.
- **A motion sweep is the second simulation profile: the CAD helper moves a model's own parts through declared positions
  and reports where they share volume.** A script declares `motion(name, parts, at, steps=, span=)`: `at(x)` gives a
  build123d Location (or one for each named part) that moves the part's shape from where it is drawn, never a re-modelled
  part, and each motion leaves the other parts as drawn. It is solved only when `sim.json` is `{"profile": "motion",
  "max_steps": n, "budget_s": n}`, read by `ashley_cad.limits` for both profiles with the same refusals; any other run
  lists it `not_asked`, as a motion run does each study. The report's `motion` section has one entry per motion, solved
  (`steps`, `span`, `largest_step_mm`, `largest_step_deg`, `overlaps` per pair with the first and last position, the
  largest volume and where, and the volume the pair shares as drawn; `clearance`, the smallest gap among pairs that never
  overlap) or skipped (`skip_reason` one of `not_asked`, `too_many_steps`, `over_time`, `nothing_to_hit`, and `detail`),
  never both, and a solved one adds the check `motion_overlap:<name>`, resting on every reference part's form. The overlap
  and its noise floor are `show`'s own, and as there a pair that overlaps by design is not excused: it is one entry, with
  what it shares as drawn beside it. Every pair that moves against each other is compared, past the number `show`
  compares. Nothing between two positions is seen; `largest_step_mm` bounds how far any point moved. A sweep the budget
  cuts short reports no part of itself, so it cannot read as clear; clearances are measured after every sweep, and one cut
  short is null with `clearance_skipped`. The ceilings are 1440 steps and 40 s. Under the `build123d` profile's 1 GiB and
  one CPU (`memory.peak`, on a workstation, not under gVisor on a node) a two-part printed hinge took about 20 ms a
  position and 30 s at 1440 steps, at 260 MiB; a pair of 165-hole plates peaked at 642 MiB, the most seen; and the gap
  between two faceted spheres takes a second or more a position, which is why it goes last. The sweep is its own module
  (`deploy/cad/ashley_motion.py`), as the study is.
  - **The app's half is the profile and the reading of it.** Each profile in `sims.json` has its own limits
    (`ashley.workshop.sims.LIMITS`): `motion` gives steps and seconds, both at the image's ceilings. It is meant for parts
    whose role is `moving`, `enclosure` (lids, doors and drawers are the common motions) or `fit` (one part sliding or
    snapping into another); not `flexure`, which bends where the sweep moves parts rigidly. `ashley.workshop.motion_report`
    reads the section strictly, `bench_simulate` gives each motion with a line saying only its steps were looked at and how
    far one went, and the design run's readout names a declared motion with any unasked study. Her method is in the
    `engineering` seed skill.
  - **The card carries each motion run beside the study run**, `BenchPiece.simulations` a union told apart by
    `profile`. A motion's positions are numbers its script chose (0 to 1, degrees, millimetres), so the wire carries
    each as its share of the way through `span`, and the card says it as a percentage. One line a motion, with the
    verdict of its `motion_overlap:<name>` check: what overlaps and where, an overlap also there as drawn told apart,
    or the smallest gap. Once a simulation it says that only the steps were looked at. Rejected: positions and `span`
    on the wire, which leaves each reader to convert them. The image is pinned (`CAD_IMAGE`) only after the app that
    writes `sim.json` is live on both sites.
- **A tolerance fit runs the script again at each end of the ranges, holding the made part still.** A script says which
  dimension is which: `measured(name)` is what a made part is designed from, `real(name)` the object's own size, for the
  reference parts and the checks; the two are equal in every run but one whose `sim.json` is `{"profile": "tolerance",
  "max_corners": n, "budget_s": n}`. There `show` runs the script at the middle, then once per corner of the ranged rows
  read through `real`, and compares each check by name in the report's `tolerance` section; the design's files and checks
  stay the middle run's. A check holds only if every corner was built and it held at each. None of these is a pass:
  `nothing_ranged`, `too_many_corners` (none is run, never a sample), a corner `not_built` or `over_time`, a check absent
  at a corner or new at one, and a ranged name read through `real` at a corner alone (`unvaried`). The corners run in
  the script's own process with the helper's state, `__main__` and working folder fresh: a child process each costs the
  CAD imports again (about 2 s) and a fork deadlocked. The print check is not compared, and no motion is swept. Under the
  `build123d` profile's limits (on a workstation) a corner of a joined and bored STL took 0.5 to 1.2 s. Rejected:
  rewriting `facts.json` per corner, which redesigns the part around the corner so it always fits; a list of varying
  names on each check, which the built-in checks have no author to give.
  - **The app judges a fit from its numbers.** The `tolerance` profile gives 32 corners and 40 s, meant for every
    printed role that can meet an object. `ashley.workshop.tolerance_report` reads the report's section strictly, and
    each check is `fail` when it does not hold at the middle or a corner; `unfinished` when nothing failed but not every
    corner showed it holding; `unconfirmed` when it holds and any varied row is guessed (whatever `rests_on` says) or a
    name it rests on is not confirmed; else `pass`. `bench_simulate` gives her these as `checks` in place of the
    report's own, which are the middle run's and would read as passes, and says each skip and shortfall. The card has
    one line a check, naming the sizes it fails at. Her method names `real` only once the pinned image has it, since an
    older one fails the import; until then a fit varies nothing and says so.
- **Her 3D method is the `3d` skill, and whether a model fits the real object is the bench turn's own judgement.** The
  seed `app/ashley/skills/seeds/3d.md` is the method: facts first, each with its source, the model built from
  them with `ashley_cad`, a `check` for every fit, the report read before anything is said, `bench_look` after, and an
  `unconfirmed` check reported as resting on a guess. It loads as every skill does, for a bench whose kind of work is
  `3d`; the bench guidance (`bench_specs.INSTRUCTIONS`) names the `model` and `facts` kinds and tells her to set
  that kind. The judgement runs on the model running that bench's turn (`brainstorm`, as the talk is), from the report
  and the sources together; the app has computed each check's verdict from the numbers before she reads it. Rejected: a
  separate "strongest route" call for the fit (it would re-read what the turn already holds, and the verdicts are
  already code); `Reply.escalate` for it (a bench turn does not escalate, "A turn escalates once"); a ledger task for
  fit judgement.
- **A long paste is an attachment captured at paste time**, a structural field of the message and never found by
  reading its text: the composer takes a paste longer than `PASTE_MIN` (`rooms/her/limit.ts`) as a chip
  beside the message, which stays what was typed, and the chip goes with it on send.
  - **On a bench** the person's own Add command puts it up as a `document` piece titled by its first line, so it is
    undoable and shows live, and the message names it by `BenchMessage.piece_id`, checked to be a piece of that bench
    (else 422 `refused`). She is told of it in the turn's `note` (never stored), and reads it with `bench_read_piece`.
    A bench message takes no `attachment`. A refused Add (`full`, `too_long`) sends nothing and the composer keeps the
    chip and says why.
  - **In chat** the `ChatMessage.attachment` (`title`, `text` of at most `ATTACHMENT_MAX_CHARS`) is stored on
    the person's turn (`turns.attachment_title` and `turns.attachment`, null together on every other turn, a person's
    turn only), read back as `ChatTurn.attachment` for the page to fold under the message, and carried to her whole,
    marked and ended, wherever the turn is carried (`channels.prompt`). Memory, which reads `turn.text`, learns only
    what was typed. The kiosk and a bench take none. Logs `respond.attached` with ids and the length, never the text or
    title. Rejected: a table of its own, since a turn has at most one and every read of a turn wants it; the paste
    appended to `text`, which the page could only split by reading it.
