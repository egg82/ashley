"""Her tools for a camera's live feed or a still picture from it on the screens, as the model is offered them. Both change what people see, so, as
`screen_add` and the other screen tools are, they are `outside=False` (the result is her own confirmation) and judged."""

from ..inference.model import ToolSpec

SHOW = "screen_show_camera"
CLEAR = "screen_clear_camera"
PICTURE = "screen_show_picture"
INSTRUCTIONS = ("screen_show_camera puts a camera's live video on the screens someone is looking at (the hall screen "
                "when someone is home, and the open page of each household member, yours included), by the camera id `cameras` gives. "
                "It slides in, plays without sound, leaves by itself after a short while and can be swiped away. Use it "
                "when seeing the camera matters now, say so in a line, and never for a look you only need yourself: "
                "camera_look is that. screen_show_picture puts one still picture there the same way, when the picture is "
                "what matters: what a camera's detector captured (its recording id from camera_recordings), or a look now "
                "through a camera that gives no live video. screen_clear_camera takes either off every screen. A camera that is not one you may look "
                "through, or gives no live video, is refused, and so is a show that no screen in reach is open and in the "
                "foreground to receive: say nobody saw it.")


def specs() -> tuple[ToolSpec, ...]:
    return (
        ToolSpec(SHOW, "Put the camera's live video on the screens that are open and in the foreground. Returns how many "
                 "screens it went to; a refusal, `no_one_looking`, when no screen in reach is open and in the "
                 "foreground: nobody saw it, so say so.",
                 {"type": "object", "required": ["camera"], "properties": {
                     "camera": {"type": "string", "description": "the camera, by the id cameras gives"}}},
                 outside=False, tier="judged"),
        ToolSpec(PICTURE, "Put one still picture from a camera on the screens that are open and in the foreground. Returns "
                 "how many screens it went to; a refusal, `no_one_looking`, when no screen in reach is open and in the "
                 "foreground: nobody saw it, so say so.",
                 {"type": "object", "required": ["camera"], "properties": {
                     "camera": {"type": "string", "description": "the camera, by the id cameras gives"},
                     "recording": {"type": "string", "description": "what its detector captured, by the id "
                                   "camera_recordings gives; left out for what the camera shows now"}}},
                 outside=False, tier="judged"),
        ToolSpec(CLEAR, "Take the camera's live video or picture off every screen.", {"type": "object", "properties": {}},
                 outside=False, tier="judged"))
