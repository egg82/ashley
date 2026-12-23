"""A `Tools` for a turn that may have read outside words (`docs/decisions.md`, "A turn that has read outside words asks
before it does anything consequential the person did not ask for"). Reads run. Once the turn is tainted, by its origin or
by a read whose result can carry text written outside the household, a call that is not a read goes by its tier
(`Tools.tier`, else `ToolSpec.tier`): `runs` runs and is recorded, `judged` asks the `ActionJudge`, and an `asks` or
`asks_if_tainted` one (or a call that cannot be recorded) is held in the person's `OUTSIDE` proposal and not run. An
`asks` change is held so in every turn, tainted or not, shown by the line its source writes (`Tools.shown`), and so is a
change the source rates `asks` in a turn no person's message started (`trusting.Trusting`: the person's setting). A tool that takes a person's agreement
(`ToolSpec.agrees`) is refused. A person's later, untainted turn agrees with `carry_out`, which runs the stored calls
through the source with the arguments that were stored, or says no with `decline`, which drops them unrun. A change that ran in a turn no person's message started
(`Standing.unasked`: a wake, a reminder or errand round, a watch, a bench's reaction) is recorded too, tainted or not,
with the turn's cause.

The first taint is recorded through `Tainting` (a `channels.steps.Steps`) before the tainting result is returned. Logs
`outside.tainted`, `outside.tier`, `outside.judged`, `outside.held`, `outside.refused`, `outside.recorded`, `outside.unrecorded`, `outside.receipts`, `outside.carried_out` and `outside.declined` with ids, tool names, tiers, decisions,
reason enums and counts, never arguments, summaries, explanations or results. The judge's one-sentence explanation is
stored with a held call and in the record of a change that ran, and is shown to the person beside her reply
(`receipts`) and to her in what she is handed (`HeldCall.explanation`, `DoneAction.explanation`), never logged."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Protocol

from .. import logs, services
from ..receipts import AgreedCall, Receipt, Receipts
from ..inference.model import Tier, ToolCall, ToolResult, ToolSpec
from ..senses.outside_record import OutsideRecord, OutsideRecordUnavailable
from ..senses.proposal_payloads import OUTSIDE, HeldCall, HeldCalls
from ..senses.proposals import Proposal, ProposalRefused, Proposals, ProposalsUnavailable, refusal
from . import outside_carry, outside_config, outside_done, outside_judging, outside_summary, proposal_args, tainted
from .action_judge import Verdict
from .outside_config import OutsideConfig
from .outside_done import Standing
from .outside_judging import Judged, Words
from .tools import Catalogue, Tools, ToolsUnavailable, Unshown

log = logging.getLogger("ashley.tools")
CARRY_OUT = "carry_out"
DECLINE = "decline"


class Tainting(Protocol):
    async def tainted(self, tool: str) -> bool:
        """Record that the result of the call to `tool` is the first to carry outside words; true when it was the
        first. Raises when the turn cannot be saved, so the result is not used."""
        ...


class _Untracked:
    """Where a turn records nothing: no taint is saved, and a verdict is kept in memory alone."""

    def __init__(self) -> None:
        self._verdicts: dict[str, Verdict] = {}

    async def tainted(self, tool: str) -> bool:
        return False

    async def judged(self, call_id: str, verdict: Verdict) -> None:
        self._verdicts[call_id] = verdict

    def judgement(self, call_id: str) -> Verdict | None:
        return self._verdicts.get(call_id)


@dataclass(frozen=True)
class _Cleared:
    """A call of a tainted turn that may run: its `tier`, and the judge's `verdict` when it was `judged`."""

    tier: Tier
    verdict: Verdict | None = None


class Outside(Tools):
    def __init__(self, source: Tools, standing: Standing | None, turn: tuple[int, int] | None,
                 steps: Tainting | None = None, tainted: str | None = None,
                 config: OutsideConfig | None = None, words: Words | None = None, heard: int | None = None,
                 unasked: bool = False, clears_tainted: bool = True) -> None:
        """`unasked` is that no person's message started the turn, which a turn that names no person (`standing` None) says
        for itself: its source's `asks` tier is still held, and with no one to ask, refused. `turn` is the conversation and
        the person turn being answered; `tainted` what tainted the turn already (its
        origin, or the tool a resumed checkpoint names); `words` reads what the person said, which the action judge
        judges a call by (`channels.judge_words`): a turn with none holds every judged call. `heard` is the person a voice match
        named on a shared device (`channels.standing.heard`), who may agree to or decline what was held for them. Without a `standing` and a
        `turn` nothing is held: a change after the taint is refused, as in a shared room. `clears_tainted` False refuses
        every change after the taint, whatever its tier, for a turn that has a standing only to record what it did (an
        errand's run)."""
        self._source, self._standing, self._turn = source, standing, turn
        self._unasked = unasked or (standing is not None and standing.unasked)
        self._clears_tainted = clears_tainted
        self._steps: Tainting = steps or _Untracked()
        self._saved: Judged = _Untracked()
        self._tainted = tainted
        self._words = words
        self._heard = heard
        self._config = config or outside_config.load()
        self._specs: dict[str, ToolSpec] | None = None
        self._held = 0
        self._agree: int | None = None
        self._unrecorded: list[Receipt] = []

    @property
    def tainted(self) -> str | None:
        """The origin or the first tool that tainted the turn, None while it has read none."""
        return self._tainted

    @property
    def held(self) -> int:
        """How many calls this turn has held so far, as last counted."""
        return self._held

    @property
    def agree(self) -> int | None:
        """The id of the proposal the receipts last built show, None when they showed none."""
        return self._agree

    def recording(self, steps: Tainting) -> None:
        """Where the first taint is saved."""
        self._steps = steps

    def judging(self, saved: Judged) -> None:
        """Where the verdicts on judged calls are saved, and read back by a runner that resumes the turn."""
        self._saved = saved

    async def catalogue(self) -> Catalogue:
        """The source's, and `carry_out` and `decline` when this turn may agree to what is held. Raises ToolsUnavailable."""
        got = await self._listed()
        if self._tainted is not None or not await self._can_carry():
            return got
        return replace(got, specs=(*got.specs, *outside_carry.specs(self._config)))

    async def call(self, call: ToolCall) -> ToolResult:
        """The source's answer; or, in a tainted turn, a refusal for a tool that agrees and a result saying a change is
        held; `carry_out` is this class's own. A change that ran on its own is recorded (`OutsideRecord`)."""
        if call.name == CARRY_OUT:
            return await self._carry(call)
        if call.name == DECLINE:
            return await self._decline(call)
        spec = await self._spec(call.name)
        sorted_: _Cleared | None = None
        if self._tainted is not None:
            if spec is not None and spec.agrees:
                return self._refused(call, "agreeing_tainted", self._config.agreeing_tainted)
            if spec is None or not spec.reads:
                cleared = await self._sorted(call, spec)
                if isinstance(cleared, ToolResult):
                    return cleared
                sorted_ = cleared
        elif spec is not None and not spec.reads and await self._asks(call, spec):
            return await self._hold(call)
        with tainted.bound(self._tainted, self._turn):
            got = await self._source.call(call)
        if sorted_ is not None and not got.is_error:
            await self._done(call, spec, sorted_, got)
            got = self._explained(got, sorted_)
        elif self._unasked_change(spec) and not got.is_error:
            await self._done(call, spec, _Cleared("runs"), got)
        if got.changed and not got.is_error and (sorted_ is None or sorted_.tier != "judged"):
            got = replace(got, receipts=(outside_done.changed(call, spec, self._standing, self._config),))
        return await self._recorded(call.name, got, got.taints(spec is None or spec.outside))

    async def _asks(self, call: ToolCall, spec: ToolSpec) -> bool:
        """Whether a change of an untainted turn is held: its spec is `asks`, or in a turn no person's message started
        the source rates the call `asks` (the person's own setting, `trusting.Trusting`)."""
        if spec.tier == "asks":
            return True
        return self._unasked and await self._source.tier(call) == "asks"

    def _unasked_change(self, spec: ToolSpec | None) -> bool:
        """Whether a call of an untainted turn is a change no one asked for: the turn was started by no person's message
        (`Standing.unasked`) and the tool is one that changes something."""
        return (self._tainted is None and self._standing is not None and self._standing.unasked and spec is not None
                and not spec.reads)

    async def receipts(self) -> Receipts | None:
        """What code shows beside her reply (`conversations.model.Receipts`): the changes the action judge let run this
        turn, from the record and from memory for one that could not be recorded, then each call held in the turn's
        proposal in full. A `runs`-tier change is recorded but not shown here: a change whose result says it changed
        something carries its own receipt instead (`ToolResult.receipts`, set in `call`). None when the turn is neither
        tainted nor offered an `asks` change, or showed and held nothing; an untainted turn no person's message started is read for
        what it held, since its person's setting may hold any change. Counts `held` and keeps the proposal's id (`agree`)."""
        offers_asks = any(s.tier == "asks" for s in (self._specs or {}).values())
        unasked = self._standing is not None and self._standing.unasked
        if self._tainted is None and not offers_asks and not unasked:
            return None
        found = await self._held_proposal()
        calls = () if found is None else found.payload.calls
        self._held = len(calls)
        self._agree = None if found is None or not calls else found.id
        held = tuple([Receipt(h.label or await self._headline(h.tool), h.summary, h.explanation or None) for h in calls])
        done = (*await self._done_receipts(), *self._unrecorded)
        logs.info(log, "outside.receipts", conversation=self._conversation(), turn=self._turn_id(), done=len(done),
                  held=len(held))
        if not done and not held:
            return None
        return Receipts(done, held, self._agree)

    async def _done_receipts(self) -> tuple[Receipt, ...]:
        if self._turn is None:
            return ()
        private = self._standing is not None and self._standing.private
        try:
            rows = await services.get(OutsideRecord).of_turn(*self._turn)
        except OutsideRecordUnavailable:
            logs.warning(log, "outside.unavailable", conversation=self._turn[0], turn=self._turn[1], where="receipts")
            return ()
        return tuple(Receipt(a.label or self._config.unlabelled, a.summary if private else None, a.explanation)
                     for a in rows if a.tier == "judged")

    async def _headline(self, tool: str) -> str:
        spec = await self._spec(tool)
        return self._config.unlabelled if spec is None or spec.label is None else spec.label

    async def _listed(self) -> Catalogue:
        got = await self._source.catalogue()
        self._specs = {s.name: s for s in got.specs}
        return got

    async def _spec(self, name: str) -> ToolSpec | None:
        """`name`'s spec as the source lists it now (asked again for a name not seen, as a page move changes the
        tools); None when it lists no such tool or cannot be listed."""
        if self._specs is None or name not in self._specs:
            try:
                await self._listed()
            except ToolsUnavailable:
                self._specs = self._specs or {}
        return (self._specs or {}).get(name)

    async def _recorded(self, tool: str, got: ToolResult, taints: bool) -> ToolResult:
        if taints and self._tainted is None:
            await self._steps.tainted(tool)
            self._tainted = tool
            logs.info(log, "outside.tainted", conversation=self._conversation(), turn=self._turn_id(), by=tool)
        return got

    def _conversation(self) -> int | None:
        return None if self._turn is None else self._turn[0]

    def _turn_id(self) -> int | None:
        return None if self._turn is None else self._turn[1]

    def _refused(self, call: ToolCall, reason: str, text: str) -> ToolResult:
        logs.info(log, "outside.refused", conversation=self._conversation(), turn=self._turn_id(), tool=call.name,
                  reason=reason)
        return ToolResult(call.id, text, True)

    async def _held_proposal(self) -> Proposal[HeldCalls] | None:
        """This turn's pending proposal; None when it holds none, the pending one is another turn's or the store is out of
        reach."""
        if self._standing is None or self._turn is None:
            return None
        try:
            found = await services.get(Proposals).pending(self._standing.speaker_id, self._turn[0], OUTSIDE)
        except ProposalsUnavailable:
            logs.warning(log, "outside.unavailable", conversation=self._turn[0], turn=self._turn[1], where="pending")
            return None
        return found if found is not None and found.turn_id == self._turn[1] else None

    async def _held_calls(self) -> tuple[HeldCall, ...]:
        found = await self._held_proposal()
        return () if found is None else found.payload.calls

    async def _sorted(self, call: ToolCall, spec: ToolSpec | None) -> _Cleared | ToolResult:
        """A change in a tainted turn by its tier: cleared to run, or the result of holding or refusing it. A change that
        cannot be recorded (no known speaker or turn) is not cleared."""
        tier: Tier = await self._source.tier(call) or (spec.tier if spec is not None else "judged")
        logs.info(log, "outside.tier", conversation=self._conversation(), turn=self._turn_id(), tool=call.name, tier=tier)
        if not self._clears_tainted or self._standing is None or self._turn is None or tier in ("asks", "asks_if_tainted"):
            return await self._hold(call)
        if tier == "runs":
            return _Cleared(tier)
        verdict = await outside_judging.verdict_on(call, spec, tier, self._source, self._words, self._saved, self._config,
                                                   self._turn)
        if verdict.decision == "run":
            return _Cleared(tier, verdict)
        return await self._hold(call, verdict.explanation)

    def _explained(self, got: ToolResult, cleared: _Cleared) -> ToolResult:
        """`got`, and when the judge ran it, the line saying why, which she reads with the result."""
        if cleared.verdict is None:
            return got
        return replace(got, content=f"{got.content}\n{self._config.why_ran.format(why=cleared.verdict.explanation)}")

    async def _done(self, call: ToolCall, spec: ToolSpec | None, cleared: _Cleared, got: ToolResult) -> None:
        if self._standing is None or self._turn is None:
            return
        unrecorded = await outside_done.record(call, spec, self._standing, self._turn, cleared.tier, cleared.verdict, got,
                                               self._config, self._source)
        if unrecorded is not None:
            self._unrecorded.append(unrecorded)

    def _private(self) -> bool:
        st = self._standing
        return st is not None and st.agreeing and st.private

    def _agreer(self) -> int | None:
        """Who this turn may agree for: the speaker the channel names when the reply reaches them alone, else the person
        a voice match heard on a shared device; None for neither."""
        return self._standing.speaker_id if self._standing is not None and self._private() else self._heard

    async def _can_carry(self) -> bool:
        who = self._agreer()
        if who is None or self._turn is None:
            return False
        try:
            found = await services.get(Proposals).pending(who, self._turn[0], OUTSIDE)
        except ProposalsUnavailable:
            return False
        return found is not None and refusal(found, self._turn[1], datetime.now(UTC), self._config.proposal_ttl_s) is None

    async def _hold(self, call: ToolCall, why: str = "") -> ToolResult:
        st, turn = self._standing, self._turn
        if st is None or turn is None or not st.private:
            return self._refused(call, "needs_private", self._config.needs_private)
        arguments: Mapping[str, Any] = proposal_args.without(call.name, outside_summary.plain(call.arguments))
        if outside_summary.arguments_chars(arguments) > self._config.max_argument_chars:
            return self._refused(call, "too_long", self._config.too_long)
        try:
            held, bench = await self._held_calls(), await self._source.bench(call)
            said = self._config.held if not why else f"{self._config.held} {self._config.why_held.format(why=why)}"
            if any(h.tool == call.name and h.arguments == arguments and h.bench == bench for h in held):
                return ToolResult(call.id, said, False)
            if len(held) >= self._config.max_calls:
                return self._refused(call, "too_many", self._config.too_many)
            label = await self._headline(call.name)
            try:
                shown = await self._source.shown(replace(call, arguments=arguments)) or outside_summary.summary(label, arguments)
            except Unshown as e:
                return self._refused(call, "unshown", str(e))
            calls = (*held, HeldCall(call.name, arguments, shown, why, label, bench))
            proposal = Proposal(st.household_id, st.speaker_id, turn[0], turn[1], datetime.now(UTC), HeldCalls(calls), unasked=st.nobody_asked)
            stored = await services.get(Proposals).propose(proposal_args.labelled(proposal, call.arguments, self._tainted), self._config.proposal_ttl_s)
        except ProposalsUnavailable:
            logs.warning(log, "outside.unavailable", conversation=turn[0], turn=turn[1], where="propose")
            return ToolResult(call.id, self._config.unavailable, True)
        self._held = len(calls)
        logs.info(log, "outside.held", conversation=turn[0], turn=turn[1], tool=call.name, calls=len(calls),
                  proposal=stored)
        return ToolResult(call.id, said, False)

    async def _carry(self, call: ToolCall) -> ToolResult:
        taken = await self._taken(call)
        if isinstance(taken, ToolResult):
            return taken
        ran = await self._run_each(call.id, taken.payload.calls)
        got = outside_carry.result(call.id, ran, self._config, self._private())
        shown = tuple(outside_done.changed(ToolCall(call.id, r.held.tool, r.held.arguments), r.spec, self._standing, self._config)
                      for r in ran if r.got is not None and r.got.changed and not r.got.is_error)
        return await self._recorded(call.name, replace(got, receipts=shown), got.outside is True)

    async def _decline(self, call: ToolCall) -> ToolResult:
        """The person's no: the held proposal taken as `carry_out` takes it, so nothing of it can run, and nothing run."""
        taken = await self._taken(call, declined=True)
        if isinstance(taken, ToolResult):
            return taken
        logs.info(log, "outside.declined", conversation=self._conversation(), turn=self._turn_id(), proposal=taken.id,
                  calls=len(taken.payload.calls))
        return ToolResult(call.id, self._config.declined)

    async def _taken(self, call: ToolCall, *, declined: bool = False) -> Proposal[HeldCalls] | ToolResult:
        """The pending held proposal, consumed by this untainted turn that may agree; else the result saying why not."""
        turn = self._turn
        if turn is None or (self._standing is None and self._heard is None):
            return ToolResult(call.id, f"no tool named {call.name}", True)
        if self._tainted is not None:
            return self._refused(call, "agreeing_tainted", self._config.agreeing_tainted)
        who = self._agreer()
        if who is None:
            return ToolResult(call.id, f"no tool named {call.name}", True)
        try:
            return await services.get(Proposals).take(who, turn[0], OUTSIDE, turn[1], self._config.proposal_ttl_s, declined=declined)
        except ProposalRefused:
            return ToolResult(call.id, self._config.nothing_to_carry_out, True)
        except ProposalsUnavailable:
            return ToolResult(call.id, self._config.unavailable, True)

    async def agreed(self, call_id: str, proposal_id: int) -> tuple[AgreedCall, ...]:
        """The held calls of proposal `proposal_id` taken (consumed) and run in order, as `carry_out` runs them, and what
        became of each: its summary and whether it ran, failed or was not offered. Never what a call returned, which
        may be outside words. Raises ValueError unless this turn is a person's own, untainted and private;
        ProposalRefused when the proposal is gone, expired, another person's or from this turn or later;
        ProposalsUnavailable."""
        st, turn = self._standing, self._turn
        if st is None or turn is None or self._tainted is not None or not (st.agreeing and st.private):
            raise ValueError("this turn cannot agree")
        taken = await services.get(Proposals).take_by_id(proposal_id, OUTSIDE, st.speaker_id, turn[1],
                                                         self._config.proposal_ttl_s)
        ran = await self._run_each(call_id, taken.payload.calls)
        return tuple(AgreedCall(r.held.summary, "not_run" if r.got is None else "failed" if r.got.is_error else "ran")
                     for r in ran)

    async def _run_each(self, call_id: str, held: tuple[HeldCall, ...]) -> list[outside_carry.Ran]:
        return await outside_carry.run_each(self._source, await self._offered(), call_id, held, self._turn)

    async def _offered(self) -> dict[str, ToolSpec]:
        try:
            await self._listed()
        except ToolsUnavailable:
            return {}
        return self._specs or {}
