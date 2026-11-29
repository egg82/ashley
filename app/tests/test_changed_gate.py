"""Every tool that changes something shows it: a test shows its success result carries `changed=True`, or the tool is
exempt for a reason that is its own, or it is held until wired (`changed_tools_held.py`, which may only shrink)."""

from changed_tools_held import EXEMPT, HELD
from changed_tools_support import changing, marked, problems, proven, universe


def test_every_changing_tool_is_proven_exempt_or_held() -> None:
    tools, unread = universe()
    assert unread == []
    assert len(tools) > 40 and {"remind", "mail_send", "bench_add", "money_note", "watch"} <= tools
    assert problems(tools, proven(), set(HELD), set(EXEMPT)) == []


def test_a_tool_nobody_classified_a_stale_entry_and_a_wired_one_still_held_each_fail() -> None:
    tools = {"a", "b", "c"}
    assert problems(tools, {"a"}, {"b"}, {"c"}) == []
    assert len(problems(tools | {"new"}, {"a"}, {"b"}, {"c"})) == 1
    assert len(problems(tools, {"a", "b"}, {"b"}, {"c"})) == 1
    assert len(problems(tools, {"a"}, {"b", "gone"}, {"c"})) == 1
    assert len(problems(tools, {"a", "c"}, {"b"}, {"c"})) == 1


def test_the_scan_reads_a_name_given_as_a_constant_or_a_module_and_skips_a_read() -> None:
    source = ('A = ToolSpec("one", "d", {}, reads=True)\nB = ToolSpec("two", "d", {})\nC = ToolSpec(NAME, "d", {}, False)\n'
              'D = ToolSpec(mod.NAME, "d", {}, reads=flag)\n\ndef read(name):\n    return ToolSpec(name, "d", {}, reads=True)\n')

    class Mod:
        NAME = "four"

    assert changing(source, {"NAME": "three", "mod": Mod}) == ({"two", "three", "four"}, [])
    assert changing('ToolSpec(unknown, "d", {})', {}) == (set(), ["line 1"])


def test_a_changing_spec_named_by_a_helper_nobody_listed_fails_and_a_listed_helper_is_read_at_its_calls() -> None:
    unlisted = 'def make(name):\n    return ToolSpec(name, "d", {}, reads=flag)\n'
    assert changing(unlisted, {"name": "shadowed"}) == (set(), ["line 2"])
    listed = ('def _spec(name, t, p, h, r, reads):\n    return ToolSpec(name, t, {}, reads)\n\n'
              'A = _spec("five", "d", {}, (), [], False)\nB = _spec("six", "d", {}, (), [], True)\n')
    assert changing(listed, {}) == ({"five"}, [])


def test_a_mark_counts_only_on_a_test_that_reads_changed() -> None:
    source = ('@pytest.mark.changes("a", "b")\ndef test_x():\n    assert got.changed\n\n'
              '@pytest.mark.changes("c")\ndef test_y():\n    assert got.ok\n')
    assert marked(source) == {"a", "b"}
