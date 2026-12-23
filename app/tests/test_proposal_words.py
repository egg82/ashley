"""The line beside Agree (`ashley.tools.proposal_words`) says what would run: every field that decides it is in the words."""

from dataclasses import replace
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest
from ashley.home_assistant.change import Change
from ashley.senses.deposit_rule import DepositRule
from ashley.senses.proposal_payloads import (
    HeldCall,
    HeldCalls,
    HouseChange,
    MoneyRule,
    Payload,
    ReminderChange,
    ReminderSchedule,
    WatchSchedule,
)
from ashley.senses.repeat import Repeat
from ashley.senses.wakes import Reminder
from ashley.tools.proposal_words import Known, said

DUE = datetime(2026, 12, 23, 16, tzinfo=UTC)
KNOWN = Known(ZoneInfo("America/Denver"), {1: "Alana", 2: "Sam"}, {40: "Water the ferns"})
R = Reminder(9, 1, 1, "Turn the porch light on", DUE, None, tools=("house_do", "mail_send"))
WEEKLY = Repeat("weekly", 2, datetime(2026, 12, 23, 9), (0, 2), None, date(2027, 1, 30))
MONTHLY = Repeat("monthly", 1, datetime(2026, 12, 25, 9), (4,), -1)

CASES: list[tuple[Payload, str]] = [
    (HeldCalls((HeldCall("a", {}, "Sent an email"), HeldCall("b", {}, "Tag it"))), "Sent an email; Tag it"),
    (ReminderSchedule(R), "Turn the porch light on (Wed 23 Dec 2026, 09:00) · May use: house do, mail send"),
    (ReminderSchedule(replace(R, repeat=WEEKLY, tools=None)),
     "Turn the porch light on (Wed 23 Dec 2026, 09:00, every 2 weeks on Mon, Wed until Sat 30 Jan 2027)"),
    (ReminderSchedule(replace(R, repeat=MONTHLY, tools=None, method="tidy")),
     "Turn the porch light on (Wed 23 Dec 2026, 09:00, every month on the last Fri) · Method: tidy"),
    (ReminderSchedule(replace(R, tools=None, ends_at=datetime(2026, 12, 25, 16, tzinfo=UTC))),
     "Turn the porch light on (Wed 23 Dec 2026, 09:00, checking until Fri 25 Dec 2026, 09:00)"),
    (ReminderChange(replace(R, tools=None), 40),
     "Change the reminder “Water the ferns” to: Turn the porch light on (Wed 23 Dec 2026, 09:00)"),
    (ReminderChange(replace(R, tools=None), 41),
     "Change a reminder to: Turn the porch light on (Wed 23 Dec 2026, 09:00)"),
    (MoneyRule(replace(R, person_id=2, tools=None, brief="Move it"), DepositRule("a", "Checking", 50_000)),
     "On a deposit into Checking of at least 500.00: For Sam: Move it"),
    (WatchSchedule(replace(R, brief="the build"), "claude_session", "s1", None, 3.0, None, "Say it is done", True),
     "Watch the build: Say it is done (for 3 hours, every time) · May use: house do, mail send"),
    (HouseChange(Change("delete", "automation", "a1", {}, ()), "delete the automation Porch (a1)"),
     "delete the automation Porch (a1)"),
    (HouseChange(Change("perform", "action", "recorder.purge_entities", {"keep_days": 0}, ("sensor.a", "sensor.b")),
                 "run recorder.purge_entities on 2 thing(s)"),
     'run recorder.purge_entities on 2 thing(s) (things: ["sensor.a", "sensor.b"], keep_days: 0)')]


@pytest.mark.parametrize(("payload", "line"), CASES)
def test_the_line_names_everything_that_decides_what_runs(payload: Payload, line: str) -> None:
    assert said(payload, KNOWN) == line


def test_a_reminder_is_never_worded_without_its_households_time() -> None:
    with pytest.raises(ValueError):
        said(ReminderSchedule(R), None)
