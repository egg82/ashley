"""The body formats code checks on every Add and Edit (`decide`), and the refusal for a body that is not empty and fails
the check."""

from collections.abc import Callable, Mapping
from types import MappingProxyType

from . import (automation_config, camera_piece, capture, chart, checklist, embed, facts, interactive, job_body, print_piece, reader, recipe, screen_controls, session_piece, stored_file,
               wake_rule)
from .reasons import Reason
from .rules import BodyFormat

BODIES: Mapping[BodyFormat, tuple[Callable[[str], bool], Reason]] = MappingProxyType({
    "automation": (automation_config.well_formed, "bad_automation"),
    "wake": (wake_rule.well_formed, "bad_wake"),
    "facts": (facts.well_formed, "bad_facts"),
    "chart": (chart.well_formed, "bad_chart"),
    "interactive": (interactive.well_formed, "bad_interactive"),
    "capture": (capture.well_formed, "bad_capture"),
    "checklist": (checklist.well_formed, "bad_checklist"),
    "site": (embed.site_well_formed, "bad_site"),
    "video": (embed.video_well_formed, "bad_video"),
    "reader": (reader.well_formed, "bad_reader"),
    "recipe": (recipe.well_formed, "bad_recipe"),
    "image": (stored_file.image_well_formed, "bad_file"),
    "clip": (stored_file.clip_well_formed, "bad_file"),
    "audio": (stored_file.audio_well_formed, "bad_file"),
    "file": (stored_file.file_well_formed, "bad_file"),
    "controls": (screen_controls.well_formed, "bad_controls"),
    "job": (job_body.well_formed, "bad_body"),
    "session": (session_piece.well_formed, "bad_session"),
    "camera": (camera_piece.well_formed, "bad_camera"),
    "print": (print_piece.well_formed, "bad_print"),
})
