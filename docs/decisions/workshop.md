# Workshop

Benches, the Commands that change them, her reaction to a person's change, and the check on her text.

## The workshop: benches of pieces, changed only by Commands

A bench is where she and a person make something together ([#147](https://github.com/egg82/ashley/issues/147)). It belongs to its household and
the person who opened it (audience `owner`). Closing it puts the project away: it is kept as it was, takes no command,
and is listed among the person's closed benches (`GET /api/benches/closed`, most recently closed first), from where it
is reopened (`POST /api/benches/{id}/reopen`) as it was. Close and reopen are bench-level operations beside the
Commands, not Commands: they change no piece and are not undone. Rejected: a Close command in the log, which would
make Undo reach a closed bench's opening and closing.
The Workshop service (`app/ashley/workshop/`) answers one question: what is on this bench, and who changed what. Every
call names the owner asking, and anyone else's bench is the same 404 as one that does not exist.

A bench is a project, and may be months or years of work. What runs on it is for prototyping, testing and debugging
(a short trial or a shadow run, typically only while working on it), never for running things for real: nothing on a
bench is relied on. What a bench makes that is meant to last (an automation, a script she runs on a schedule) leaves
the bench for the system that owns that kind of thing, and the bench stays for the work that goes on.

An automation finished on a bench goes to one of three homes, which she proposes and the person approves: **Home
Assistant**, when it is simple enough to be reliable there (she reads and writes HA automations); **her own rule
runner**, when it needs more than HA can express, with HA for its triggers and its actions; or **an app of its own
in the cluster**, built through her herdr VM, when it is bigger than a rule. All three stay open to her, and she
chooses after planning it with the person on the bench. Home Assistant is built end to end (below); the rule runner and
the app path are [#156](https://github.com/egg82/ashley/issues/156).

- **A piece is work product with a kind**, and kinds are data (Type Object, `app/ashley/workshop/kinds.json`): a label,
  the longest body, a family, and a body format. `stored`: the body is the content, in Postgres (`document`, `note`).
  `live`: the body is a reference to a source the client shows as it is now (`site`, `video`, `session` and `camera`, below). The format is `markdown`, `plain`
  (shown as typed) or `code` (source, with a `language`; only a code kind has one), and the client renders a body by
  it: a document is Markdown, a note is plain because it is a jotting, so a stray `*` or `#` stays as typed. The kinds and the bench's limits
  (`app/ashley/workshop/workshop.json`) are served at `GET /api/workshop/kinds`, so the client hard-codes neither.
  Rejected: a class per kind, which turns each new kind into code and a migration.
- **A bench's list entry and a piece carry what the Commands say, derived on read.** A bench summary has `piece_count`
  and `last_changed_at` (its last accepted command), and each piece of a read has `changed_at`, `changed_author` and
  `changed_person_id` from the command in its `changed_by`, however old, so who changed a piece never depends on
  `recent`. None of it is stored twice. Rejected: a counter or timestamp column on the bench, which a command could
  forget to keep.
- **A person finds their own benches and pieces by their words** (`Workshop.search`, `GET /api/benches/search`,
  [#256](https://github.com/egg82/ashley/issues/256)). `bench_pieces` is already the current text of every piece
  (title and body, replaced by each Edit), so the full-text index sits on it as a generated `search` column, and on
  `benches.title` the same way: neither needs a command to keep it, and an Undo or Rename moves it with the text.
  Only the owner's own match, in SQL (`owner_id`), so another person's bench and a device's screen (owner null) never
  do; open and closed benches and shelved pieces all count. Only `stored` kinds are searched: a `live` or `large`
  piece's body is a URL or a file descriptor, not words. Rejected: indexing the command log, which holds every old
  version and would find text a piece no longer says.
- **Every change is a Command** (`ashley.workshop.commands`): add, remove, move, edit, run, propose, install, archive,
  restore, undo, rename, cue, point, link, unlink, save, unsave, tick, add_item and surfaced (the choice rows shown to the person, `decisions.md`, "Each choice she
  sets is shown to the person once"),
  frozen records in one
  closed union, each naming who made it, the person or her. One pure function, `ashley.workshop.decide.decide`, judges a
  command against the bench into an accepted change and its effect, or a typed refusal. Every command gets the bench's
  next `seq` and one row in the log, refusals included, so the log replayed from empty through `decide` reproduces the
  bench and every outcome; a piece's id is the `seq` of the add that made it. Her edits go through the same
  `decide` as a person's, so hers are as visible and as undoable.
- **A checklist (kind `checklist`, `workshop.checklist`) is changed one item at a time by `tick` and `add_item`**, which
  name no version of the piece: each is judged against the body as it stands under the bench's lock. An Edit at a version,
  as a facts choice tap makes, would refuse the second of two ticks made at once `stale_base` and could not be undone
  once another item had changed; a tick is undone while its own item is as it left it.
- **An edit replaces the piece's title and body and names the version it was based on**; a stale base is refused
  `stale_base` and nothing is merged. The client reads the bench again and redoes the edit. Rejected for now: CRDT or
  OT merging. One writer at a time per piece is enough until two people (or a person and her) editing one piece at
  once is real, and a merge is then a new `decide` rule rather than a new store.
- **Undo is a command too, and walks back through the bench's commands.** An Undo names an earlier command and applies
  the inverse of its effect while the piece it changed is as that command left it: every later command on the piece
  was itself taken back by a later Undo (or is such an Undo), else it is refused `changed_since`. That also refuses a
  command already undone. The next press names the newest accepted command that is not an Undo and not yet undone
  (`ashley.workshop.undo_walk.next_undo` over the bench's last `undo_window` commands, served as `BenchDetail.undo_next` and in her
  `bench_read`), so pressing Undo again undoes the next-older command, and stops at one that cannot be undone, with
  its refusal (`changed_since`, or `full` when a removed piece has no room on the bench to come back), rather than
  reaching past it. Anyone's command can be undone by anyone: the person's Undo reaches
  her commands and hers reaches theirs. There is no redo: an Undo cannot be undone (`nothing_to_undo`), and the
  client's button never offers one. Rejected: a stored undo pointer or per-screen stack, which drifts when her changes
  or another tab's arrive; a redo stack, which nothing here needs yet; skipping past a command that cannot be undone
  to an older one, which would undo work the person has not seen unwound.
  - **Undo reaches back over a window, not the whole log**, so its cost and reach stop growing with a bench's age. The window is the last `undo_window` commands by `seq` (`workshop.json`, 200), refusals,
    Runs and Undos counted, because a press of Undo is itself a command and spends a slot: a long walk back reaches
    about half the window in changes. `decide` refuses an Undo naming a command with `seq < next_seq - undo_window`
    `nothing_to_undo`, and the read walks only those commands, fetched with a bounded query (`LIMIT`), so both agree on
    where the window starts. Older changes stay in the log and the replay; they can no longer be undone. It has its own
    number, not `recent_commands` (50, what a read shows): that is a display budget, and sharing it would cap a walk
    back at about 25 changes. Rejected: a window counted in accepted changes only, which needs the whole log read to
    find its start. Rejected: a new refusal reason; to her tools and the person an Undo too far back is the same as one
    naming a command that is not an undoable change (`nothing_to_undo` and its hint).
  - **Her changes carry the turn that made them, and "undo that" undoes the turn together.** `By.turn` (the person's
    turn her bench tools were built for, `BenchTools(turn_id=)`) is logged in the command's JSON beside `runner`, so
    no table changes; a change made outside a turn carries none (a person's own, below, carries theirs). The turn's
    group is her commands alone (`person_id` null on the row). `bench_undo` with `whole_turn` true
    names any `seq` of the turn and `Workshop.undo_turn` undoes every accepted command made in that turn, newest
    first, each as an ordinary Undo in one transaction. Runs, Proposes, Cues, Points, Surfaceds, Installs, Undos and
    commands an Undo already took back are not in the group. It is all or nothing: if any command is refused
    (`changed_since`, `full`, `nothing_to_undo` past the window) the transaction rolls back, nothing is undone or
    logged, and every refusal comes back to her by `seq` and reason. Rejected: undoing the commands that can be and
    reporting the rest, which leaves half a turn unwound that the person has not seen; a turn id she types, which
    would be her words, when the turn is read from the stored command.
  - **Her turn's pieces are read from the command log, never stored.** `Workshop.turn_pieces` takes the person turns of a
    bench's talk and returns, by `By.turn`, the sorted ids of the pieces their accepted commands touched (both ends of
    a link). A command since undone still counts, since her line still talks about that piece. The bench's conversation
    serves them as `piece_ids` on her answer turn, the one `runs` and `looks` show under, so a chat draws those pieces
    under her line. No index: the read is bounded by the bench's primary key prefix, as `undo_turn`'s is.
  - **A person's own changes from a chat carry their turn, so they draw under it.** `POST /api/benches/{id}/commands`,
    `POST /api/benches/{id}/files` and `POST /api/benches/{id}/pieces/{piece}/versions` take an optional `turn_id`,
    logged as `By.turn` with the person's command. It must be one of their own turns, in a conversation they took
    part in, of their chat on that bench (`Chats.turn_on_bench`), else `422 refused`. `Workshop.own_turn_pieces` reads
    them as `turn_pieces` reads hers, split on the row's `person_id`, and the chat serves them as `piece_ids` on the
    person's turn itself, where hers go on her answer. Her turn's undo (`undo_turn`) and counted changes
    (`turn_changes`) leave the person's own alone. A file dropped into a chat (`POST /api/chats/{id}/files`) is its own
    turn: the chat's unlisted bench is made as her first `bench_add` makes it (`chat_bench.bench_of_chat`), the drop is
    stored as the person's turn on the chat's thread worded as the file's name, and the piece is added with that turn.
    Rejected: pairing a drop with the person's next message, which would need the logged Add to learn a turn after the
    fact (the log is never rewritten) or an upload held aside until the message.
  - **What started each of her turns is read, joined from the turn and never copied.** `BenchDetail.asks`
    holds a `TurnAsk` per `By.turn` of `recent`, read from `Conversations.turns`: a person's message as its first words and
    its speaker, any other turn as the `Turn.cause` the turn loop stored (`Inbound.cause`, a column of `turns` only a
    turn of the household has); a turn kept before causes were has none. A turn the owner
    may not hear (`history.heard_by`, the rule the history route applies) has no row, so words said privately to
    someone else never leave the database for this route. Rejected: reading the cause back from `DoneAction`, which a
    turn that changed nothing outside has none of and which is pruned; parsing `Turn.source`, whose `wake:` prefix
    names reminders, watches and house events alike.
- **What is not on the layout now but may be wanted again goes on the bench's shelf** (a bench lasts as long as its
  project, so what it holds outgrows `max_pieces`). `Archive` takes a piece off the layout onto the shelf, the pieces
  after it moving up; it no longer counts toward `max_pieces`, keeps its text, version and runs, and takes no edit,
  move, run or remove (`no_such_piece`). `Restore` brings it back last on the layout, refused `full`
  when there is no room. Each is undone by the other through the ordinary undo rules: undoing an archive puts the piece
  back at its old order (or last), refused `full` with no room; undoing a restore archives it again; a change before
  either is `changed_since` until the archive or restore is itself undone. The shelf is served most recently archived
  first (`BenchDetail.shelf`, the bench-tools' `bench_shelf`), and a shelved piece is a `bench_pieces` row marked
  `shelved`. Remove stays for what is not wanted at all. Rejected: a Restore naming its order, which a Move
  after it already does, as its own undoable step; removing straight off the shelf, which would need a Remove whose
  undo returns to the shelf; nothing asks for it yet, so a shelved piece is restored, then removed.
- **Pieces are linked by Commands** (`ashley.workshop.links`): `Link` and `Unlink` name a from piece, a kind and a to
  piece, read in that order (a step `part_of` its plan, a script `depends_on` its config, a draft `version_of` the one
  it replaces). The kinds are data, `link_kinds` in `workshop.json`, served beside the piece kinds at
  `GET /api/workshop/kinds`. `decide` refuses an end not on the layout, a shelved one included (`no_such_piece`), a
  piece linked to itself or an unknown kind (`bad_link`), a link the bench already holds (`already_linked`) and an
  unlink of one it does not (`not_linked`). Their effects, `Linked` and `Unlinked`, undo each other through the
  ordinary undo rules, a later link or unlink of the same link being what makes one `changed_since`. A link is not a
  change of either piece: it leaves their version and `changed_by` alone, so it never makes an edit stale, an undo of a
  piece's change never waits on one, and an undone Add or Remove is undone however the piece is linked. The links are
  rows of `bench_links` (keyed by bench, from, kind and to, with the `seq` that made each) written in the command's
  transaction, and `BenchState.links` holds the same set, so replay from empty rebuilds them. Removing, archiving or
  shelving a piece keeps its rows; a read (`BenchDetail.links`, her `bench_read`) shows only links whose two ends are
  both on the layout, so undoing a Remove or restoring a piece brings its links back with no command of their own, and
  undoing a link reaches it while an end is away. Her `bench_add` takes `links` (kind and to; she cannot know the new
  id beforehand), each made as its own Link right after the Add, and `bench_link` links or unlinks pieces already there;
  both carry her `By.turn`, so "undo that" takes a turn's links back with its pieces. A screen takes no link. Rejected:
  links as a field of the piece's text set by Edit, which would bump its version and make a stale link refuse an edit;
  deleting a removed piece's links, which would leave its undo bringing it back unlinked.
- **Saved is a Command** (`ashley.workshop.saves`): `Save` marks a piece the person wants to find again (the Saved
  panel, #432) and `Unsave` takes the mark off. `decide` refuses a Save of a piece not on the layout, a shelved one
  included, and an Unsave of one on neither the layout nor the shelf (`no_such_piece`); a repeat is refused as a
  link's is (`already_saved`, `not_saved`), not accepted as a no-op. Like a link, a save changes no piece (not its
  version or `changed_by`), so it never makes an edit stale or an edit's undo wait on it; each undoes the other through
  the ordinary undo rules. The saves are rows of `bench_saves` (bench, piece, the `seq` that saved it) written in the
  command's transaction, and `BenchState.saved` holds the same set, so replay from empty rebuilds them. A row stays
  while its piece is removed or shelved, so an undone Remove or a Restore brings the piece back saved; a flag on the
  `bench_pieces` row, as `shelved` is, would be lost with the row a Remove deletes. A saved piece is read as the
  newest version of its chain, walked over `version_of` links on each read (`saves.newest`): of the pieces on the
  layout made as later versions of it, those with no later version of their own, the one made last (highest id).
  Nothing stored follows a new version, so nothing can disagree with the bench. Served as `BenchDetail.saved` and,
  across the person's own benches newest save first, `GET /api/saved` (`bench_id` narrows it to one bench, `before`
  pages). That list leaves out an unlisted bench no chat is on: a chat was filed from it and its saves were carried to
  the project, so each is listed once; its own `BenchDetail.saved` keeps them. Rejected: a separate saved store beside the bench, which could disagree with it and would need its own undo.
- **A piece's version number is derived on read, never stored** (`ashley.workshop.versions`): each piece of a bench
  read carries `version_number`, its place in its `version_of` chain (1 for a piece made from none), and `version_of`,
  the piece it was made from, walked over every `version_of` link the bench holds, so a chain keeps its numbers when an
  older version is removed or shelved. A piece linked `version_of` several is taken as made from the oldest (lowest
  id); a loop stops counting where it would repeat. Rejected: a stored number, which a new version, an unlink or an
  undo would have to keep right. Named `version_number` because `version` is `HealthResponse`'s build string and one
  field name has one type API-wide.
- **A person's edit can make a new version** (`ashley.workshop.new_version`,
  `POST /api/benches/{id}/pieces/{piece}/versions`): the new text is added as a piece of the old one's kind and linked
  `version_of` it, so the old piece never changes. Two ordinary commands, Add then Link, logged and undone like any; a
  Link refused takes its Add back. A large kind's version is made by uploading. Rejected: a new command type, which her
  tools, the log readers and replay would all have to learn.
- **Layout is an order** (`ashley.workshop.model.Place`): the pieces hold orders 0 to n-1, the reading order her
  `bench_read`, the look page and Move earlier use. A move names the new order and the others shift, so every screen
  computes the same arrangement and animates from the old one by piece id. A piece on a device's screen also has a size
  class (`small`, `medium`, `large` or `full`, a share of the row), the one place `Place.size` is set; a bench's pieces
  have none, and pieces stored with one keep it unread. A person may also hold a screen piece: `held` on its Place (a
  column on `bench_pieces`, so in Postgres with the bench). It rides on `Move` (`ashley.workshop.holds`), set, cleared
  or left as the piece has it (`KEEP`, the default, written as the field's absence in the log), so a Move's undo puts
  the whole previous Place back with no effect or undo rule of its own; a bench refuses it `bad_place`. `decide`
  refuses her Move, Remove or Archive of a held piece, and her Undo that would move, remove, hold or release one,
  `held`. Her Move, Add, Remove or Archive of another piece renumbers only the free orders, so a held order never
  shifts, unless a removal leaves it past the last order (or on another held piece's): then it takes the last free
  order, since orders stay 0 to n-1. Someone at the screen moves, pins and unpins through `POST /api/kiosk/layout/moves` as `By.device`: no
  person (the screen's sign-in is the only credential, a voice there is a hint) and not hers. A signed-in member unpins
  from the Devices room. An older pod reads a screen-made command as hers in the log and `last_changed_by` only. Her tools offer no hold, and `screen_read` marks a held piece `held`. Rejected:
  grid cells, which make every move a collision problem across screen widths that order-plus-size leaves to the
  client. The place is its own small value so that Surfaces ([#154](https://github.com/egg82/ashley/issues/154)) can
  own layout later.
- **One transaction per command.** It locks the bench's row, decides against the stored pieces (and, for an undo, the
  stored effect it names), writes the log row and the changed pieces, so commands racing on one bench from any pod of
  either site are decided one after the other. Tables `benches`, `bench_pieces` (the bench as it stands) and
  `bench_commands` (the log, the command and its effect as JSON); every row carries `household_id`.
- **Live says a bench changed, by ids only.** After an accepted command commits, a `BenchChanged` (bench id and `seq`)
  goes to the owner's screens alone; a page showing the bench reads it back. A refusal changes nothing and says nothing.
- **A bench's talk is a conversation whose thread is the bench**, `bench:<id>`: a `brainstorm` conversation through the
  shared turn loop, as web chat is, owner the speaker and its only audience, held answers stored as her turn and
  announced as a `LiveTurn` for that thread. Any channel that can name the thread can carry it later.
- **What was said on a project before chats is one chat of it**, titled as the project is and owned by its owner (migration
  `project_talk`), so the project's page lists it and its results draw under the messages that made them. What no chat made
  (a file added straight to the project, something she put there on her own) is under the page's Results, which lists the
  newest version of everything on it.
- **A bench shows its whole talk, not only the open conversation.** A conversation records the thread it started on
  (`conversations.thread`, written by `for_thread`), so `GET /api/benches/{id}/conversations` pages every conversation on `bench:<id>` through the same
  `history_page` her room's history uses, and the page shows them above the open one under the same dividers
  (`Earlier`). Only the bench's owner reads it, anyone else's id is 404, and a conversation reads by its id under the
  taking-part key. A closed talk is not an empty one: a bench lives for days, longer than a brainstorm stays open.
  What she carries on the bench's next turn is unchanged: the owner's latest turns across conversations, this bench's
  closed talk included, since each was private to the owner. Rejected: a second history route for benches, and
  never closing a bench's conversation.
- **Large pieces live in S3 on both sites' NAS** (family `large`, kinds `image` and `file`; `ashley.files`; each
  site's NAS S3 endpoint, the ones the database backups use). The piece's body is a JSON
  descriptor of its bytes (`ashley.workshop.stored_file`: `sha256`, `size`, `media_type`, `name`), capped by the kind's
  `max_chars`; the bytes are one object, `bench/<household id>/<sha256>`, in one bucket. A write goes to every endpoint
  of the file storage connection's address at once (this site's first) and counts when one took it; a read takes the first endpoint that has
  it; a singleton under the lease (`ashley.files.repair`, every `repair_interval_s`) copies what one site holds and the
  other lacks under the bench and look prefixes, and does nothing while a site cannot be listed. So both sites reach the bytes with no shared mount, and
  an upload made while a site is down is whole on both within an hour of its return. The Postgres row is the index and
  the log; there is no table of copies. Keys carry the household, so the same file in two households is two objects and a
  link to one reaches only its own. The store is a service behind the locator (`ashley.files.store.ObjectStore`, a Null
  Object that raises `StoreUnavailable`, `ashley.files.s3.S3Store` over one endpoint, `ashley.files.mirror.MirroredStore`
  over several, `ashley.files.memory.MemoryStore` for tests), so swapping the store changes only the adapter.
  - **Bytes no piece names are swept** (`ashley.files.sweep`, a singleton under the lease of its own, every
    `sweep_interval_s`): the repair's listing, extended to carry when each key was last written, is compared with what
    benches name (`ashley.workshop.file_references`: large pieces on any bench, shelved included, and those in the last
    `undo_window` commands of a bench's log, since undoing a Remove needs the bytes). A key is deleted from every site
    only when it is unreferenced, younger than `sweep_grace_s` on no site (an upload in flight has bytes before its
    piece), and found so by the pass before too; those findings are the rows of `file_orphans`, not pod memory, so the
    next pass may run anywhere. A refused or failed upload and a removed piece's bytes both end there. A site that
    cannot be listed or deleted from is skipped for the pass; the others go on, and a copy left on a down site is
    deleted once it is back (repair may copy it across first, which only costs one more pass). The references are read
    after the listing, so a piece committed during a pass is seen; what remains is the seconds between that read and
    the delete, which the grace and the second pass make a retry of old bytes' problem alone. Rejected: a second lister
    (the sweep goes through `ObjectStore.listing`, which `keys` is defined by); candidates held in memory, which a
    failover or rollout loses; deleting on first sight, which a put racing the pass would lose. The same singleton also
    expires the kept files of a read, by age alone (`bench-files.md`, "A read that shortens its answer keeps the whole
    of it for her code").
  - Rejected: an NFS PVC per site. It is two unreplicated filesystems, and mounting both sites' exports from each means
    `hard` mounts that hang a surviving site's pods in D state when the other site goes, or `soft` mounts that trade the
    hang for corruption. Rejected: MinIO bucket replication as the mechanism, whose lag shows only when a site is read
    (as the database backups' design notes). Rejected: refusing an upload unless both sites took it, which stops uploads exactly when
    a site is down; the repair closes the gap. Rejected: Postgres `bytea` or large objects, which put files through
    WAL and both sites' replication. Rejected: a table of which site holds which object, which the listings answer.
- **Her tools on a bench are the person's Commands, made by her** (`ashley.tools.bench_tools.BenchTools`, offered only
  on the bench's talk): `bench_read` (every piece with its id, kind, title, version and place, its body cut to
  `read_body_chars` with `body_cut` saying so, and the latest commands by seq), `bench_read_piece` (one piece, a
  window of at most `piece_chars` from an `offset`), `bench_add`, `bench_edit` (with the version she read),
  `bench_replace`, `bench_move`, `bench_remove`, `bench_archive`, `bench_shelf` (the shelf's ids, kinds, titles and
  versions; `bench_read` says how many it holds as `shelved`), `bench_restore`, `bench_undo` and `bench_link`.
  She arranges what she adds in the turn she adds it (order by how a reader takes the pieces),
  tidies a bench that has grown untidy once, and leaves a tidy one alone. `bench_read` gives each piece
  `last_changed_by` (`you` or `person`, from the command it last changed by), and her guidance has her fit her pieces
  around a person's and never move one. The guidance is instruction data (`bench_specs.INSTRUCTIONS`). Rejected:
  a refusal in `decide` for her moving a person's piece, which would make the Workshop judge whose layout it is.
  Each builds the Command a person's route builds, `by` her, through `Workshop.apply`; a refusal comes back as a tool
  error naming the reason (`stale_base`: read again and redo). An edit replaces the whole body, so she may edit only a
  version she read or wrote whole in the same turn; anything else is refused `unread` before the Workshop sees it, and
  a piece longer than `piece_chars` she changes with `bench_replace`: an exact `old` snippet that must occur once in
  the whole body, and a `new` in its place, on a version she has read any window of. It builds an ordinary `Edit`
  from the current body, so the version check, log, undo and replay are the Edit's and there is no new Command. A
  snippet found nowhere or more than once is `bad_arguments` and changes nothing. Rejected: a line or offset range,
  which names a place and silently edits the wrong text when the body shifted or she miscounted, while a snippet
  names the text itself. Rejected: scanning her prose for fenced code to make pieces, since behaviour keys on fields;
  code she writes for the bench goes in through `bench_add` with kind `code` (`kinds.json`, format `code`), her
  choice, and the instructions tell her so. A code kind carries one `language` (`text`); a language per piece would
  need a field on every piece and is not built. Tunables: `app/ashley/tools/bench_tools.json`.
- **A code piece is run by a Run command** (`ashley.workshop.commands.Run`): the piece, the version the runner saw and
  a language the sandbox runs. The person's Run button (`POST /api/benches/{id}/runs`) and her `bench_run`
  (`ashley.tools.bench_run.BenchRunTools`, on a bench's talk while a sandbox is wired) both go through
  `ashley.workshop.run_piece.run_piece`: `decide` judges the Run (`no_such_piece`, `unknown_kind`, `not_runnable` for
  a kind whose format is not `code`, `stale_base`) and it is logged, then the body runs once through the one runner,
  `ashley.runs.once.run_once`, recorded in `code_runs` against that command (and her turn, for hers), and the owner's
  screens are told again when it has ended. A run the sandbox cannot take (a language it does not run, a blank piece,
  a body over `max_script_chars`) is refused before anything is logged, since `decide` does not know the sandbox.
  - **What it gave is shown on the code piece**: each piece of a read carries its latest run (`BenchPiece.last_run`),
    read from `code_runs`, never stored twice; `bench_last_run` gives her the same. Rejected: an output piece added
    by the run, which takes a slot on the bench, is editable text posing as a result, needs an undo of its own, and
    on the next run must either pile up or overwrite a piece someone may have changed.
  - **The files go back in, and no pod keeps them.** A run starts with the files left by the piece's latest run that
    ran to its end (outcome `ran`, any exit code); one stopped, killed or lost part way may have left them half
    written, so it passes nothing on and the one before it still does. They are already within the runs' file limits.
  - **A run is never undone.** Its effect, `Ran`, changes no piece (not its version, place or `changed_by`); Undo never
    names it (the walk passes over it as over a refusal), an Undo naming one is `nothing_to_undo`, and it never makes
    the change before it `changed_since`. Undoing an edit leaves the last run, and the files it left, as they are.
    Rejected: refusing the Undo of a run, which would stop the walk there and strand every change before it.
  - **A piece keeps two runs, and a run goes when a newer one replaces it.** Recording a bench run's result deletes,
    in the same transaction, that piece's finished runs but for its latest run, its latest that ran to its end (the
    one its next run's files come from) and the one just recorded, and logs `runs.pruned` with the bench, piece and count. So a bench's runs stay
    at about two a piece however long it lives, and a removed piece's last two stay with the bench. A run with no result yet is work in flight and is never
    pruned, so two runs pressed close together both keep their results; the one just recorded waits for the next
    finish to go. A run lost with its pod never gets a result and stays, as the "No result recorded" row it is.
    A run asked for by a chat turn is never pruned: it is shown in its conversation and carried in history, and goes
    with its turn (`ON DELETE CASCADE`); nothing deletes a conversation or a bench today. Rejected: a retention job on
    a timer, a second thing to keep running; an age limit, which would drop the files a long-idle piece's next run needs.
  - **It survives its pod as any change does**: the command is logged before anything runs and the run recorded
    before it starts, so a pod that stops part way leaves an accepted Run with no run (it never started) or a run with
    no result (shown as "No result recorded"); neither is run again, and her `bench_run` is a change to the tool loop.
- **A site or video piece is a reference the page frames, its body checked by the server** (kinds `site` and `video`,
  family `live`, `ashley.workshop.embed`). A site's body is one https URL that is not a YouTube or Vimeo page, which is a
  video piece, hers or the person's (no credentials, at most 2000 characters; whitespace
  inside it refuses it, whitespace around it is trimmed and the body is stored trimmed, a whitespace-only body being the
  empty one; a video's `url` field is trimmed the same way, in the stored JSON); a video's is a JSON object `{"url", "start"}`, `start` whole seconds, the field a pointer into the video
  will name; a `start` in the URL (YouTube `t=` or `start=`, Vimeo `#t=`, as seconds or `1h2m3s`) is the start when the
  body gives none, and the body's `start` wins. An Add or Edit of anything else is refused `bad_site` or `bad_video`; an empty body is a draft. The video's
  URL is a YouTube or Vimeo page, shown through the provider's privacy embed (`youtube-nocookie.com`,
  `player.vimeo.com`, an unlisted video keeping its hash) derived from the parsed host and path, or a direct media file by its path suffix; the server
  serves the result as `BenchPiece.video` (`provider`, `url`, `embed_url`, `start`) so the client derives nothing, and
  nothing autoplays. A site is an iframe with `referrerpolicy="no-referrer"` and a sandbox of `allow-scripts
  allow-forms allow-popups`, never `allow-same-origin` and never `allow-popups-to-escape-sandbox`, so a framed
  site cannot reach the page's cookies or storage and a window it opens stays sandboxed too; the cost is that a site reading its own cookies loses them. A provider's player gets
  `allow-same-origin` too (its own origin, a fixed host) and `strict-origin-when-cross-origin`, which YouTube requires.
  Many sites refuse framing and the page cannot detect it, so "Open in a new tab" is always shown. The app sets no
  CSP, so no `frame-src` changed.
  **The server decides whether a site frames, from its headers, and the page shows a card when it does not.** A site
  piece is served as `BenchPiece.site` (`frameable`, `title`); `frameable` is a measured true or false, or null for
  unknown. The first read of an open bench that finds a site address with no measure asks the site once in the
  background through the `FrameProbe` service (`ashley.workshop.frame_probe`, implemented by `ashley.tools.site_probe` over
  the page reader's request, the same request-forgery checks, so the workshop and the API make no request themselves), decides
  from the final answer's status and headers alone (`ashley.tools.frame_policy`: a non-2xx status, `X-Frame-Options` `DENY` or
  `SAMEORIGIN`, or a `frame-ancestors` that names neither our origin (`public_url`), `*` nor `https:`; a
  `frame-ancestors` overrides `X-Frame-Options`, as in a browser), records it in `bench_site_frames` by bench and address,
  and tells the person's screens the bench changed (`BenchChanged` with `seq` 0). An address that gets no answer is
  recorded unknown and not asked again until it leaves the bench and returns; the record is dropped once no piece holds
  the address. Only `false` makes the client show a card (host, the page's title, "Open in a new tab") in place of the
  frame; unknown renders as ever, the frame and the link. Logged as `bench.frame` with bench, piece and outcome. Rejected: reading the
  page's text to guess, or a client probe (a refused frame cannot be told from a slow one); a column on the piece (the
  fact belongs to the address, and the piece's versions would churn); measuring on every read. She makes them with the ordinary piece tools. Rejected: regex over a pasted URL in prose to pick a provider; a `provider` field she
  would have to get right, which the host already says.
- **A session piece is one of the owner's Claude Code sessions, shown as it runs; only its id is stored** (kind
  `session`, family `live`, `ashley.workshop.session_piece`). Its body is `{"source": "herdr", "session": "<id>"}`
  with an optional `"machine": "<label>"`: the owner's herdr bridge (the only source there is), a session id as the bridge
  lists it, and the label of the owner's herdr connection it is on. A body with no `machine` is on the owner's default
  machine, the first made, so a piece made before a second machine was added keeps its meaning. An Add or Edit of
  anything else is refused `bad_session`; an empty body is a draft. She puts one up with the ordinary piece tools, with an
  id from `claude_sessions`. The page shows it by asking
  `GET /api/claude/sessions/{id}/screen` (`ashley.api.claude_screen`), which reads the signed-in person's own bridge each
  time (the session's status and its last `screen_lines`, `app/ashley/herdr/herdr.json`) and answers a state, never an
  error: `live`, `gone`, `not_connected`, `unknown_machine` (the named label is not one of the person's connections), `unreachable` or `refused`. It asks while the piece is on screen and the page
  is visible, again after the answer's `again_ms` (sooner while the session works), and sends the digest of the screen
  it holds, so an unchanged screen comes back without its text; the last screen stays shown, dimmed, when the bridge
  stops answering or the session ends. Nothing is kept between asks, so a pod on either site answers the same, and the
  screen is never stored or logged (`claude.screen` is logged only for an answer that is not `live`, with its state and
  the bridge's reason). The digest is the app's, since the bridge's `revision` counts changes to herdr's agent, not to
  its screen. Rejected: a singleton polling each session on a bench and publishing on Live, which polls whether or not
  anyone is looking and still has each screen fetch the text; copying the screen into the body or a table, which stores
  what a session shows; reading the bench on every ask to find its owner, while the bench's owner is the only person
  who sees it and the bridge is theirs.
- **A camera piece is one of the household's cameras, shown as it is now; only its reference is stored** (kind `camera`,
  family `live`, `ashley.workshop.camera_piece`). Its body is `{"connection": <id>, "camera": "<id>"}`, never an
  address, a token or a picture, so versions and undo carry the reference alone; an empty body is a draft. She puts one up
  with the piece tools when asked, naming a camera as `cameras` returns it, and the person from "Add a link or camera" in
  a chat. It is shown to the bench's own person, and every read asks the Cameras port whether the household still lets her
  look through that camera (`look_cameras`), so a project is no way around that list. A camera taken away or switched off
  reads as one that isn't there; a service that does not answer is said as unreachable. The page reads through
  `ashley.api.camera_piece`, which takes the camera from the stored piece: a live feed where the camera gives one, asked
  about again every `piece_check_s` while it is open and ended when it may not be shown, else a still every
  `piece_still_s` (`app/ashley/live/live.json`). It reads only while the card is on screen, the page visible and the card
  not under its own large view, so each such card holds one feed or one request and nothing else bounds them. A request
  that fails in the page leaves a playing feed open. No frame is stored or logged. `bench_look` draws no camera: it
  names it for `camera_look`. The kiosk draws none. Rejected: a stored frame as the piece's picture, which keeps what
  the camera saw; the page naming the camera it reads, which is a second way past the list.
- **A print piece is one entry of the print queue, shown as it stands now** (kind `print`, family `live`,
  `ashley.workshop.print_piece`). Its body is `{"print": "<entry id>", "queued_at": "<when>"}`, both as `printing_queue`
  answers. The manager keeps the entry after its print ends, so the name survives it; an entry a person removes reads as
  not found, and `queued_at` keeps an id given out again from being taken for the old print. `ashley.tools.print_piece`
  reads the entry through the Printing service on every ask, and takes how far along it is from the printers as their
  cards read them, only while the printer says the print it is on is that entry's (`PrintJob.run`, `Printer.run`): the
  next print on a printer is never shown as this one. The bench's own person sees it
  (`GET /api/benches/{bench_id}/pieces/{piece_id}/print`, `ashley.api.print_piece`). It has no control. An ended print is
  read once each time the card is opened. `bench_look` draws none. Rejected: "what this printer prints now", which names
  no print; matching by file name, which the next copy of the same file would pass.
- **A bench job's card shows the session its Claude Code job runs in**, asked for by the job:
  `GET /api/benches/{id}/jobs/{id}/screen` finds the session and machine on the person's own `bench_jobs` row and reads
  it as a session piece's screen is read, so the job piece's body names no session. Another person's job, one with no
  session and an ended one are the same `not_found`, and the bridge is not called; an ended job's closed tab is
  therefore never shown as a fault. The card asks only while its job is `running` or `blocked`, the card is in view and
  the page visible, one request at a time at the answer's `again_ms`, and a person has at most
  `max_running["claude_code"]` such jobs. A look draws no session: its picture is shown to her, and the lines are
  written outside the household. Rejected: the session id in the job piece's body, which a pod or page of the version
  before refuses.
- **An automation piece is Home Assistant's own automation config, as JSON the code checks** (kind `automation`,
  format `automation`, `ashley.workshop.automation_config`): one object of HA's field names (`alias`, `description`,
  `triggers`, `conditions`, `actions`, `mode`, and `max`, `max_exceeded`, `variables`, `trigger_variables`), each of
  its type, every trigger, condition and action an object, with no `id` (the install owns it). An Add or Edit of
  anything else is refused `bad_automation`; an empty body is a draft. What a trigger or action means is HA's to judge
  when it is written. `AutomationView` reads it as When, Only if and Then, one line per item, with the JSON folded
  under it; the web app has no editor for it. Rejected: YAML text, which code cannot check without HA's schema and
  which turns every edit into a parse; a form, which nothing needs yet.
- **Installing is her Propose and the person's Install, both Commands** (`ashley.workshop.commands.Propose`,
  `Install`). She proposes a piece at the version she read (`bench_propose_install`), with whether it is enabled and
  an old automation to turn off; `decide` refuses `not_installable`, `stale_base` or `incomplete` (no alias, trigger or
  action), and a Propose changes no piece and is never undone, as a Run. The chat's result shows her proposal
  (`BenchView.proposals`, read from the log) with an install button; the person's `install` command names it, and is
  refused `no_proposal` (not this piece's, or installed already) or `stale_base` (the piece changed since). Only a
  person installs and only a person undoes an install: hers are refused `needs_person`, so every write to the house,
  either way, is the person's. Her tools write nothing outside the bench.
- **An accepted Install is carried out on the house after it is logged** (`ashley.workshop.install_piece.carry_out`,
  called by the commands route, which answers once it has ended), recorded in `bench_installs` before its first
  write and again when it ends (`ashley.workshop.installs.Installs`): it reads what HA holds under the piece's id and
  whether the old automation is on, records that, writes the config, turns it on or off as proposed, then turns the
  old one off. A pod that stops part way leaves an accepted Install with no record (nothing was written) or a record
  with no ending (shown as such: check the house); neither is carried out again, and a second carry-out of one command
  writes nothing. HA refusing the config ends it `refused` with HA's own message; HA out of reach before anything was
  written ends it `failed`, touching nothing. A new automation is on for the moment between its write and its turning
  off; rejected: HA's `initial_state`, which forces its state at every HA restart.
- **A piece is installed under one id, `ashley_bench_<bench>_piece_<piece>`**, so its first install is fresh and every
  later one an update of the same automation. An install never writes over an automation under that id that no
  earlier install of the piece wrote (`failed`, nothing written), since a test database's bench shares the id with
  production's. Rejected: a random id kept on the piece, which a later install would have to look up and a race could
  fork.
- **Undoing an install takes it back from that record**, as an `Uninstalled` effect carried out the same way: a fresh
  install is deleted (nothing of it is left behind); an update has the config and on/off state HA had before written
  back; the old automation is turned on again only if the install found it on. An install that wrote nothing has
  nothing to take back. Rejected: disabling instead of deleting a fresh install, which leaves dead automations in
  HA's list for every trial.
- **A shadow run shows when a piece would have fired beside what Home Assistant did**, and HA judges the triggers,
  never her code: a second copy of its trigger and condition language would drift. She proposes it as a `shadow`
  Propose (`bench_propose_install`), and the person's Install of it is the ordinary Install path with the config
  swapped (`ashley.workshop.shadow.config_of`): the piece's triggers, conditions, mode and variables kept, its alias
  marked, its actions replaced by one `ashley_shadow` event (bench, piece and version, numbers only), installed under
  its own id (`ashley.workshop.shadow.id_for`), always on, turning nothing off; the proposal's `turn_off` names the
  automation it would replace, which is recorded and left running. Its install and uninstall records carry a
  `shadow` flag, so the piece's own install state, wake events and writes-before check never see it. A shadow
  changes nothing of the piece, so it never blocks an Undo of an earlier edit, and its own Undo reaches it whatever
  became of the piece since. Rejected: a second installer; evaluating triggers in the app.
- **The shadow job records and ends runs** (`ashley.workshop.shadow_job`, run under the watches lease, which already
  holds the household's HA sockets): it holds `ashley_shadow` and `automation_triggered` events for each household
  with a run (`ashley.home_assistant.held_states.HeldStates.events`), records a `would` firing for the shadow's event
  and a `did` firing for the replaced automation's trigger (`ashley.workshop.shadows.Shadows`, tables
  `automation_shadows` and `automation_shadow_firings`; a firing is keyed by its HA context id, so a retold event
  counts once), and ends each run whose time has come by the Undo of its Install as the person who approved it. The
  end time and the person are rows, so any pod ends a run; the run is recorded before the house is written, so a pod
  that stopped leaves one the job still ends. A run lasts `duration_s` (`shadow.json`); a run keeps its newest
  `max_events` firings and firings older than `keep_s` are deleted by the job's pass. An end the bench refuses (it was
  closed, or the Install is past `undo_window`) deletes the shadow from HA directly by its own id
  (`ashley.workshop.shadow_job.remove`, which refuses any id without the shadow prefix, so it needs no person's
  approval), and a delete that fails is logged and retried each pass until it works or HA has none. Logs name ids and counts, never an entity id or an event's data. Rejected: a watch kind, which wakes her;
  a run recorded only after its install.
- **She opens a bench from the person's own web chat** (`ashley.tools.open_bench.OpenBenchTools`, offered only there,
  the speaker known): `open_bench` with a title of hers, returning the bench's id and the room's path,
  `/workshop/<id>`, which her reply links to. Opening it takes the person's page there, as `move_page` does
  (`ashley.tools.move_page.take_page`, one place a move is made), so the rest of the turn is the bench's: its tools, its
  lead, her reply said there ("A turn that takes the speaker's page to a bench…"). A chat turn has no tools that change
  a bench, so adding to one already open is `move_page` there first, and she never says a bench holds what it does not.
- **A person opens a bench from the list by asking** (a field that asks "What are we making?" implies she answers what is asked). `POST /api/benches` takes an `ask` (the talk's 1 to 4000
  characters), a `title`, or both. An ask is the person's first message in the bench's talk, whole, and she answers it
  in a bench turn that leads, as on a bench she opened herself: the route builds the talk's `Inbound` with `lead`
  (`ashley.api.bench_opening`), which `channels.turn_tools` reads as it reads a fresh `Arrival`, so there is one lead
  and one turn path. The turn runs on its own after the route answers, and the bench's id is its `source`, so a bench
  is one turn. A title alone opens a bench and starts no turn.
- **A bench is named by a Command.** `Rename` (`ashley.workshop.commands.Rename`, her `bench_rename`) sets the bench's
  title, refused `bad_title` when empty or past `title_max_chars`; its effect `Renamed` changes no piece, and Undo
  names the title back (`changed_since` once a later rename stands). A bench opened with only an ask is titled from it
  (`ashley.workshop.provisional.provisional_title`, cut at a word with an ellipsis) until the lead has her rename it
  in her first turn. The person's own rename has no route. Rejected: asking the model for the title in the
  open request, which would make opening wait on a model call; a title column she writes outside the log, which
  would be neither undoable nor on Live.
- **Logs** carry bench, command and piece ids, the command's type, the kind, the author (`person` or `ashley`) and the
  outcome (`workshop.opened`, `workshop.closed`, `workshop.reopened`, `workshop.command`, an install's
  `workshop.install_started`, `workshop.install_finished` and `workshop.install` with its automation id, and her
  tools' `tools.call`); never a title, a body or an automation's config.
- **The bench is in her prompt.** Each turn's moment carries the bench as it stood (`Catalogue.now`). An
  outside-kind piece shows only id, kind and version, so the view never taints. Rejected: bench_read every turn
  (a model step of about 4 s, and a taint whenever a file is on the bench); the view in `stable` (cache churn).

## She reacts to a person's bench change

When a person's commands on a bench stop for a pause, she gets one turn on that bench and may say something or stay
silent (as tldraw's agent is handed the user's changes since its last request). Fits into: Initiative (whether it
goes out), the `wakes` singleton's lease and the shared turn loop (the turn, its inflight row and resume), and the
Workshop's log (what changed); it adds no singleton and no turn path. Rejected: a wake row per reaction, which would
store a debounce the command log already is; a timer per bench in a pod, which a rollout loses.

- **The trigger is derived, not stored.** `Workshop.unseen` finds the open benches where a person's accepted commands
  came after the last she has seen and the newest is at least `pause_s` old (`bench_react.json`); when all of them are ticks and added checklist items it waits
  `tick_pause_s`, judged on each command's type, so working through a list wakes her once at the end. Her own commands, a
  refusal and a closed bench never count. The `wakes` sweep (under the `wakes` lease) reacts to up to `batch` of them,
  so any pod on either site does it, and a killed one loses nothing: the next sweep finds the same state.
- **The last command she has seen is the newest `bench_reactions` record's `to_seq`**, not a column the bench keeps,
  because the same rows bound how often she reacts. It is written once the turn is handed to the loop. Her next
  reaction is handed only the person's commands after it, as `#seq type kind piece` (ids and kinds, at most `listed`,
  with a count of the earlier ones), in the stored household turn; nothing is handed twice.
- **A reaction handed in twice is one turn.** Its `source` is the bench and the last command handed
  (`bench_react:<bench>:<to_seq>`); the turn loop's inflight row makes a killed runner's turn finish on any pod
  ("Work in flight survives its pod"). The turn is `unprompted` on the bench's thread with the owner as speaker and
  `author` `household`; what she is told to do reaches her only as the turn's `note`.
- **A reaction holds like a person's turn**, from the explicit `Inbound.watched` its adapter sets, since the person is on
  the bench's page by construction and watched the work start. Her aside goes out as a held line past `hold_after_s`
  and stays her turn on the talk; the answer is stored after it and, with `says` none, as her staying quiet,
  which hides only that turn and the household turn it answers, never the aside. It is stored (`later_by` `turn`), so
  nothing is queued. Other wakes keep never holding.
- **Reply or none is `Reply.says`**, decided by Initiative, never read from her text. None stores her staying
  quiet, and a page leaves that turn and the household turn it answers out (`ashley.conversations.quiet.shown`), and the
  list of conversations counts only what a page shows, so a conversation holding nothing else is not listed and
  nothing appears in the talk. A reply is an ordinary turn on the bench's talk.
- **At most `max_reactions` per bench in `window_s`**, in code (`bench_reacts.wait_s`) over the records in the window; a
  capped bench waits, its changes unseen, and is reacted to once one record leaves the window. Records older than
  `keep_s` are deleted when the next is written, the newest always kept.
- **Logs** `bench_reacts.done` with the bench id, how many commands were handed, `reply`, `none` or `pending`, and the
  duration; `bench_reacts.capped` once per wait; `bench_reacts.deferred`, `bench_reacts.refused`; never a piece or a
  message.

## Her bench's text is checked for what editing left stale

Her notes rot: each whole-body edit kept the old text and bolted the update on (one note grew from 1.3k to 4k characters
over nine edits), a header was pasted in front of the list it introduced, and two pieces went on saying a thing was
still not found after another piece had found it. She had the text in context each time, so the cause is method, not
memory. Two changes, neither of which decides anything for her. Fits into: the Workshop (the
text it holds), Inference (a new task, as `memory_judge` is), and the reactions' shape (a trigger derived from state,
the last-seen recorded); it adds no singleton and no Command. Rejected: a model that rewrites or deletes the text
itself, since she is the judge and the checker is cheap and sometimes wrong; a rule that caps a note's growth, which
treats the symptom.

- **The guidance says it once** (`ashley.tools.bench_specs.INSTRUCTIONS`): a note holds the current state, and an update
  rewrites the section it changes and drops or moves what it supersedes.
- **A cheap model points at passages** (`ashley.tidy`, task `bench_tidy`, flash-lite first with haiku as the fallback: on one bench's notes flash-lite flagged the stale "not found" lines in every run and haiku in none). It reads the
  bench's text pieces (`tidy.json` `kinds`: note, document, code, model, facts; never a page she is reading, a
  site, a video or a file) and replies in structured fields, `{piece_id, kind, quote, by_piece_id, why}` with `kind` one
  of `superseded`, `contradicts`, `debris`, `duplicate`. Code keeps a finding only when its piece was sent, the quote is
  in the body the model saw and within the bounds, and it is not a repeat; invented quotes are dropped and counted.
  The prompt is bounded by `max_piece_chars` per piece and `max_total_chars`, most recently changed first.
- **When it runs:** after a turn on a bench, apart from the reply (`ashley.channels.bench_after.tidy`, a background task like the memory
  act, never awaited). It asks the model only when a text piece's version differs from what the last finished pass
  recorded (`bench_tidy.versions`), so a move, a site piece or an unchanged bench costs no call; a person's edit
  counts at the end of the next turn. One pass holds a bench at a time (`Tidy.begin`, `lock_s`, across pods and sites); the
  versions are recorded only when a pass finishes, so a pass lost to a restart, a model out of reach or a pass already running
  is simply made up by the next turn's end. Rejected: a sweep singleton for these pointers, because the end of the turn already marks the moment and
  a pointer she must verify gains nothing from being found on a bench nobody talks on; running before her reply, which would delay it.
- **Links on an idle bench are proposed by a sweep and made when the bench is opened** (`ashley.channels.link_sweep`, lease
  `bench_links`). A bench nobody has used for `link_idle_s`, with at least `link_min_pieces` text pieces and
  `link_unlinked_share` or more of them in no link, is read once after each use by the model of her bench turns (task
  `bench_links`, routes `like` `brainstorm`: nobody reviews what it proposes, so it is not the pointer's cheap model). Each
  proposal (`piece_id`, `other_piece_id`, link kind, `why`) is a durable `bench_findings` row of kind `link` and the bench is
  not changed. Opening the bench (`GET /api/benches/{id}`) runs `ashley.channels.link_apply`: the unsettled proposals are claimed by one
  statement, so two openers make them once; a household turn on the bench's talk says what was linked and why
  (`Cause("bench")`), and each link is made as hers in that turn, so the stage log shows one change and `undo_turn` takes
  it back whole. A claimed proposal stays, settled, so a link the person undid is not proposed again. They are never in `to_check`.
  The sweep does the reading while the bench is idle and opening is the moment that counts; a turn is not waited for.
- **Findings are durable** (`bench_findings`, keyed to the bench) and wait for a next turn that may be days away. A finished
  pass replaces the bench's open findings; a dismissed one stays, unseen, so the same passage is not pointed at again while
  it stands. Findings older than `keep_s` are deleted when the next pass writes.
- **She is offered them at the start of her work, in `bench_read`** as `to_check` (at most `shown`, oldest first, each with
  `id`, `piece_id`, `kind`, the exact `quote`, `other_piece_id` and a short `why`), with one line of tool guidance: check
  each against the pieces, fix the right ones with an ordinary edit (undoable and logged like any), and `bench_dismiss`
  the rest. A finding whose quote is no longer in its piece is deleted at the next read, so an edit by her or by the person
  clears it; a dismissal marks it. Rejected: putting them in the system prompt, which would change it under a cached prefix
  and go stale mid-turn as she fixes them.
- **Logs** `tidy.pass` with the bench id, outcome (`unchanged`, `busy`, `ok`, `unavailable`, `refused`, `bench_gone`),
  pieces sent, findings kept per kind, findings dropped and duration; the tool call lines carry the finding id. Never a
  quote, a reason or a piece's text.

## A chart is numbers she writes, drawn by the client

**Decision.** A piece of kind `chart` holds its type, axes and series as JSON (`workshop.chart`, limits in
`chart.json`); code refuses any other body (`bad_chart`) and the client draws it as SVG at the card's width. A missing
value is null and stays a gap. She writes numbers as a chart, never as a Mermaid chart.

**Why.** A Mermaid chart is a picture scaled to fit: its labels cannot be read on a phone, and no value in it can be
read. A chart library would add a dependency for three forms.

## An interactive piece is her page, sealed in two frames

**Decision.** A piece of kind `interactive` is one HTML page with its style and script inline (`workshop.interactive`,
its length in `kinds.json`). The client frames one fixed document, served with no data under `default-src 'none'` and
`sandbox allow-scripts` (`ashley.web.static`), hands it the page by postMessage, and that document runs it in a second
sandboxed frame after a prelude that removes WebRTC and WebTransport. A page written in a turn that had read outside
words is marked (`outside`) and starts only when a person says so; the mark stays for good, as every other piece's
does. A job's worker carries no mark, so it cannot make one.

The server refuses a page with a `<link>` or `<iframe>` tag, read by the standard library's parser, and the frame turns
DNS prefetch off ahead of her page.

**Why.** A control that changes a result cannot be drawn from data alone without the server knowing every formula. WebKit
connects for a static `preconnect` link and Firefox looks up a plain link's host, both with no script, and a nested
frame's document gets neither the prelude nor the prefetch setting. 33 ways for a page to reach the network, navigate
or load something were run against the card and the served frame, with every name lookup recorded:

| Browser | Got out of an unsandboxed frame (the control) | Refused by the server | Got out as built |
|---|---|---|---|
| Chromium | 25 of 33 | 6 | WebRTC from a frame the script makes: with `srcdoc`, or a `javascript:` address |
| Firefox | 28 of 33 | 6 | WebRTC from a `srcdoc` frame the script makes |
| WebKit | 30 of 33 | 6 | WebRTC from a `srcdoc` frame the script makes; a lookup for a link the script makes; a `<link>` hidden inside an SVG `<style>` |

The `<link>` check catches an ordinary page's link, not one hidden from that parser on purpose. What still gets out takes
a page written to get out, and what it could send is what is already on that page. A way the control did not get out in a
browser is not shown to be stopped there: Chromium showed no lookup for a `dns-prefetch` link or a plain link, and
WebKit none for a plain link.

A loop that never ends freezes Ashley's tab in Playwright's Firefox, WebKit and headless-shell Chromium, and not in its
full Chromium, which gave the frame a process of its own. Nothing can stop such a loop from outside, so a page is written
down in the browser as it starts and struck off once it has run for two seconds; one still written down when the client
next loads waits for a tap, and the chat holding it opens.

**Rejected.** Sliders and formulas described as data, with no script: it closes the last gap and draws only what was
planned for. One sandboxed frame with a "no network" policy: the page could still send itself to another address.

## A capture is a file's samples, reduced by the server

**Decision.** A piece of kind `capture` shows a logic trace or a waveform. Its body (`workshop.capture`) names the file
piece the samples are in and never holds them; a sample rate, labels and units may be added, and fill only what the file
leaves out, which the answer marks as given. `GET /api/benches/{id}/pieces/{id}/capture` streams the file and reduces the
window asked (`workshop.captures`): a stretch of time keeps its first and last change, how many there were and the level
after, or its lowest and highest value, so a pulse narrower than a pixel is still told. A unit or a time base nobody states
is told as unknown, and a file that breaks its format shows what came before the break.

**Formats.** VCD (IEEE 1364; one-bit and real variables, a wider vector counted as left out), the CSV `sigrok-cli` writes
(libsigrok `src/output/csv.c`), and Keysight's XY-value CSV (Infiniium help, "Waveform Files (XY Values) (.csv)"). A
Miniware DS213's CSV is not read: no published layout was found. A run rewrites any other file as a VCD.

**Bounds.** `captures.json`: 64 MiB, 15 s a read, one read at a time in a pod, since parsing shares the process that
answers people. On a loaded host a busy trace read at 5 to 9 MiB/s and a quiet one at 40, and a first read passes over the
file twice, so a large busy file can answer `too_slow`. A window reads the file again from its start, so the page asks for
one once a zoom or a drag has settled, and one at a time per card.

**Why not a chart.** A chart's body is numbers she writes, at most 50,000 characters; a trace is millions of samples, and
copying some of them into a body would lose the glitch it was taken to find.

**References.** A piece id, which only a `file` piece on the bench satisfies (`bad_capture`); filing a bench renumbers it, and is
refused when the file piece is gone, as for a facts piece's citation. Rejected: the file's hash, which she never sees and the
object sweep would not count as a name.
