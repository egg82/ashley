"""What a bench tool call returns to the model, and its `tools.call` line: the tool, bench, command type, seq, piece id
and outcome, never a title or a body."""

import json
import logging
import time

from .. import logs
from ..inference.model import ToolCall, ToolResult
from ..workshop import chart
from ..workshop.commands import Reason

log = logging.getLogger("ashley.tools")

# Not a workshop Reason: a NUL never becomes a command, the Workshop raises ValueError first.
BAD_TEXT_HINT = "a title or body may not hold a NUL character"

HINTS: dict[Reason, str] = {
    "not_checklist": "only a checklist piece has items to tick",
    "bad_checklist": 'a checklist body is {"items": [{"id", "text", "done", "group", "how_much"}]}: id a positive integer unique '
                     "in the piece and kept for the life of the item, text up to 200 characters, done true or false, group "
                     "(the heading it sits under, up to 60) and how_much (up to 40) optional",
    "no_such_item": "the checklist holds no item with that id",
    "already_ticked": "that item is already so",
    "unknown_kind": "that kind of piece does not exist; bench_read lists the kinds",
    "bad_title": "a title is not empty and not longer than the bench allows",
    "too_long": "the body is longer than its kind allows; bench_read lists each kind's max_chars",
    "full": "the bench holds as many pieces as it can; archive or remove one first",
    "no_such_piece": "no piece with that id is on the bench (or, to restore, on its shelf); read it again",
    "bad_place": "that order is past the last piece",
    "held": "a person is holding that piece in place on the screen: say it is held, and leave it where it is",
    "stale_base": "the piece changed since you read it: read it again and redo your edit on what is there now",
    "nothing_to_undo": ("that seq is not a recent change the bench accepted: an undo cannot be undone, nor a change among the bench's "
                       "older commands; undo_next in bench_read names one that can"),
    "changed_since": "what that change touched has changed since, so it cannot be undone",
    "not_runnable": "only a code piece can be run",
    "bad_automation": "an automation piece's body is Home Assistant's automation config as one JSON object (alias, "
                      "description, triggers, conditions, actions, mode), with no id; house_automation gives one",
    "bad_site": "a site piece's body is one https URL and nothing else, and not a YouTube or Vimeo page: a video is a "
                'video piece with body {"url": <the video\'s watch URL>}',
    "bad_video": 'a video piece\'s body is a JSON object like {"url": "https://www.youtube.com/watch?v=...", "start": 90} '
                 "(start optional, whole seconds): the page of one specific video on YouTube or Vimeo (never a search, channel or "
                 "playlist page: find the video first), or a direct .mp4/.webm/.ogv/.m4v/.mov file",
    "not_installable": "only an automation piece can be installed",
    "incomplete": "it needs an alias, at least one trigger and at least one action before it can be installed",
    "no_proposal": "that is not a proposal of this piece waiting to be installed",
    "needs_person": "only the person installs an automation or undoes an install: ask them to, on the piece",
    "bad_wake": "a wake rule's body is one JSON object of exactly event (the slug its wake action sends), brief (what "
                "to do on that wake, short) and tools (the names that turn may use), and optionally greets (true or "
                "false; true when the wake is a greeting, so code decides whether and how fully to say it; absent or "
                "false, what you write goes out when you say it is worth saying), who (a person.* entity id) and what "
                "(a slug): set, the rule answers only a wake whose who or what is exactly that; when several rules "
                "answer one wake, the one setting the most of who and what runs, and a tie runs none; speaker, a "
                "media_player.* entity id from the house, says the turn aloud there instead of on the phone; device, "
                "the id of one of the household's paired kiosks (a household_devices row with screen true), announces it on that screen instead, never with speaker)",
    "bad_facts": 'a facts piece\'s body is {"items": [{"name", "value", "unit", "source", "tolerance", "ref", "given"}]}: '
                        "name an identifier unique in the piece, value a finite number, unit mm (every length in millimetres), deg, "
                        "count, g (grams), ml (millilitres) or min (minutes), source measured, datasheet, accepted, bound or guessed, "
                        "tolerance an optional ± of 0 or more (above 0 on a bound row), ref optional text up to 200 characters, "
                        "given optionally the name of a choice row in the "
                        "same piece that the number belongs to. A choice row is "
                        '{"kind": "choice", "name", "label", "value", "options", "source", "turn", "piece", "ref"}: label (up to 60 '
                        "characters) and value (up to 80) plain words, options optionally 2 to 6 such values with value one of "
                        "them, source stated, seen, datasheet, accepted or guessed, turn (the person's turn that says it) only with "
                        "stated or accepted, piece (the bench piece it comes from) only with seen or datasheet",
    "bad_chart": 'a chart piece\'s body is {"type": "line", "bar" or "scatter", "x": {"type": "number", "time" or "category", '
                 '"label", "unit"}, "y": {"label", "unit"}, "series": [{"name", "points": [[x, y], ...]}], "note", "source"}: '
                 'note and source optional, unit "" when there is none, series names distinct, at most '
                 f'{chart.MAX_SERIES} series of {chart.MAX_POINTS} points. A time x is YYYY-MM-DD or YYYY-MM-DDTHH:MM, no '
                 'zone. y is a number, or null where it is missing (never 0 for missing), with at least one number. A '
                 f'line or bar series names each x once; a bar chart\'s x type is category, at most {chart.MAX_BAR_CATEGORIES} of them',
    "bad_interactive": "an interactive piece's body is one HTML page with its style and script inline: something on it (an "
                       "element or a script), every <script> and <style> closed, and no <link> element anywhere in it: styles go "
                       "inline in a <style> (a <select> holds only <option>, <optgroup> and <hr>)",
    "confirmed_measurement": "that edit changes the number or choice of a row whose source is not guessed and keeps where it "
                             "came from (a number's source and ref, a choice's source, turn and piece): a confirmed row "
                             "changes only when the person gives a new answer or a new source exists, and the row then says "
                             "which; otherwise leave the row as it was",
    "bad_citation": "a choice row that is stated or accepted names in turn the person's turn in this talk that says it, and "
                    "one that is seen or datasheet names in piece the image, file, reader, site or recipe piece on this "
                    "bench it comes from; if nothing the person said or no piece settles it, its source is guessed",
    "not_video": "only a video, clip or audio piece has a player to cue",
    "bad_reader": "a reader piece is put up by result, the number of a page that was read; its body is not written by hand",
    "bad_recipe": "a recipe piece is put up by result, the number of a page that was read, with serves; its body is not written by hand",
    "not_reader": "only a reader piece has a passage to highlight, a code piece lines, an image a region and a model parts; "
                  "a circuit's source is folded away and no other piece is pointed at",
    "not_model": "only a model piece has parts to point at",
    "bad_passage": "those words or lines are not in the piece's text; copy a quote from bench_read_piece",
    "bad_file": "an image or file piece is made from bytes (a person's upload, or bench_add_file for what you made), and "
                "its content is never edited, only its title",
    "bad_controls": "a controls piece's body is a list of at most 12 buttons, each an id, label (1 to 40 characters), action "
                    "and entity_id; screen_buttons builds it",
    "already_shown": "the screen already has a piece of that kind: move or resize it instead",
    "required": "the screen always keeps its conversation, so the hall can ask you to put things back",
    "bad_body": "a job piece is written by the jobs' runner alone: it is neither added nor edited by hand; a job is "
                "handed off with bench_hand_off and cancelled with bench_job_cancel",
    "bad_cue": "seek takes seconds from the start, 0 or more and under 100 hours; play and pause take none",
    "bad_rows": "only a facts piece's current choice rows can be shown, each once; read the piece again",
    "bad_link": "a link joins two different pieces, by a kind bench_link offers",
    "already_linked": "those pieces are already linked so; nothing changed",
    "not_linked": "there is no such link to take away; bench_read lists each piece's links",
    "already_saved": "that piece is already saved; nothing changed",
    "not_saved": "that piece is not saved, so there is nothing to unsave",
    "bad_camera": 'a camera piece\'s body is {"connection": <n>, "camera": "<id>"}, both as cameras gives them',
    "bad_capture": 'a capture piece\'s body is {"file": <piece id>}, the id of a file piece on this bench holding a VCD, '
                   'a CSV sigrok-cli wrote or a Keysight XY-value CSV; any other file is first rewritten as a VCD in a run. '
                   'Only what the file leaves out may be added: "sample_rate" (samples a second) and "channels" '
                   '[{"name" as in the file, "label", "unit"}], never a guess',
    "bad_print": 'a print piece\'s body is {"print": "<item_id>", "queued_at": "<queued_at>"}, both as printing_queue '
                 'answered',
    "bad_session": 'a session piece\'s body is {"source": "herdr", "session": "<id>"} and, for a person with more '
                   'than one machine, "machine": "<its name>", as claude_sessions lists them',
}


def ok(call: ToolCall, started: float, body: dict[str, object], *, outside: bool | None = None,
       **fields: object) -> ToolResult:
    """A success result of `body`; `outside` is `ToolResult.outside`."""
    _logged(call, started, "ok", fields)
    return ToolResult(call.id, json.dumps(body, ensure_ascii=False), outside=outside)


def failed(call: ToolCall, started: float, outcome: str, reason: str, **fields: object) -> ToolResult:
    """An error result saying `outcome` and `reason`, which name no argument value; `closed` from a `bench` names it in
    `ToolResult.closed`."""
    _logged(call, started, outcome, fields)
    bench = fields.get("bench")
    return ToolResult(call.id, f"{outcome}: {reason}", is_error=True,
                      closed=bench if outcome == "closed" and isinstance(bench, int) else None)


def _logged(call: ToolCall, started: float, outcome: str, fields: dict[str, object]) -> None:
    logs.info(log, "tools.call", tool=call.name, outcome=outcome, **fields,
              duration_ms=int((time.monotonic() - started) * 1000))
