# Connections and the ledger

A household's links to services outside her, the model providers' keys among them, and the ledger her money is read through.

## A household connects its own services

A household's links to services outside her are Connections (`ashley.connections.connections.Connections`), each a kind,
a label, a base URL and a secret, addressed by its id: Sure, the household's finance app, and Home Assistant, its house (a code host is a person's own, below).
Any person of the household adds, replaces and removes one in the connections room (`app/ashley/api/connections.py`):
there is no household admin role, and each household service's own tenancy is the household (every member's Sure key sees the
same family's accounts; one HA is the one house), so a key per person would add setup and no privacy.

- **The secret is sealed at rest** with AES-256-GCM under the app's one key, `CONNECTIONS_KEY` (the secret
  store's `ashley-connections`): a version byte naming the key, a random nonce, and the household and kind as
  associated data, so a sealed value copied to another row does not open (`ashley.connections.sealing`). It is never
  on the wire back and never logged. Without the key nothing can be added or read, and the room says it is not set up.
- **The connections key rotates in place.** A key is written `N:<base64>` (N from 1 to 255; no prefix is 1, the
  key every row was sealed under before a rotation) and the version byte of each sealed value names the key that
  made it, so rows under two keys open side by side. `CONNECTIONS_KEY` seals; `CONNECTIONS_KEY_OPENS` is a second key
  the process opens and never seals under. The singleton `reseal` (lease `reseal`, started while the second key is
  set; `ashley.connections.reseal`) seals every value in `ashley.connections.reseal_columns.SEALED` again under the
  current key, in batches of fifty rows each its own transaction, reading only rows not already under it, so a pod that
  dies mid-pass loses nothing and the next holder carries on. A row is written only if it still holds what the pass
  read; a value that opens under neither key is left as it is, counted and logged by row id. Both sites read one
  secret, so a rotation is three deploys of it: `CONNECTIONS_KEY` unchanged and `CONNECTIONS_KEY_OPENS` the new key
  (every pod can open it before any seals under it); then the two swapped, the new key current and the old one the
  second, until a pass logs `reseal.finish` with `unsealable=0`; then `CONNECTIONS_KEY_OPENS` dropped. Rejected: one
  "previous key" variable, whose single deploy has a pod seal under a key the pods not yet rolled cannot open; a
  re-seal that stores its own progress, which the rows already say.
- **The deployment's own secrets are rows it makes for itself**, not connections: the key that signs file links and
  her Web Push key pair (`ashley.connections.deployment_secrets`). No outside service holds them, so there is nothing to
  check a value against, and no person edits them: a replaced VAPID pair orphans every browser's subscription and a
  replaced link key breaks every live link. Each is a row of `deployment_secrets` (the pair as one value, so no race can
  split it), sealed under `CONNECTIONS_KEY` bound to its name. Every pod settles them at start (`ashley.wiring_secrets`):
  a row wins; with none, the env's value (`FILES_LINK_KEY`, `VAPID_PUBLIC_KEY` and `VAPID_PRIVATE_KEY`) is written, and
  with neither a fresh one from the system's CSPRNG, a P-256 pair for push. The write is `ON CONFLICT DO NOTHING` and is
  read back in the same transaction, so pods starting on both sites at once all keep the value written first, with no
  lease. Until a pod has settled (the database away, a row this key cannot open: logged and retried) the env's values
  answer; the push singleton and browsers' subscriptions start once it has. Without `CONNECTIONS_KEY` the env's values
  are all there is. Rejected: a `deployment` connection kind, which would offer the room's replace and remove, and a
  check, for values only she holds; one row per VAPID key, which two pods could fill from two different pairs.
- **A connection is stored only after the service answers with it**: the kind's one authenticated read (Sure's
  accounts, Home Assistant's `GET /api/`, a code host's `GET /user`). A refusal says why (`bad_url`, `key_refused`,
  `unreachable`, `wrong_service`), in the kind's own words, and stores nothing. Sure's address is https; Home Assistant's may be http, since most are
  served on the household's own network with no certificate (`http://homeassistant.local:8123`, say). No redirect is
  followed, since one would carry the key wherever it points.
- **Her money tools are offered only where the reply reaches the speaker alone**
  (`ashley.channels.audience.owner_alone`): the channel names the speaker, its audience is `owner`, it is not shared,
  and no device's screen shows the thread. A person's web chat, their bench talk and their Discord DM qualify; a
  satellite, the hallway tablet and a household's Discord channel never do, voice match or not.
- **She reads, and sets a transaction's category**, through the Ledger (below; Sure's REST API behind it) with `ashley.tools.money.MoneyTools`: accounts, transactions by date,
  account, category, words and type, categories, and net worth, and `money_categorise` (below). Each answer is compact, capped
  (`app/ashley/tools/money.json`) and marked `cut` when Sure holds more. Each answered read moves the connection's
  `checked_at`, which the room shows. So does an answered read of any kind: Sure's in `SureLedger`, a code host's in
  `RoutedCodeHost` (the `Access` carries its connection id), Home Assistant's on each JSON response of its client and each WebSocket command it answers successfully
  (`ConnectedHomes`; a rejected or refused command records nothing), all through `ashley.connections.answered.record`. Each is one write by primary key, with no
  throttle, since consecutive reads must each move it.
- **Everything that touches a house asks for its household's** (`ashley.home_assistant.homes.Homes`), with the
  household it already holds: her house tools and the look-up's places near the house, built once per household's
  Home and kept while its connection is unchanged (`ashley.tools.everyday.Everyday`), presence, room speakers, the
  hallway tablet's controls and a bench's automations. A household with none has no house tools, presence unknown and
  room speakers that fall back to the satellite. Each call reads the connection, so a replacement on either site is
  seen on the next one; while the connections cannot be read, the last client seen goes on answering.
- **The kinds are the adapters' to declare** (`ashley.connections.kinds.ConnectionKind`, registered in
  `ashley.wiring.CONNECTION_KINDS`): a name, who may hold it (`holders`), the address rule (schemes, or one fixed address),
  the field that carries the secret, the check, the refusal texts, the panel's words and `most`. The routes are
  `POST /api/connections` (a new one, naming its kind and label) and `PUT`/`PATCH`/`DELETE /api/connections/{id}`
  (replace the address and secret, rename, remove); a body is typed by secret shape (`api_key` or `token`). A kind
  nothing registered is 404, and a body carrying the other field than the kind's is 422. A connection the signed-in
  person cannot see (another household's, or another person's code host) is 404, never 403. `GET /api/connections` serves the
  kinds, so the panel renders what the server offers. Refusal reasons are service-neutral (`wrong_service`), the
  service's name being in the text.
- **The `connections` table does not list kinds.** It has no check on `kind` and none tying `person_id` to the code
  hosts: the registry is the one list, and a copy in the table would be a second a new service must migrate. The service writes only registered kinds, refuses to read a row whose kind is gone
  (`ConnectionsUnavailable`), and a secret is sealed bound to its household, kind and person, so a row moved under
  another does not open. Rejected: a migration that rewrites the check from the registry, which would run per release
  and still lag a deploy that adds a kind.
- Rejected: `Tools.catalogue(household)` and `Tools.call(household, ...)`. Every source and wrapper would change for
  the one source that needs a household, and the turn already composes per-household sources (`turn_tools.for_turn`).
- Rejected: a Home Assistant client made per turn. The house tools' catalogue is cached per Home (`HouseTools`), and
  rebuilding it costs a turn several round trips.
- Rejected: a key per person in OpenBao. Sure's data is the household's either way, and only the admin can write
  OpenBao, so no one could connect their own household.
- Rejected: Sure's MCP server for reads. `/mcp` refuses an API key and asks for OAuth with scope `read_write`, more
  than reading needs.
- Rejected: refusing private or internal base URLs. A household's own services resolve to private addresses on
  split-horizon DNS (a Sure instance on a public name can resolve to a home-network address from her pods), and the caller is a
  signed-in member of that household.
- **How many connections of a kind one owner may hold is the kind's `most`, one for every kind but herdr.** Most
  cases looked at are another kind (Gmail beside Proton, GitHub beside a local GitLab) or a resource inside one
  connection (a person's mailboxes or calendars). herdr is four: each of a person's machines (her VM, a workstation,
  a laptop) runs its own bridge, and four covers those with one to spare. A herdr connection's label is its machine's
  name, and every caller goes through `ashley.herdr.machines`: a tool names the machine by label (required when the
  person holds several, and a label that is not the person's own is refused `unknown_machine`), a watch or focus read
  looks across all of them, and a caller that names none (a bench job, a piece with no `machine`) gets the first made,
  which stays the same when a machine is added. A connection is addressed by its id and carries its owner's label (at most 40 characters,
  unique per owner and kind) and, for a kind that `takes_description`, the owner's own sentences about what it reaches (`Connection.description`, edited with the label), the owner being the household or, for a personal kind, the person. Adding past `most`
  is 409 `too_many` and a taken label 409 `label_taken`. A second account of one kind is that kind's `most`
  raised and its tools asking which one by label; storage, routes, the room and the service need no change.

- **A code host is a person's own connection, not the household's.** `gitlab` and `github` rows carry the person
  (`connections.person_id`, set for those kinds), so a household holds one of each per person,
  and a person lists, opens and removes only theirs (the service takes the person and shows a connection only to its
  owner; their secret is sealed bound to them as well). What she reads is what that person's token reads, as the herdr
  bridge will be per person. The token is a personal access token the person makes: GitLab `read_api` and
  `read_repository`, GitHub fine-grained with read-only Contents and Metadata. Rejected: one app token over all of
  one person's projects, which would show their repositories to whoever in the household asks.
- **She reads a code host through a neutral port**, `ashley.codehost.host.CodeHost` over `Project`, `Entry` and file
  bytes, with an adapter per forge (`ashley.codehost.gitlab.GitLabHost`, `ashley.codehost.github.GitHubHost`); swapping
  or adding a forge changes an adapter only. The port has no call that writes, so no adapter can. Her tools
  (`ashley.tools.code_host.CodeHostTools`: `git_projects`, `git_tree`, `git_read_file`, and on a bench
  `bench_add_from_git`) are offered only where the reply reaches the speaker alone and only to a person who connected a
  host; a file or a whole snapshot (a zip) reaches a bench as her file piece. Sizes and counts are data
  (`app/ashley/codehost/codehost.json`); logs carry forge, call, project, status and byte counts, never a token, a path
  inside a project or content. What names a project, path or ref is checked structurally before any URL is built
  (`ashley.codehost.addressing`): a GitLab numeric id or `group/.../name`, a GitHub `owner/repo`, no dot, empty or
  hidden-separator segment, each segment percent-encoded, so a request stays under the forge's API prefix; the tools
  refuse a bad `project` as a tool error and the adapters refuse it again (`not_found`, logged `codehost.refused`).
  A GitHub directory read as a file, and a `host` the person has not connected, are failures, not content or an
  empty list.
- **A cut is always said, and a long file is read in pages.** The tool loop never drops the end of a result silently:
  the model reads a leading marker with the characters shown and the total (`ashley.tools.cut`), because a cut
  mid-JSON loses any flag at the end and "it is not in the file" is then a false answer. `git_read_file` takes a
  `start` and returns `total_chars` and `next_start` (null at the end); each page is the most text whose whole result
  fits the smallest `max_tool_result_chars` of any kind (it is offered in voice commands too), measured on the
  serialized result, so the loop never cuts it. `claude_read` fits the end of the screen the same way. Rejected: a fixed `read_chars` setting, which has to be kept under
  the cap by hand; wrapping a cut result in JSON, which escapes the head
  and wastes the budget.

### A household switches each port of a connection on or off

What a connection supplies is the ports its kind declares (`ConnectionKind.ports`), and a household turns each off on that
connection in the connections room's settings page, a switch per port. A port switched off is as if that connection did not
implement it: `ashley.connections.ports.opened_all` skips it, and every consumer reaches ports only through that, so no
consumer checks a switch itself.

- **Stored as a connection setting, the key `ports_off`** (`ashley.connections.settings.PORTS_OFF`): the ports the household
  switched off, a list of port names the kind declares. Nothing stored is every port on, so rows that exist today change
  nothing, and no migration was needed. The setting is derived (`ConnectionKind.configurable`: `settings` plus the switches)
  rather than declared by each kind. Its `decides` is `ports`, a person-written class: switching a port on widens what she
  can do, so it goes through the settings writer like `taint` and `tier` settings, which only the member route imports.
  Her tools can never switch a port.
- **Which kinds have switches:** those a household may hold that are not `deployment` kinds (`ConnectionKind.switchable`).
  A deployment kind configures the whole deployment, wired by port at start, and an admin-only row that a switch could
  silently disable (a model provider's key, the object store) is not a household's choice. Only a household's own
  connection has the page, so a person's own connection (their mail) has none.
- **Each port states its combine rule as data** (`ashley.connections.model.PORTS`; a test holds it to every `Port`).
  `one`: the first connection in the kind registration order that serves it, and `opened_all` returns that one alone;
  `combine`: every connection that serves it. `house`, `automations`, `ledger`, `printing`, `stock` (Spoolman before
  Bambuddy, because both carry the same data) and the deployment's `search`, `chat`, `files` and `voice` are `one`;
  `code_host`, `herdr`, `mail` and `inference` are `combine`, which is what their callers already did.
- **Home Assistant declares `house` and `automations`.** `house` off: her house tools are not offered, as for a household
  with no house. `automations` off: `house_change` and `house_confirm` and the bench's automation tools are not offered,
  and `house_change` refuses if called (`Homes.writes_automations`). Automations are written through the house, so they also
  need `house` on. Installing an automation a person has agreed to on a bench is the person's act and is not gated.
- Rejected: a switch table of its own beside the settings, which would duplicate the compare-and-set, the change log and
  the person-only write path. Rejected: a rule per port in code, which is the "system in hiding" the table avoids.

## Calendars are read through a neutral port

Her calendar tool reads `ashley.calendars.calendars.Calendars`, never Home Assistant: neutral records
(`ashley.calendars.model`: `Calendar`, `Event`, `Agenda`) whose fields are documented in calendar terms. Home Assistant is
the first adapter (`ashley.home_assistant.calendars.HaCalendars`, the only code that reads its field names), behind
`ashley.calendars.routed.RoutedCalendars`, which sends each connection to the adapter of its kind and combines the answers.
This is the Ledger's and Printing's shape, and only reads exist.

- **The `calendar` port is `combine`** (`ashley.connections.model.PORTS`): every connection that serves it and that the
  household has not switched off is read, and each calendar names its `source` and connection. A source that fails is named
  in `Agenda.unread` and its calendars and events are absent, so one service being down never reads as an empty day and
  never hides the others. Home Assistant's kind declares `calendar` beside `house` and `automations`, so it has a switch;
  the adapter reaches the house through `Homes`, so `calendar` also needs `house` on (as `automations` does).
- **Visibility is data on the calendar** (`Calendar.visibility`, `ashley.hearing.Visibility`), as `memory.md` has it for
  source data: `shared`, or `discreet` for a calendar the household lists in Home Assistant's `discreet_calendars` setting
  (a person-written `taint` class setting, since removing a calendar from it widens what she may say). Her tool's instructions
  say a `discreet` calendar is answered about only when asked, never volunteered. A Home Assistant calendar has no
  owner; Google's belong to a person, so one they keep is `private`. `members` is not produced.
- **A calendar its owner keeps goes through the resource gate** (`mail.md`, "Who holds a connection, and who sees what it
  reaches"), like a mailbox. `Calendars.connected` and `agenda` take the turn's `Use`; for a connection kind in
  `RoutedCalendars`' `listed`, `ashley.connections.ports.reached` asks `ConnectionResources.usable` which calendars the turn may
  read, and one with none is not asked and not named in `unread`. A kept calendar is `private`, a shared one `shared`.
- **A turn that acts with nobody there reads shared calendars alone** (`ashley.channels.audience.calendar_use_of`). A watch,
  reminder or wake rule armed with tools replies to its person alone, but its tools can write a household to-do list, show
  on a screen or remind someone else, so its turn, and a tool watch's own checks (`Watch.acts`), never see a kept
  calendar. Giving tools to a live tool watch ends it and starts another, so its old baseline is not told to the turn.
- **What a connection reaches besides its mailbox is listed by `ashley.connections.listers.ResourceListers`**, each kind read
  and stored by itself, so a calendar read that fails leaves the mailbox and the stored calendars alone.
- **One tool, `calendar_events`**, replaces nothing: before it she read calendars only through `house_ask` with
  `calendar.get_events`, which stays for what the house tools answer. It takes `from` (a day, the household's today unless
  given), `days` and one `calendar` id, reads in the household's own zone, and returns the calendars read and the events
  soonest first, `cut` when more matched than `events_max` (`app/ashley/tools/calendar.json`). It is `outside=True`: an event's
  title and place can be written by whoever sent an invite. It is offered to any known speaker in any chat, as the house's reads
  are, and to a household with no calendar source it is not offered.
- **Calendar watches read this tool**, not `house_ask`: a watch's `read` names `calendar_events` with fixed arguments (`days`),
  the `path` `events`, and tracks `title` and `start`, so a watch needs no calendar knowledge of its own and sees every source.
- **The kiosk's glance is not on the port yet.** It reads `senses.calendar.Calendar` over the calendars of the
  `glance_calendars` setting, through the same parser as the adapter and honouring the `calendar` switch; it moves when the
  glance should show a second source.
- **An event belongs to every window it overlaps** (`EventSource.events`): it starts before the window ends and ends
  after it begins, so "what's on today" holds the trip already under way. One that ends as the window begins is out, an
  all-day event's `end` is the day after its last, and one with no end counts by its start. A reader never files such an
  event under a day before its window: the tool marks it `began_earlier`, the kiosk's glance shows it under today with no
  start time, with "Until" and the time when it ends that day. Home Assistant's `get_events` already answers this way; Google's adapter filters to it.
- **Google's calendars are resources of the Google connection** (`ashley.calendars.google_calendars.GoogleCalendars`, in
  `RoutedCalendars`' `listed`), listed and shared apart from the mailbox. The consent asks `calendar.readonly`; a
  connection made before it shows the scope as missing until its person reconnects, and one without it lists no calendar
  and is asked for none. A calendar Google shows only as free or busy is not listed.
- **A calendar two connections of one kind reach is read once**: on the first connection where it is shared, else the
  first. When that copy answers 404 it is not retried on the other.
- **A calendar Google answers 404 for is left out** of the read's calendars and events, and logged `calendar.gone`. When
  every calendar asked of a connection answers 404, or any one fails another way, the connection is `unread` as a whole.
- Rejected: a calendar tool per source, which is the "system in hiding" the port avoids. Rejected: moving `glance_calendars`
  onto the port's own setting in this change, which would reshape the kiosk's panel.

## Weather is read through a neutral port

The screens read `ashley.weather.weather.Weather`, never Home Assistant: neutral records (`ashley.weather.model`:
`Forecast`, `Hour`, a closed `Condition`), with Home Assistant the first adapter (`ashley.home_assistant.weather.HaWeather`)
behind `ashley.weather.routed.RoutedWeather`. It is shaped as Calendars are, and only reads exist. Another source (NOAA,
Open-Meteo) is a kind that declares the port plus one registration.

- **The `weather` port is `one`:** a glance shows one forecast, the first connection in kind registration order.
- **A person picks the entity** in Home Assistant's `weather_entities` setting (`plain`); the first listed is read and the
  Connections page lets one be picked. With none picked there is no weather line. Picked and unreadable says so, and a
  word the port does not know is no condition rather than the nearest one.
- **The glance reads it beside its other sources and gives up after `WEATHER_WAIT_S`.** A reading carries when it was
  read, and a screen shows an old one with its time and no forecast.
- **No tool.** She already reads weather through `house_ask`.

## To-do lists are read and changed through a neutral port

Her to-do tools use `ashley.todos.todos.Todos`, never Home Assistant: neutral records (`ashley.todos.model`: `TodoList`,
`TodoItem`, `Board`, `Change`). Home Assistant's `todo` entities are the first adapter (`ashley.home_assistant.todos.HaTodos`,
the only code that reads its field names, over `todo.get_items`, `todo.add_item`, `todo.update_item` and `todo.remove_item`),
behind `ashley.todos.routed.RoutedTodos`, the Calendars' shape with changes added.

- **The `todo` port is `combine`** (`ashley.connections.model.PORTS`): every connection that serves it and that the household
  has not switched off is read, each list naming its `source`, and a source that fails is in `Board.unread`. Home Assistant's
  kind declares `todo`, so it has a switch; like `calendar` it needs `house` on.
- **A change goes to the connection that holds the list**, found by the list's id; an id no serving connection holds is
  `NoSuchList`, and a source that fails answers `TodosFailed` rather than reading as done.
- **Her change is her own, not an `asks` change.** `outside-words.md` ("Tiers") already puts list items at `runs` and
  `tiers.json` gives `todo.add_item` and `todo.update_item` `runs`; `asks` is for records the household relies on that no
  reading of its words should change (money categories and notes), and a list item is undone by the next edit. `todo_change`
  is `runs` for `add`, `done` and `reopen`, and `judged` for `remove` (an argument rule in `tiers.json`), as a delete is
  elsewhere. Nothing in `homes.md` makes list changes proposals.
- **Two tools: `todo_lists`** (lists and the items asked for, `open` unless `status` says otherwise, `cut` past 200) **and
  `todo_change`**. `todo_lists` is `outside=True` for every list, because anyone who may add to a list can write item text
  and the port holds no per-list record of who does; `house_ask` with `todo.get_items` keeps the narrowing by the
  household's `household_reads` for a list only the household fills. `todo_change` is not outside: its result is its own
  confirmation. Both are offered to any known speaker in any chat, and to a household with no to-do source neither is.
- **The hallway tablet shows one list a person picks** in Home Assistant's `glance_lists` setting (`plain`, empty until
  then; the first listed is read): the `todo` screen piece, and the fixed page once one is picked. The glance carries its
  open items as plain text, at most `channels.kiosk.glance.MAX_ITEMS`, with how many are left out, and never who added
  one. Only a connection the household holds is read, so a person's own lists never reach a shared screen. None picked,
  not connected, unreadable (a list gone from its service included) and empty are told apart. The items go to the kiosk's
  route and to no prompt, since anyone who may add to the list writes them. It has no button: ticking an item from a
  screen anyone passes is not decided.
- Rejected: moving `household_reads` onto the port in this change, which would reshape its setting and the taint record
  (`OutsideRecord`) behind it. No migration: nothing is stored.

## Cameras are looked through a neutral port

Her camera tools use `ashley.cameras.cameras.Cameras`, never Home Assistant: neutral records (`ashley.cameras.model`:
`Camera`, `Still`, `Roster`). Home Assistant's `camera` entities are the first adapter (`ashley.home_assistant.cameras.HaCameras`),
behind `ashley.cameras.routed.RoutedCameras`, the Calendars' shape. The still comes from HA's camera proxy over the house
connection (`House.snapshot`, the only code that reads `/api/camera_proxy`). Bambuddy's printer cameras and a bench machine's
webcam (`ashley.herdr.cameras.HerdrCameras`) are further sources; live video is a later slice. A bench watch looks through
the same port (`decisions.md`, "A bench watch keeps her looking at a bench").

- **The `camera` port is `combine`**: every serving, switched-on connection's cameras are listed, each naming its `source`; a
  source that fails is `unread`, not an empty roster. Home Assistant's kind declares it, so it has a switch.
- **"She may look" is the connection setting `look_cameras`** (an `EntityList` of `camera` entities, decides `read`, written only
  by a person through the connections room's settings route, never by her tools). Empty for a new household. The adapter lists
  only the named cameras and looks through only those: a camera not named is neither in `cameras` nor reachable by `camera_look`
  (the router finds the camera among the listed ones first).
- **A bench machine's webcams come from its herdr bridge** (`GET /v1/cameras`, a still from `GET /v1/cameras/:id/still`, bridge
  0.6.0). The herdr kind declares `camera` and carries `look_cameras` (an `EntityList` of `webcam`, the bridge's cameras as
  its catalogue); a camera's id is `webcam.<connection id>_<bridge id>`, so two machines with the same camera in the same USB
  port stay two. A bridge older than 0.6.0 answers 404, which is no cameras. A bridge gives no feed, recordings or detector. A
  herdr connection is a person's own, but the camera port is the household's: it reads every person's connections
  (`ports.opened_all(everyone=True)`, each opened as its own person), so a camera its owner names in `look_cameras` is looked
  through in any chat of the household. The owner's per-camera switch is the consent. A person's own connection has a settings
  page only where its kind is not `switchable`.
- **Some cameras give no still on demand.** HA's proxy answers 404, 500 or 503 for a camera with no image to give now (the
  status codes are unverified against a live Nest camera), and so does a camera whose `camera/capabilities` (WebSocket)
  list `frontend_stream_types` as `web_rtc` alone, which the proxy answers with a placeholder image, never asked
  (measured on the household's Nest cameras: `["web_rtc"]` for the placeholder one, `["hls", "web_rtc"]` for the one
  answering 500; `supported_features` and the attributes were identical); the adapter then returns none, `camera_look` answers `no_still` and
  tells her to say so, and nothing retries. Any other failure is `unreachable`, never none; a body that is not an image is too.
- **Two tools: `cameras` and `camera_look`**, both reads and `outside=True` (a picture can carry text anyone put in front of
  the lens), offered to a known speaker in any chat with a turn while an object store is wired and a camera source serves. The
  still goes to the model as `ToolResult.images`, made fit like a bench look's (`ashley.looks.pictures`), and is kept as a look
  (`ashley.tools.bench_picture.keep`), counted with the turn's other looks. Logs carry the source, outcome, bytes and counts,
  never a camera's name or a byte.
- **A look on no bench**: `bench_looks.bench_id` is nullable (migration 0125; `piece_id` already was), so `Look.bench_id` and
  `ChatLook.bench_id` may be null and the page captions it "a camera". Which camera is not stored; the row says it was a camera.
- **Turning a camera is an optional capability of the port** (`CameraSource.turn`; a source without it says the camera
  does not turn), not a house action: finding the motor's buttons through her house tools took most of a turn's rounds
  (issue #413). She gives `camera_turn` directions as seen in the picture, in degrees, and gets back the picture after the
  move; it runs without asking (`tier="runs"`), as a look does not. What turns a camera and which axes its mounting
  mirrors are three settings of the Home Assistant connection (`camera_turns`, `camera_invert_pan`,
  `camera_invert_tilt`), written only by a person and empty for a new household. A device is offered only when its
  entities carry the pan and tilt `translation_key`s (`ashley.home_assistant.ha_pan_tilt`), never for its name, and a
  newly set one must be among those the house offers then.
- **The picture after a move is judged in code** (`ashley.tools.camera_turn`): the proxy's still of a stream is its last
  keyframe (Home Assistant `components/stream`, `KeyFrameConverter`), so the tool waits for two new frames that agree as
  a bench watch compares them. Unchanged is the limit of that direction; no new frame is said as such and nothing is
  claimed. A dark or plain view, or a move too small to shift 3 cells in 100, also reads as unchanged.
- **Recordings are the camera port's second capability** (`CameraSource.recordings` and `recording_still`; `Cameras.recordings`
  and `look_recording`): what a camera's own detector captured, found through the same listed cameras, so the `look_cameras`
  list governs them and a camera she may not look through has none for her. A `Recording` is an id, its camera and a `title`
  exactly as the source writes it, given to her as information; nothing parses it. A `Still`'s `taken` is None when the source
  states no time, and the tool then omits it. The list is capped (`max_recordings`, `looks.json`, passed to the router at wiring),
  newest first as the source lists them. Home Assistant's source is the `nest` media source behind `House.events` and
  `House.event_picture` (`ashley.home_assistant.ha_events`): the camera entity's device from the entity registry, its events
  from `media_source/browse_media`, a preview by GET of the event's `thumbnail` path; the still is the middle frame of the
  animated preview. A camera of another platform, or a device the source does not know, has none. `camera_recordings` and
  `camera_look`'s `recording` are reads and `outside=True`; a recording look is kept and counted like a live one.
- **A detector's event is the camera port's third capability, a sense** (`CameraSource.follow` and `stop`; `Cameras.follow`):
  a `Detection` is the camera, the detector's own class (`kind`, the event entity's `event_type` attribute, never read out of
  text) and when it saw it. Home Assistant's source follows the `event` entities on a listed camera's device
  (`House.detectors`, the entity registry's `device_id`, the id the recordings use) with a `platform: state` trigger on exactly
  those ids (`HeldStates.follow`, `subscribe_trigger` as `websocket_api/commands.py`'s `handle_subscribe_trigger` sends it:
  `variables.trigger.to_state` carries the attributes), so only listed cameras produce events and HA sends nothing else.
  The entity's state is the time of its last event, which is the detection's time; a change that is not a time or names no
  class is no detection. The watches singleton runs the follow beside the watches and shadow runs (`channels.kiosk.detected`),
  again each `tick_s`, so a camera named, dropped or switched off is followed or let go; a household whose camera port is off
  is let go (`CameraSource.stop`). Each detection is recorded once by camera and time (`Detections.claim`, table
  `camera_detections`), so one event heard by a pod on each site, or told twice, acts once; an event while the socket was
  down is not told. Detector classes and gaps are data (`ashley/cameras/detection.json`): `show_feed_on` classes put that
  camera's feed on the household's visible screens through `kiosk.feed.show` and its auto-clear, unless a feed was shown for
  that camera within `min_gap_s` (counted between the events' own times). A feed alone speaks nothing and calls no model. Logs
  carry a short hash of the camera, the class and the outcome. Rejected: a `state_changed` subscription (the whole house's
  changes to find a few); a scheduler of its own (the lease holder that holds the sockets runs it).
- **She says what a detector saw through the wake path, not a turn kind of its own** (`speak_on`, `look_wait_s`). A class in
  `speak_on` is claimed as above, so the gap and the once-across-both-sites guarantee hold, and is stored as a `detection` wake
  (`Wakes.detected`: household, camera and time are its identity; the camera and the ids of the camera's recordings at that
  moment ride in `changes`). The `wakes` singleton takes it as any wake (`channels.wake.detection_turn`): her own turn, the
  household's, addressed to no one (`speaker_id` None, as tending her Discord home channel is), on the thread of a screen of the
  household (the one whose page is in the foreground, else the first), so its reply is queued in the outbox and
  `kiosk.announce` plays it where people are. Initiative decides whether it goes out: the turn has no moment, so on her `says`
  alone, and not while every person of the household is within their own quiet hours at the event's time, except a class in
  `speak_in_quiet_on` (a ring: a doorbell at night is fine; a printer's failed or finished print stays held, and one read
  late is also held once quiet hours have begun). A printer's ended print is a detection read from Bambuddy's print
  archives by polling (`ashley.bambuddy.cameras`): `status` `completed` or `failed`, never `cancelled`, `aborted` or
  `archived` (a file never printed). The print's name travels with it as data and taints the turn `detection`. A failure
  begins with the printer's view (`look_now_on`); a finish and a runout have no picture and offer no tool (`no_look_on`).
  A runout is read from each listed printer's status: a fault whose HMS short code is in `ashley/bambuddy/runout.json`,
  never a word of its description, handed to her with the slot that ran out (Bambuddy names it only while paused) and
  whether the print is paused, unknown said as unknown, since with AMS backup the printer may change slot and carry on. A
  fault states no time, so `camera_faults` holds one row per camera and code, written by one upsert: the occurrence began
  at the first sighting after `fault_grace_s` unseen, and that is the detection's time, so a fault that stays, flickers or
  is read after a restart or on the other site is told once and a later one again. The prune keeps the detection of a
  fault still seen. Rejected: telling a runout once per print, which leaves a second one silent. Rejected:
  Bambuddy's notifications to her wake route, which a person would have to set up. The picture is in
  the turn as her look: the recording that appeared after the event is the camera's newest one whose id was not known when
  it was heard (no title is read; unreadable recordings at the event mean none is ever taken), and the turn begins with
  `camera_look`'s own call and result for it (`Inbound.seen`, `channels.seen`), so it is prepared, kept as a look on no
  bench and counted as a look she asks for is, and survives a runner's death in the checkpoint. A recording that has not
  appeared leaves the wake due, up to `look_wait_s` since it was stored; then she speaks with the instruction to say she could
  not see and not guess. A wake past the wakes' `max_age_s`, with the camera gone from the list or no screen, ends unspoken.
  Her tool is `camera_look` alone, offered to this speakerless turn because the call is in its first step. The house's satellites are not
  a route of this turn: only the screens' announcement is built for a turn addressed to no one. Rejected: a new turn kind for detections, a wait in the
  singleton's loop, and matching a recording to the event by the time in its title.
- Rejected: a second record of what she saw through a camera, which the Looks system already keeps. Rejected: the setting on
  the port rather than the connection, which is where `discreet_calendars` and `household_reads` live.

## Her money is read through a neutral ledger

Her money tools and the deposit sense read `ashley.ledger.ledger.Ledger`, never Sure: neutral records (`Account`,
`Category`, `NetWorth`, `Entry`, `ashley.ledger.model`) whose fields are documented in the ledger's terms, and a
`TransactionQuery` she fills (dates, account, category, words, which way, page). Sure is the first adapter,
`ashley.sure.ledger.SureLedger`, the only code that reads Sure's field names; a second app is a second adapter
registered in `ashley.wiring`, with no tool or rule rewritten. The household's ledger is its Sure connection until a
second kind exists; the adapter finds it, so a caller passes a household id.

- **Two writes: a transaction's category and its note** (`Ledger.categorise`: one of the household's categories for a few
  transactions, each one's outcome `set`, `not_found` or `rejected`; `UnknownCategory` and nothing changed for a
  category that is not the household's). Sure's adapter checks the category (`GET /api/v1/categories/:id`) and puts
  each transaction (`PUT /api/v1/transactions/:id` with only `category_id`, which Sure then locks against its rules and
  syncs); Sure has no bulk update in its API. Its key must have Sure's write scope; a read-only key is `refused`.
  `Ledger.note` puts one transaction's notes the same way (`PUT /api/v1/transactions/:id` with only `notes`, which
  replaces what is there; the outcomes are the same three), and `Entry.noted` says whether it carries one.
- **A change to the household's money is shown and agreed before it reaches the ledger, never made by her alone.**
  `money_categorise` and `money_note` are changes (`reads` false), offered only where the money tools are, so only for a named person
  of the household with the reply reaching them alone, which is what `ConnectionResources.permits` asks to change a
  household connection's resource; a reads-only turn is not offered it. Its tier is `asks` (`decisions.md`, "A turn
  that has read outside words asks before it does anything consequential the person did not ask for"): every call,
  tainted turn or not, is held in the person's held proposal without asking the action judge, and reaches Sure only
  through `carry_out` in their later turn or the Agree tap. It changes records the household's budgets and reports
  rest on. Fits into: Proposals and Outside, the Command that waits for a person's OK and the one way held calls run;
  a note is the second such tool and a budget line would be the next, with no store or confirm tool of their own (Sure's
  API only reads budgets, so that one waits on an endpoint).
- **What the person agrees to is written by code from the ledger as it stands** (`Tools.shown`, for this tool
  `MoneyTools.shown` over `Ledger.category` and `Ledger.entry`, Sure's `GET /api/v1/categories/:id` and
  `GET /api/v1/transactions/:id`): each transaction's date, amount and account, the category it leaves, and the
  category it goes to; for a note, the transaction the same way, whether it replaces a note, and the new note, which is
  what she will write. Never a transaction's name, merchant or existing notes: those are written outside the
  household, and the line is carried into her later turns (`Turn.agreed`, her history's receipt lines). A change that cannot be shown (a
  transaction or category not the household's, Sure unreadable) is not held, and she is told why.
- Rejected: `judged`, which let a judge run a categorisation the person's words seemed to ask for, so it reached Sure
  unseen; `runs`, as mail labels are, since a stranger's memo could recategorise the books in bulk; a confirm tool or
  payload kind of its own, which would duplicate the held proposal and the Agree tap; the generic argument summary,
  which shows only ids.
- **`Entry` is not `criteria.record.Transaction`.** A tool shows a row the criteria cannot judge (no id, no amount, an
  undated one), so the ledger's record keeps every field optional the way the backend does, and the sense derives the
  judged record from it (`ashley.senses.ledger_transactions.deposit_from`). Rejected: one record for both, which would
  make `id` and `day` optional for every predicate.
- **Failures are `LedgerFailed(reason)`** (`refused`, `unreachable`, `unrecognised`), `LedgerUnavailable` when the
  household's link cannot be read, `NotConnected` when it has none. The tools' error texts still say Sure (and
  `not_sure` for `unrecognised`), since the model is told the source is Sure; they change with the first second backend.
- Rejected: an adapter per tool. The records are the contract, and the tools plus the sense share one adapter.

## 3D printing is read through a neutral port

Her printing tools read `ashley.printing.printing.Printing`, never Bambuddy, and her stock tool reads
`ashley.stock.stock.Stock`: neutral records (`ashley.printing.model`: `Printer`, `AmsUnit`, `Slot`, `PrintFile`, `Need`;
`ashley.stock.model.Spool`) whose fields are documented in printing and stock terms. Bambuddy is the first adapter of
both, `ashley.bambuddy.printing.BambuddyPrinting` and `ashley.bambuddy.stock.BambuddyStock`, over the port
`ashley.bambuddy.client.Bambuddy`; `ashley.bambuddy.wire` is the only code that reads Bambuddy's field names. This is the
Ledger's shape (above). Reads came first; the two writes are below.

- **Two ports, because filament stock has its own owner.** Spoolman will be a connection kind of its own that implements
  `stock` and not `printing`; Bambuddy implements both (`ConnectionKind.ports`). A slot that holds a known spool names it
  by the stock port's id (`Slot.spool_id`), never by a Bambuddy field, so a record from either adapter points at the
  other's spools.
- **Which connection supplies stock: the household's Spoolman when it has one, else Bambuddy's.** Spoolman is the record
  and Bambuddy only relays it (`/api/v1/spoolman/inventory/*`). `ports.opened` opens the first connection of the port in
  registration order, so Spoolman's kind is registered before Bambuddy's in `ashley.wiring.CONNECTION_KINDS` and nothing
  else changes: the second adapter adds a router that sends each call to the adapter of the opened connection's kind, as
  `ashley.mail.routed.RoutedMailbox` does. Until then the one adapter serves whatever opens.
- **Bambuddy is one connection: an address (http or https) and an API key**, sent as `X-API-Key`. The key is made in
  Bambuddy with permission to read status, the library and the inventory, to queue (which covers cancelling what it
  queued), and to manage the library (a key
  without those last two reads and is `refused` on a write), and no permission to control a printer. A
  connection is stored once `GET /api/v1/printers/` answers as a list of printers with it.
- **What she reads.** Printers with state, the print's name, progress, minutes left, layers and reported problems
  (`GET /printers/` then `GET /printers/:id/status` for each); each AMS slot's filament type, colour and percent left, the
  unit's humidity as the printer reports it, and the recorded spool (`GET /spoolman/inventory/slot-assignments/all`, which
  a Bambuddy with no Spoolman may refuse: logged `bambuddy.assignments_skipped`, `spool_id` left empty); spools in stock,
  archived ones left out and most left first (`GET /spoolman/inventory/spools`, grams left being the label weight less
  the weight used); library files searched by name in the adapter, since the route has no search (`GET /library/files`);
  and one file's filaments (`GET /library/files/:id/filament-requirements`). Counts and limits are data
  (`app/ashley/tools/printing.json`), and a cut list says so (`cut`).
- **Which results are outside text.** A print's name, a library file's name and a file's filament types come from models
  made elsewhere (a MakerWorld download names itself), and a spool's brand, colour name and location are written by whoever
  added it or come from a filament catalogue: `printing_printers`, `printing_files`, `printing_needs` and `stock_spools`
  are `outside=True`. `printing_ams` is `outside=False`: it carries printer names the household set, the filament type
  and colour a slot reports, percent left, humidity and spool ids, and no free text. A slot's sub-brand and a spool's
  notes are not read, so no text a stranger wrote reaches it.
- **Offered to any known speaker in any chat, not only where the reply reaches them alone.** What the printers are doing
  is the household's, unlike its money (`ashley.channels.audience.owner_alone`). A household with no connection of the
  port is offered none (`catalogue` is empty). The two writes are offered only where the reply reaches the speaker alone,
  as the money tools are; the print events are later work.
- **Failures are `PrintingFailed(reason)` and `StockFailed(reason)`** (`refused`, `unreachable`, `unrecognised`),
  `PrintingUnavailable` and `StockUnavailable` when the household's link cannot be read, `NotConnected` when it has none.
  A 404 for a library file is `None`, not a failure. Logs carry the path (`bambuddy.get`, `bambuddy.post`,
  `bambuddy.upload`), status and duration, with connection ids and counts, never a key, a name or a spool's text.
- **Queuing a print is a change at the `asks_if_tainted` tier, with Cancel as its way back.** `printing_queue`
  (`ashley.tools.printing_queue.PrintQueueTools`) over `Printing.queue` is not a read and is offered where the reply
  reaches a named person alone. A person asking for it is their yes, and it queues. A turn that has read outside words
  holds it as the person's proposal without asking the action judge, sent to Bambuddy only through `carry_out` in their
  later turn or the Agree tap. A turn nobody asked for goes by the `printing` approvals of the connection it queues through ("What she may just do is a
  setting kept per connection, over the floor"), `act` unset. Fits into: Proposals, Outside and the trust seam, with no
  store or confirm tool of its own.
  - **Cancel is `printing_cancel`** (`Printing.cancel`, Bambuddy's `POST /api/v1/queue/:id/cancel`), a `judged` change:
    Bambuddy cancels only an entry still `pending` and answers 400 otherwise, 404 for one it does not have; both are
    `gone`. A queued print's result carries `print_cancel` of its entry, so one queued on her own shows Cancel on the
    board until it is taken or nobody can (`outcome` `gone`). Bambuddy's key scope `can_queue` covers cancelling the
    key's own entries (`QUEUE_UPDATE_OWN`), so the key that queues can cancel. Read from Bambuddy's source on
    2026-11-27; no cancel was sent to a live Bambuddy.
  - **Every item goes in staged** (`manual_start: true`), whatever she asks: with the printer in LAN-only mode and
    developer mode on, Bambuddy dispatches a queued item to an idle printer whose plate is marked clear, so only a staged
    one waits for a person at the printer (`POST /api/v1/queue/:id/start` from Bambuddy). The model cannot unstage one:
    the port has no such field.
  - **`POST /api/v1/queue/` and not `POST /api/v1/library/files/add-to-queue`.** The OpenAPI's `AddToQueueRequest` takes
    only file ids, a printer and a target model; `PrintQueueItemCreate` is the one carrying `manual_start`,
    `ams_mapping` and `plate_id`, which a staged print with her slot suggestion needs. Only a sliced file queues
    (the batch route's own description says so); what Bambuddy refuses comes back as `rejected`.
  - **Her slot suggestion is `slots`**: each of the file's filaments (`Need.slot`) fed from an AMS unit and slot as
    `printing_ams` numbers them (`Placement`, from 1). The adapter turns them into `ams_mapping`, a list indexed by the
    file's filament holding each global tray id (`unit id * 4 + tray`, an AMS HT's own id from 128, -1 for a filament
    she left open), reading the printer's status for its unit ids (`ashley.bambuddy.queueing`). That convention is
    Bambu's and not stated in the OpenAPI, and no write was made to a live Bambuddy: check one queued item's mapping
    in Bambuddy before relying on a slot suggestion. A placement naming a unit or slot the printer lacks is `rejected`
    before anything is sent; a `plate` is `plate_id`.
  - **What the person agrees to is written by code from the manager as it stands** (`Tools.shown`, here over
    `Printing.file`, `Printing.printers` and `Printing.needs`): the file's id, type, print time and grams, the printer by
    the household's name, each placement against the type the printer says the slot holds, with a flag when it is not
    the type the file is sliced for (compared by code, so no file text is shown), and that it waits staged. Never the
    file's name or its filament types, which are written outside the household and ride into her later turns. A file,
    printer, slot or filament that is not there is not held, and she is told which list to read.
  - **Outcomes are `queued`, `not_found` (the file or the printer is not the household's; Bambuddy's 404) and
    `rejected` (400, 409, 413, 415 or 422)**; a key without queue permission (401, 403) is the `refused` failure, and
    its hint names the permission, as a read-only Sure key's does. Bambuddy's write failures reach `BambuddyFailed` as
    the new reason `rejected`; a read never answers it.
- **A bench's STL or 3MF reaches the library through `printing_upload`, which is not an `asks` change**
  (`ashley.tools.printing_upload.PrintUploadTools`, on a bench's talk beside the queue). The bytes are read as the model
  runs read them: the file piece's stored file (`ashley.workshop.model_inputs.importable`, an STL or 3MF only) from the
  object store at `ashley.files.intake.key_of`, sent as the multipart field `file` of `POST /api/v1/library/files` under
  the piece's name, with its own longer timeout (`upload_timeout_s`, `printing.json`). Its tier is `judged`: a library
  file starts nothing, costs nothing until it is queued, and is deleted in Bambuddy, so asking a person for every upload
  would double the OKs of one print, while a turn that has read outside words still has the judge decide it. Queuing the
  file is the step the person agrees to. The answer is the library file's id (`Uploading.file_id`, the id
  `printing_queue` takes); the same bytes again answer the earlier file (`already_there`, Bambuddy's `duplicate_of`).
  Outcomes are `uploaded` and `rejected`, and the tool's own `no_such_piece`, `not_a_model` and `gone` (the store lacks
  the bytes). An STL, or a 3MF with no slice in it, uploads but does not queue: it is sliced first (below), or by the
  person where Bambuddy has no slicer.
- **A library file is sliced in Bambuddy for a printer and the AMS slots she names** (`Printing.slice`,
  `ashley.tools.printing_slice.PrintSliceTools`, offered beside the queue; `ashley.bambuddy.slicing` and
  `ashley.bambuddy.profiles`, from Bambuddy's source). `printing_slice` takes the file, the printer and which slot feeds
  each filament, in `printing_queue`'s `slots`, so the slot sliced for is the slot queued. Code finds the profiles as
  Bambuddy's own Slice dialog does: the printer's from its model and nozzle; the process from the file's own, else the
  layer height nearest 0.2 mm; each filament from the profile Bambuddy saved for the slot, else by that profile's name or
  the spool's brand, else the generic one for the material. The answer names each profile and how it was found
  (`saved_profile`, `name`, `generic`). Another nozzle's or printer's profile is never taken. No person has to prepare
  anything in Bambuddy beyond the slicer being on.
  - **The build plate is Textured PEI unless she names another** (`build_plate`), and the answer says which. With no
    `bed_type`, Bambu Studio slices for the Cool Plate, for which its PETG, ABS, ASA, PA and PC profiles have no
    temperature; the Textured PEI Plate has one for those, PLA and TPU. Read from BambuStudio's `PrintConfig.cpp` and its
    BBL filament profiles on 2026-12-23; no slice was run against a live Bambuddy.
  - The answer is the sliced file's id with its print time and grams, unknown when the slicer reports none (Bambuddy
    writes 0). A call waits `slice_wait_s` (`printing.json`), then answers `slicing` with the job to read; Bambuddy keeps
    jobs in memory, so one it no longer has, or gives to another file, is `gone`. Its tier is `judged`, as the upload's:
    it writes a library file and moves no printer. A saved Bambu Cloud profile needs cloud access on the key.
  - Rejected: a slicer pipeline a person saves in Bambuddy, which fixes the filament beforehand; none was saved, so
    nothing sliced. Listing the profiles for her to choose from was rejected earlier as a choice nobody made; the loaded
    slot makes that choice, and she is shown only the few process names. Rejected: profile names in a setting of ours, a
    second copy of what Bambuddy holds.
- Rejected: queuing as `judged` or `runs`, which would let a tainted turn start a print the person never saw. Rejected:
  keeping it `asks` in every turn, which asked "want it printed?" of a person who had just asked for the print. Rejected:
  `add-to-queue` for its batch convenience, which has nowhere to put `manual_start`. Rejected: one tool doing upload and
  queue together, which would hold an upload to the household's library behind the person's OK for nothing.
- Rejected: one port for printers and stock, which would make a Spoolman adapter implement printer reads it cannot answer.
  Rejected: the AMS's humidity history (`GET /ams-history`), whose percent and index fields the OpenAPI does not explain;
  the reading the status gives is passed on as given.

## A model provider's key is a connection

A deployment's keys for Anthropic, OpenAI, Gemini and ElevenLabs are connections, so whoever runs the published image
adds or rotates one in the connections room, sealed like any other connection's secret, with no redeploy. It is an
instance of Connections, not a new store: each provider is a kind (`ashley.inference.kinds`) on a new port,
`inference`, checked by one authenticated read with the key before it is stored (the models list; ElevenLabs'
subscription, the read the Usage room already makes), and the router opens the port, never a kind.

- **The keys are the deployment's, held by its first household.** Inference is one service for every household and
  a call reaches a household only through the conversation it serves, and many calls serve none (memory writes,
  judges), so its keys cannot be per household. A kind marked `deployment` (`ConnectionKind.deployment`) is offered to
  `FIRST_HOUSEHOLD` alone, the household the env describes; any other
  household is not offered the provider kinds, and adding one is 404 as for a kind nothing registered. Only an admin
  of the first household may add, replace or remove a key ("An admin changes what the deployment shares"); any other
  person of it sees the keys listed and is offered none of the provider kinds, and a change is 403 `admin_only`.
- **A row wins over the env.** The key in force for a provider is the first household's row of its kind when one
  exists, else the env's (`ANTHROPIC_API_KEY` and the rest), else none (`ashley.inference.provider_keys`). So a key
  rotated in the room is used and a changed env key is ignored while the row stands; removing the row brings the
  env's key back, and the next pod start seeds it again. To stop a provider whose key is in the env, remove it from
  the env too. Without `CONNECTIONS_KEY` the env's keys are used as before.
- **The env's keys seed the first rows** at each pod's start (`ashley.inference.key_seed`, in
  `wiring.warmups`), never over a row. Every pod on both sites seeds at once, and that is safe with no lease:
  `Connections.seed` is one `INSERT ... WHERE NOT EXISTS ... ON CONFLICT DO NOTHING` against the unique index on
  household, kind, owner and label, so one pod writes the row and the rest see `kept`. A seed that fails (the database
  away during a rollout) changes nothing a call sees, since the env's key is in force while there is no row.
- **Each pod keeps a cache, not state** (`ashley.inference.keyed_providers.KeyedProviders`): the providers built from
  the keys in force, read again by the first call once the last read is 30 seconds old (`REFRESH_S`). A key added,
  rotated or removed on any pod reaches every pod's calls on both sites within that bound, with no restart and no
  message between pods. A provider is built again only when its key changed, and a rotated provider stops resting, so
  a spent key replaced in the room is tried on the next call. A read that fails keeps what was wired and is tried again
  after the same bound; before the first read succeeds the env's keys are wired, so a pod serves while the database is
  away. A replaced build's clients are closed at shutdown, not at the swap, since a call in flight may still use them.
- **Routes are checked against every provider a key could turn on**, built once with a placeholder key that is never
  sent, so a route's parameters fail at start even for a provider whose key arrives later from the room.
- **Any OpenAI-compatible provider is one kind, many per deployment** (`ashley.inference.compatible`): OpenRouter,
  Groq, Together, Mistral, DeepSeek, or the operator's own Ollama or vLLM, each a name, a base URL and a key, served by
  `OpenAICompatibleProvider` with no wrapper library. It is a `deployment` kind like the keyed ones, so the first
  household holds it and only its admins add, replace or remove one. Its label is the provider name routes use, so it
  is an identifier (`[a-z0-9][a-z0-9_-]{0,39}`) and never a name `providers.json` has; any other is 422 `bad_label`, on a
  rename too. Its address may be http, for a server on the operator's own network. The check is `GET <base>/models`.
  The keys cache builds one provider per connection, by label, so a connection added, replaced, renamed or removed
  reaches every pod within the same 30 seconds. Unlike other kinds' labels, this one is logged, as each call's provider.
- **Its calls are priced as the catalogue provider a person picked** (`connections.catalogue_provider`): adding one in
  the room is a pick over the model catalogue's providers that list a base URL (the `api` prefills the address) or a
  custom address, whose calls are unpriced, never $0 and never priced by the label.
- **`LOCAL_LLM_URL` and `LOCAL_LLM_API_KEY` seed the connection labelled `local`** at each pod's start
  (`ashley.inference.key_seed`), never over a row of that label, with no catalogue provider; the row then wins. Until
  there is one (or with no `CONNECTIONS_KEY`) the env's server answers as `local`, as before.
- Rejected: reading the catalogue provider from the base URL. The address is a proxy for the pick, and a regional or
  proxied endpoint of a listed provider would go unpriced or be priced as another.
- Rejected: routes naming a connection by its id. `routes.json` and `ROUTES_FILE` are written before any row exists;
  the label is the name both sides can know.
- **An address with no key is still a connection**: Wyoming speech-to-text (`ashley.inference.wyoming_kind`, an
  `inference` kind) and SearXNG (`ashley.tools.search_connection`, a `search` kind) are `deployment` kinds held by the
  first household, one each, at an address on the operator's own network. A connection stores a secret, so each stores
  placeholder text (`address_seed.NO_SECRET`) and its room form says any text will do, as the local OpenAI-compatible
  server's does. Each is checked by one read before it is stored: Wyoming answers `describe` with `info`, SearXNG answers
  a JSON search. `WYOMING_STT_URL` and `SEARXNG_URL` seed the rows at each pod's start (`ashley.connections.address_seed`),
  never over a row, and the row then wins; with no row the env's address answers, as the provider keys' do.
- **Wyoming is read as a provider is, SearXNG on each use.** Wyoming's transcriber is built from the address by the keys
  cache (`KeyedProviders`, `AddressedProvider`), so a row changed in the room reaches every pod within its 30 seconds; the
  media pod's address and the web search read the row on each use (`ashley.connections.address_in_force`), so a change is
  seen by the next transcription or search, and with no address the search is not offered.
- **The Claude subscription's OAuth token is a provider key like the others** (`ashley.inference.kinds.CLAUDE_CLI`,
  kind `claude_cli`): a fifth keyed kind at Anthropic's address, its secret the token `claude setup-token` prints,
  seeded from `CLAUDE_CODE_OAUTH_TOKEN` and read through the same keys cache. It is checked by one short call through
  the CLI it is used with (`ashley.inference.claude_cli.check`, the cheapest model by its alias), since the API's
  models list is not documented to take a subscription token.
- **Her Discord bot's token is a connection** (`ashley.channels.discord.token_kind`, a `chat` kind): a `deployment` kind
  held by the first household at Discord's one address, checked by one read of the bot's own user. `DISCORD_BOT_TOKEN`
  seeds the row at each pod's start (`ashley.channels.discord.token_seed`), never over a row, and the row then wins;
  with no row the env's token answers. The session follows a changed token (`channel-adapters.md`, "Discord is a bot,
  its Gateway a singleton").
- **Her file storage is a connection** (`ashley.files.store_kind`, a `files` kind): a `deployment` kind held by the first
  household, one S3-compatible bucket reached at one endpoint per site. Its address is the endpoints, comma-separated
  this site's first (`ConnectionKind.addresses`), and its one secret is the bucket and both keys as a JSON object, since a
  connection seals a single secret. It is checked by one signed listing at every endpoint, so a typo in a site's address
  is caught when it is saved. `FILES_ENDPOINTS`, `FILES_BUCKET`, `FILES_ACCESS_KEY` and `FILES_SECRET_KEY` seed the row at
  each pod's start (`ashley.files.store_seed`), never over a row, and the row then wins; with no row the env's store
  answers, and with neither every call is `StoreUnavailable` and the sweep and repair idle. The store is `ashley.files.connected_store.ConnectedStore`, a cache and not state: it reads the row again by the
  first call once the last read is `REFRESH_S` old, so a store added, replaced or removed in the room reaches every pod
  within that bound, and a read that fails keeps what was wired. It is registered whenever the env names a store or
  `CONNECTIONS_KEY` is set, and answers `ObjectStore.available()` with whether it holds a store now, which the bench
  file, look, media and printables tools ask before they are offered; the sweep and repair start with any real store
  and idle under their lease while none is held. Rejected: a connection per endpoint, which would make a person keep one bucket's keys in
  step across rows and leave "this site's first" to row order.
- **Her satellites' key is a connection** (`ashley.channels.voice.key_kind`, a `voice` kind): the Noise key a household's
  ESPHome devices share, held by the household at a fixed placeholder address and checked by its shape alone, since
  nothing answers for it. Household settings (`connection_settings`) are lists of ids on an existing connection and hold
  no secret, so the key is sealed like any credential. `ESPHOME_NOISE_PSK` seeds the first household's row at each pod's
  start (`ashley.channels.voice.key_seed`), never over a row; a satellite is reached with its own household's key, and the
  env's answers for the first household alone (`ashley.channels.voice.key_in_force`).
- Rejected: a store of its own for provider keys, which would repeat the sealing, the room and the check that
  Connections already has.
- Rejected: one `inference_provider` kind with the provider named in the label or address. The provider would then be
  read from text; as kinds, each provider's address, check and refusal words are a Type Object's fields.
- Rejected: per-household keys now. Every inference caller would have to carry a household, and a household that
  added a key would still be answered for calls made on behalf of no household (memory writes, judges).
- Rejected: telling every pod of a change over LISTEN/NOTIFY. A 30 second bound needs no channel, and a missed
  message would leave a pod on an old key with nothing to correct it; a bounded refetch corrects itself.
- Rejected: holding the lease to seed. The unique index already makes the write once, and a seed under the lease would
  wait for a leader that a single-machine deployment has only by advisory lock.
