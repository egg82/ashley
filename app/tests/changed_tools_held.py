"""How each changing tool shows what it changed (`test_changed_gate.py`). A tool is proven by a test marked
`@pytest.mark.changes`, `EXEMPT` for a reason that is a property of the tool, or `HELD` until it is wired: `HELD` may
only shrink; never add an entry to let a tool through."""

BENCH = "its change is a command of the bench, shown as one line from the bench's log (`channels.bench_changes`)"
VIEW = "it changes what the person's screen shows, which nothing stored holds"
TURN = "it changes nothing the person can go and see"

PROPOSAL = "it only proposes: nothing changes until the person says yes, and the tool that takes it shows the change"
CARRIED = "it runs the calls held for the person's yes, and each shows its own line (`Outside._carry`)"

EXEMPT: dict[str, str] = {
    **dict.fromkeys(("bench_add", "bench_edit", "bench_replace", "bench_move", "bench_remove", "bench_archive",
                     "bench_restore", "bench_undo", "bench_link", "bench_rename", "bench_add_file", "bench_make_image",
                     "bench_add_printables_file", "bench_add_from_git", "bench_transcribe", "bench_propose_install",
                     "bench_run", "bench_simulate"), BENCH),
    **dict.fromkeys(("bench_cue", "bench_point", "bench_stage", "move_page", "screen_show_camera",
                     "screen_show_picture", "screen_clear_camera"), VIEW),
    **dict.fromkeys(("run_code", "decline", "decline_reminder", "house_decline"), TURN),
    "remind_on_money": PROPOSAL,
    "carry_out": CARRIED,
}
HELD: dict[str, str] = {
    "bench_work": "sets the bench's kinds of work; its tests are the skills contract suite, written blind",
    "skill_edit": "live or proposed by the skill's pin; its tests are the skills contract suite, written blind",
    "skill_rollback": "live or proposed by the skill's pin; its tests are the skills contract suite, written blind",
    "bench_hand_off": "the jobs it starts run in workers, so what changed is not known when it returns",
    "bench_job_cancel": "a job in a worker stops later, so what changed is not known when it returns",
    "browser_act": "an act on a web page: whether it changed anything is not known to the tool",
    "bench_dismiss": "answers a tidy finding, which no page lists yet",
}
