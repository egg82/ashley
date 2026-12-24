# People and sign-in

Who a person is, how they sign in, who is an admin, and the accounts they link.

## People sign in through OIDC

The web app, and anything else of hers with a login, uses OIDC, with the household's existing SSO as the provider. Each
OIDC account maps explicitly to a person, as each Discord account does, so a web session tells her who is
talking with nothing guessed. She keeps no passwords of her own.

- **Her web address is public from the start** (Cloudflare tunnel and the anycast gateway), so every route
  beyond `/api/health`, `/api/ready` and the page shell requires a signed-in person or device (below) from the day
  it is added: an unauthenticated request gets 401, never data.
- **The provider is any OIDC one.** Authentik is the household's; CI signs in against a real Dex
  (`app/tests/test_signin_dex.py`) as the second, so nothing in sign-in is Authentik-specific. The account's username is
  `preferred_username`, else `name`.
- **Who may sign in is the IdM group `ashley_users`**, synced to the provider; the provider's application admits that
  group only. What belongs to one person (their memory, their Claude Code sessions) keys on the person an account
  maps to; the one role several people hold is admin (below), which the provider's groups may grant.
- **A device token works only from the LAN and the clusters.** Public traffic arrives only through the Cloudflare
  tunnel, and Cloudflare's edge sets `Cf-Connecting-IP` on what it forwards, which the gateway never does; so
  `POST /api/messages` answers a device token carrying that header with 401. A LAN client adding the header only locks
  itself out. Voice clips are not device-token routes: the random, short-lived token in the URL is their credential.
- **Each device has a rate limit kept in Postgres** (`device_requests`, a count per device and fixed window, counted by
  `Devices.allow` so every pod on both sites shares it): over it is 429 `rate_limited`. The numbers are
  `app/ashley/channels/device_rate.json`. Every refusal is one `api.device_refused` log line with the device id and
  its reason, never the token.
- **A person's screen has a rate limit for what makes her house act**, kept the same way (`person_requests`, counted by
  `Sessions.allow`, numbers in `app/ashley/signin/signin.json`): each press of a house control counts, reads never do.
  Over it is 429 `rate_limited` and one `house.refused` line with the person id.
- **Every device carries every tool**; scoping is decided per device when one should not.
- **An OIDC account maps to a person by its `sub`, which the admin maps after its first sign-in.** The
  provider's `sub` can be a hash of its user id, so nobody knows it beforehand. A sign-in by an account no person has is refused
  (`/?signin=unmapped`) and recorded with its OIDC username in `signin_unmapped`; the admin reads
  `python -m ashley.signin unmapped` and maps it with `python -m ashley.people add-account <person> oidc <sub>`, or on
  the Household room's People panel, which lists the waiting sign-ins to an admin and maps one to a person or a new one
  (`Unmapped`, `ashley.signin.unmapped`, running the command's own inserts). **"Not ours" is a `dismissed_at` on the
  row:** a dismissed sub stays out of the waiting list when it tries again, is still logged by its hash prefix, and
  is kept past the retention that sweeps the rest; an admin's "Show dismissed" lists it again.
  Rejected: mapping by username and pinning the `sub` at first sign-in, because a username can change or be reused
  at the provider, and until that first sign-in whoever holds the name would become that person. The username is only
  shown to the admin, never matched by code. The log line carries the first 12 hex of the sub's SHA-256, which the
  listing shows too.
- **A session is an opaque random token in a `__Host-` cookie** (Secure, HttpOnly, SameSite=Lax), stored as its
  SHA-256 in `sessions` with its account, so removing the account ends it. It lasts at most `session_days` and ends
  sooner when idle for `idle_days` (`app/ashley/signin/signin.json`); the database's clock decides, so pods on both
  sites agree. The sign-in in flight (PKCE verifier, nonce, return path) is in Postgres too, keyed by the hash of a
  state the browser holds in a cookie, taken once.
- **A write made with the session cookie must come from `PUBLIC_URL`'s origin, as JSON**: its `Origin` must match, or
  with no `Origin` its `Sec-Fetch-Site` must not name another site, and any body must be `application/json`. No CSRF
  token: every browser sends one of the two headers on a cross-site write, and a plain form cannot send JSON. The
  device rule above (`Cf-Connecting-IP`) does not apply to people: a session through the tunnel is the point.

## An admin changes what the deployment shares

Some state is the whole deployment's rather than one household's: a model provider's key pays for every household's
calls. Only an admin changes it. Who is an admin has two modes, chosen by `ADMIN_GROUP` (env, the sign-in client's
tier), and `GET /api/people` says which is in force (`admins_from`), so the client shows the grant controls only where
they work.

- **What is admin-only:** adding, replacing, renaming, removing or setting up a connection of a `deployment` kind
  (`ashley.api.admin_gate.may_change`), and granting or revoking admin. A route that is admin-only as a whole takes
  `admin_gate.Admin` as its signed-in person. Anyone else gets 403 `admin_only`. The person API carries `admin`, so the
  client hides what a person cannot do, but the server checks every change; hiding is never the check.
- **Not admin-only:** a household's own settings and connections stay any member's. The settings that
  decide taint or judging are still written only by a person through the web; on a `deployment` connection that person
  must be an admin, since the setting then applies to every household.
- **The app decides (`ADMIN_GROUP` unset).** Admin is a field on the person (`people.admin`), not a system: People
  reads it and a narrow writer, `Admins` (`ashley.people.admins`), changes it, imported only by the sign-in and people
  routes and the wiring, so nothing she does on her own makes anyone an admin.
  - An admin grants and revokes admin from the web (`PUT /api/people/{id}/admin`), for the people of their own
    household. Revoking the last admin is refused (409 `last_admin`). Every admin write takes one transaction-scoped
    advisory lock (`people:admin`) before its conditional write, so two revokes at once on two sites cannot leave none.
  - Whenever no person is an admin, the earliest person of the first household (the lowest id) becomes one: each
    sign-in calls `Admins.ensure_one`, one conditional write under the same lock, so sign-ins racing on two pods make
    one admin, and always the same person. On a new deployment that person is the first to sign in. Sign-in already
    needs the provider to admit the account, so this is open to no stranger.
- **The provider decides (`ADMIN_GROUP` set).** The group of that name in the ID token's `groups` claim is the only
  source of truth; the sign-in asks for the `groups` scope as well. Each sign-in stores what the claim said on the
  session it opens and on every other live session of that person (`sessions.admin`), granting or revoking, and a
  person is an admin while that says so. It is written to `people.admin` too, but that is not read in this mode, so
  no earliest-person rule, no backfill and no grant made in the app carries over: a session opened before the group
  was set is no admin's, and every grant or revoke from the web is 409 `admins_from_provider`.
  - Unsetting `ADMIN_GROUP` returns to the app's own record: each person's flag as the group last set it at their
    sign-in (or as the app had it, for someone who has not signed in since the group was set), and if that leaves no
    admin, the earliest person of the first household becomes one at the next sign-in, whoever signs in.
  - **A change in the group takes effect at the person's next sign-in, not sooner.** Someone taken out of the group in
    the provider stays an admin on their open sessions until they sign in again or those sessions end (at most
    `session_days`, sooner when idle for `idle_days`; `app/ashley/signin/signin.json`). To revoke at once, remove them
    from the group and end their sessions (removing their account here ends every one).
  - Rejected: reading the claim again during a session. The app keeps no provider token to ask with, and a session
    would then depend on the provider being reachable for every request.
  - Rejected: reading `people.admin` in this mode as well. Grants made in the app before the group was set would then
    stand on every session not yet signed in again, for up to `session_days`.
- **Rejected:** "any person of the first household", which let a child or guest rotate the deployment's keys and gave
  one household control over every household's models and spend; a role per household, since what is gated is not
  any household's; making the first person to sign in the admin, which on a deployment the group had managed would
  hand it to whoever signed in next; a read-then-write for the first admin, which two sign-ins at once both pass; and
  the provider's group only granting, beside grants made here, which left anyone taken out of the group an admin for
  good.

## A removed person is kept only to name what they left

A person with `people.removed_at` set is not of the household, though their row stays.

- **`People` leaves them out** of `Household.people`, `person_for` and `accounts`, so no turn is theirs, no reminder for
  them fires, a Discord message from their account is a stranger's, and they are not counted as home.
- **They are not signed in.** `Sessions` finds no session of theirs and opens none. A sign-in by their account ends at
  `/?signin=removed` and is not listed as waiting for a person (`Sessions.removed`, never `Sessions.refused`).
- **She stops bringing them up.** A standing fact about them leaves `Memory.profile`, whoever owns it; a household fact
  they merely told her stays, and `recall` still answers when someone asks about them.
- **Their voice is an unknown speaker's.** `Voices.prints` leaves out the same people `People` does: a match naming
  someone outside the household would fail the turn (`ashley.channels.speaker.who`).
- **An admin always remains among the people who are not removed.** `Admins` counts, picks, grants and revokes among
  those only.
- **`Household.past` names them where an old line is shown**, and nowhere else: a turn, a fact, a reminder, or who set a
  shared setting. A reader that shows who something was by or about looks in `Household.ever` (`people`, then
  `past`); one that decides who may act, be chosen or be spoken to looks in `people`.
- **A reminder they set for someone else still fires**, naming them as who asked.
- **What works without asking `People` leaves them out in its own SQL**, by one condition, `not_removed`
  (`app/ashley/db/removed.py`): their watches, their connections with the mailboxes and cameras behind them (one they
  shared included; one they gave the household is the household's), their Proton accounts, the push to their
  browsers and of their fired reminders, their open pages, her reactions to and tidying of their benches, their bench jobs,
  and an enrolment waiting for their voice. The write job takes a conversation only for a turn of someone else's in it.
- **A writer that checks a person exists refuses a removed one**: a watch, a trust setting, a connection, a voice
  enrolment, a command on a screen's bench, an account, a waiting sign-in mapped to them.
- **None of these changes their rows**, so clearing `removed_at` puts them back. Time still passes: a watch or
  a job whose period ran out meanwhile ends as it would have.
- **The Proton Bridge pod keeps their mailbox in its vault and goes on syncing it**, though nothing reads it: only
  signing the account out stops that, and they would have to log in again.
- Rejected: marking them on `Household.people`. Every reader that takes those for the household would then have to
  remember to check.

## Every reference to a person says what erasing them does to it

`app/ashley/people/references.py` lists each column that refers to a person, with one outcome, for the job that erases
a removed person to read ("Erasing a person is a plan built from the list"). What only they
could see is deleted; what the household shares stays and still names their row, which is never deleted.

- **A gate holds the list to the migrated schema** (`app/tests/test_person_references.py`): a key to `people` with no
  entry, an entry whose key is gone, and a `bigint` column named like a person's that is neither listed nor marked as
  something else all fail it.
- **A reference with no key is listed by hand**: an id in a `bigint` column, in a thread name or inside JSON. The gate
  checks its column exists with that type. It cannot find a thread name or a JSON field nobody listed, nor a `bigint`
  column named some other way, so a change that stores a person id that way adds its entry.
- Rejected: `ON DELETE` rules on the keys. The row is not deleted, and a key cannot say that what happens depends on who
  could hear a turn.

## Erasing a person is a plan built from the list

`app/ashley/people/erase.py` erases what was a removed person's alone once they can no longer be put back, and
`app/ashley/people/erase_job.py` is the job that runs it, started by `ashley.wiring.leased` and by nothing else.

- **The steps come from `REFERENCES`.** A row deleted or emptied whoever could see it needs only its entry there; any other
  outcome is carried by a step written by hand. A reference no step carries stops the plan, so a new column cannot be
  left behind without a word.
- **Every transaction asks again whether they are due**, behind the `people:admin` lock and by the clock, and marks the
  erasure begun (`people.erasing_at`). A restore asks the same question behind the same lock, so of the two the first to
  hold it decides.
- **An interrupted erasure starts again from the first step.** Each finds nothing left of what it had finished, so no
  progress is kept.
- **A step over many rows takes them in batches** (`erase_steps.BATCH`), each its own transaction that asks again, until it
  finds none.
- **A turn goes only when nobody else could read it.** One private to them goes, with what hangs on it; one private to
  nobody goes only when nobody else took part in its conversation, since everyone who did has it on their page. What
  stays loses its link to a turn that goes: a fact its source, an answer its question. A code run on a bench that is not
  theirs is cut loose from the turn, not deleted, because the bench shows it to whoever uses it.
- **Which facts go is said once** (`postgres_removal_reads.OWN_FACT`), and the panel's count reads the same condition. It
  takes their private facts, their `discreet` facts about themselves or about nobody, and a shared fact about them that
  nobody else owns, though others can hear some of those. A fact is judged by itself, never by the chain it is in.
- **A `discreet` fact of theirs about someone else stays on that person's page**, with the erased owner's name on it. Nobody
  hears it who could not before.
- **Someone erased owns nothing**, so a fact an erased person owned about another goes when that other is erased too,
  whichever of them was erased first.
- **A shared or `members` fact of theirs keeps its owner, so their name stays on it.** Everyone else handles it as a
  household fact: `nobody_left` (`app/ashley/db/removed.py`) is the one condition, which the memory page's read asks.
- **A conversation's row stays**, without their chat: facts cite it.
- **What she did for them goes only where nobody else could see it.** A private `outside_actions` row goes; a shared one is
  on the household's board and stays until it is pruned with the rest.
- **A wake for them that another person set stays**, since its maker still sees it listed; so does another person's
  proposal that names them. `memory_writes` stays too: it says how far a conversation has been read, and without it a
  shared one would be remembered twice.
- **A bench of theirs goes whole**, one a transaction, whoever changed it; only its owner can read one. What they did on the
  household's bench stays. A skill version they wrote stays, without the bench it was written on. A look at their bench
  stays under a turn that stays, naming a bench that is gone.
- **An automation they installed keeps running in the house**: the erasure asks Home Assistant for nothing. Its install record
  goes with the bench, so nobody can undo it from here, and a wake rule on another's bench no longer lists it as a sender.
  Their own wake rules go too, so an event only they answered wakes nobody.
- **A bench with a shadow run still going waits for a later run**, since the shadow job needs the bench to take the shadow out
  of the house. The erasure's answer says so: `Erased.finished` is false while any bench of theirs is left, however it
  came to be left, and a person is not erased until a run answers true.
- **A connection of theirs goes with its settings and their history**, which has no key to it. One they gave the household
  stays.
- **The accounts go last, in the one transaction that sets `people.erased_at`**, and only once no step has left anything.
  Until then a sign-in of theirs is still answered "removed" and records nothing. With the accounts go the sessions and the
  refused sign-ins of those accounts (`signin_unmapped`, which has no key and holds the username). A later sign-in from the
  provider is a stranger's and is recorded as one.
- **Their row stays with its name**, which says who what is left was by. Admin and quiet hours are emptied. This section
  and "A removed person is kept only to name what they left" do not say whether the name should ever go.
- **What names them in words stays**, being the household's and read by others: facts, turns and pieces others can read,
  the lexicon's way of saying a name, a device's name, settings of a connection given to the household, and wake rules
  naming their Home Assistant `person` entity. Events about that entity are pruned by age (`channels/wake/wakes.json`).
- **The job takes everyone due, one after another**, under the lease `people_erase`, every `erase_tick_s`
  (`signin.json`). One who raises or is not finished is taken again next tick and holds up nobody. One unfinished for longer
  than `erase_warn_after_s`, from when their erasure began (or fell due, if it never has), is logged at warning each tick
  (`people.erase_overdue`) with the step and the counts.

## Removing a person shuts them out at once and ends what is running

An admin removes a person of their own household (`DELETE /api/people/{id}`), which sets `people.removed_at`, and may put
them back (`POST /api/people/{id}/restore`) for `removed_keep_days` (`app/ashley/signin/signin.json`, 30), by the
database's clock. The People panel in Settings offers both to an admin. Once the period ends, what
was theirs alone is erased for good ("Erasing a person is a plan built from the list").

- **Only a person does it, through the web route.** `Removal` is its own service, as `Admins` is, and a boundary test keeps
  her tools and channels from importing it. Another household's person is 404.
- **An admin cannot remove themselves**, so there is always an admin and always a person. Both writes take the
  `people:admin` lock and check inside it that the caller is still here and, where the app decides who is an admin, still
  one: two admins removing each other at once leave one.
- **Once erasing them has begun nobody puts them back** (`people.erasing_at`), and a restore reads the clock after it holds
  that lock, so one that waited past the deadline behind an erasure is refused.
- **The removal's transaction ends what is running.** It deletes their sessions, push subscriptions, waiting proposals, the
  `turn_work` of their turns and the `outbox` rows on threads of theirs alone, and cancels their unfinished bench jobs. A
  reply waiting for a shared channel or device stays, whoever asked.
- **A turn of theirs in its loop starts no further change, on either site**: its checkpoint is saved before each change,
  and that fails once its `turn_work` is gone. The call already started finishes. `InFlight.begin` reads the person under a
  share lock, so work cannot begin behind a removal. A turn that saves no work (a device's message over the API), an
  errand and an agent's job finish the step or attempt they are in.
- **Their open pages close** by a `PersonRemoved` event through Live. A lost event leaves a page only until its stream
  ends (`stream_s`); it reads nothing more, since its session is gone.
- **Everything else is as it was, so putting them back restores it**, being an admin included. It does not bring back what the
  removal ended: they sign in again, turn notifications on again, ask again for what was unanswered or proposed, and hand
  out cancelled jobs again. A Claude Code session of a cancelled job stays open on their machine until they are back.
- **An admin is told what it touches, in counts** (`GET /api/people/{id}/removal`): their chats not deleted, projects,
  current private facts and facts about them no one else owns, connections, reminders still to fire that no one else set
  and watches not ended, never a title or a text. An automation they installed is the house's, so it is named, by Home Assistant's name
  for it; when the house cannot be asked, the automations are null, "could not be asked", and the rest of the read
  stands. `GET /api/people/removed` lists who is removed and until when.
- Rejected: deleting the row. The keys to it refuse that, and cascading them would delete the other half of shared
  conversations.
- Rejected: only unmapping their account. It ends sign-in and nothing else.
- Rejected: changing each row on removal (watches held, connections switched off). Putting them back would then have to
  know which were held before.

## A person links their own Discord account

A signed-in person links their Discord account in the connections room through Discord's OAuth2, scope `identify` only,
which writes the same `accounts` row the admin CLI does (`system = discord`, the user's snowflake as `external_id`)
and its username as a `handle` shown to them alone. Their DMs to her are then theirs ("Discord is a bot"). The
Discord application's `DISCORD_OAUTH_CLIENT_ID` and `DISCORD_OAUTH_CLIENT_SECRET` live in the secret
store's `ashley-discord`, beside the bot token, whose ExternalSecret extracts every field; its redirect is
`<PUBLIC_URL>/api/accounts/discord/callback`. Unset, linking answers 503 and the room says it is not set up.

- **A link in flight is bound to the person who started it**, in `link_pending`, keyed by the hash of its state and
  taken once, as a sign-in's is. Starting it is a same-origin JSON `POST`. The callback is the one GET made with the
  cookie that writes, because Discord can only come back with a GET; it links only when the person signed in now is
  the one who started it (`?link=wrong_person` otherwise). That stops someone handing a person the callback for their
  own Discord account, which would let them DM her as that person. A link never shares a sign-in's table, so a state
  from one flow cannot complete the other.
- **A Discord account another person has is refused** (`?link=taken`) and left theirs: an account maps to at most
  one person, and moving it is the admin's call, since whoever linked it first may be right.
- **Discord's tokens are never stored.** The access token reads `GET /users/@me` once and is dropped.
- **A person unlinks only their own Discord accounts.** The account they sign in with is not theirs to unlink here:
  removing it ends their sessions, and only the admin can map it again.
- **An admin can do both for another person of their household, from the People panel's row for them.**
  `DELETE /api/memory/voice/{person_id}` (the writer `voice-forget` runs) and `POST /api/accounts/discord/{person_id}`
  (`Accounts.link`, as `add-account` maps one) are admin-only even for the admin's own id: a person proves their own
  Discord account through Discord, and forgets their own voice on the routes without an id. A person of another household
  is 404. Rejected: a card per other person, since the card is the signed-in person's own reading.
