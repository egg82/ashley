# Ashley

A household assistant with a web client, a voice and a kiosk, running on two Kubernetes sites at once.
Read `README.md`, then the decisions index `docs/decisions.md` and the files in `docs/decisions/` for the systems a change
touches, before designing anything. How code is built and shipped: `docs/engineering.md`. The inventory of systems:
`docs/systems.md`.
The queue is the repo's issues, top first on [the Ashley: Work board](https://github.com/users/egg82/projects/3); a change
that finishes one says `Closes #n`.
**Load the `agentic-engineering` skill before changing code here**, and name it in every writer's brief.
Every change goes through a pull request and merges once `ci-ok` is green; a merge to `main` deploys to both sites.

## The same in every repo

<!-- From agentic-engineering's templates/project-docs/CLAUDE.md. Change a line here only where this repo really differs;
a change that holds everywhere goes there first. -->
- **A new kind of thing starts with a fit pass, not a design** (a system, new data, a new schedule): what is it an instance
  of, what in `docs/systems.md` already does that, and which known pattern solves it? Extend or combine; build new only when
  nothing fits, and say why. Its issue has a "Fits into:" line. Tweaks need none.
- **Never raise a held count or loosen a check to get a change through**: fix the cause, or report it.
- **A refactor, port or move lands first and changes nothing**; a change in behaviour is its own commit after it.
- **Run the tests your change touches plus the structural gates**; CI runs the rest. A skipped test is not a pass.
- **A test is kept only where the break would be silent or can't be undone.** Any other test you write is throwaway: see it
  fail without the change, then delete it. A fixed bug's case joins the rule's one test, or there is none. A rule's tests go
  when the rule does. Ask of a slow test whether to keep it; never split it to fit. A removal says why (`docs/engineering.md`).
- **Behaviour keys on fields, never on words in text.**
- **Logs carry ids and counts, never people's content.** Household names are never committed.
- **A secret comes from the environment or the secret store**, never from a file in git or a command line; print that it is
  set, never its value.
- **Small files, each doing one thing**; the limits are in `docs/engineering.md`.

## Only here

- **She runs on two sites at once.** No state on a node or in a pod; anything she does on her own initiative holds the etcd
  lease first (`decisions.md`, "Singletons hold an etcd lease"). Work in flight is checkpointed and any pod on either site
  can resume it (`decisions.md`, "Work in flight survives its pod").
- **Failover never needs a person.** No design whose failover is an MR, a kubectl edit or a manual promotion
  (`decisions.md`, "Failover is automatic").
- **Nothing household-specific in shipped code or data.** Entity ids, scripts, device, room and pet names and hosts go in a
  connection's settings or the household's own data, edited by a person in the room; a new household starts with them empty.
- **Settings that decide taint or judging are written only by a person through the web route**, never by her tools.
- **Never commit key material.** Certificates and keys live in the deployment's secret store.
