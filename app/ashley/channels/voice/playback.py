"""A stored clip turned into her voice, for the clip route to stream."""

from ... import services
from ...inference.inference import Inference, InferenceUnavailable
from ..lexicon import Respelled
from ..lexicons import Lexicons
from ..voiced import Voiced
from .clips import Clip, Clips, ClipsUnavailable


class PlaybackUnavailable(Exception):
    """The clip could not be read, or no speech route started. Transient."""


async def speech_for(token: str, timings: bool = False) -> tuple[Clip, Voiced] | None:
    """The clip `token` names and `Inference.speak` of its text, started; None when the token names no clip or an
    expired one. With `timings` the speaker is asked for them when they can be mapped onto the text a screen holds for
    the clip (`Clip.line`, which the body is the respelling of); when they cannot, it is not asked. Raises
    PlaybackUnavailable."""
    try:
        clip = await services.get(Clips).get(token)
        if clip is None:
            return None
        respelled = await _respelled(clip) if timings else ()
        speech = await services.get(Inference).speak(
            "speak", clip.body, timings=timings and respelled is not None, household_id=clip.household_id)
        return clip, Voiced(speech, clip.body, respelled or ())
    except (ClipsUnavailable, InferenceUnavailable) as e:
        raise PlaybackUnavailable() from e


async def _respelled(clip: Clip) -> tuple[Respelled, ...] | None:
    """What turns the page's text of `clip` into its body; None when that cannot be told (the household's words have
    changed since, or it is not known)."""
    if clip.line is None or clip.line == clip.body:
        return ()
    if clip.household_id is None:
        return None
    text, spans = (await services.get(Lexicons).of(clip.household_id)).respell_spans(clip.line)
    return spans if text == clip.body else None
