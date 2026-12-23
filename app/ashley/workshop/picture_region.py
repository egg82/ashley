"""A location in a picture's own terms: a rectangle in fractions of its width and height, from (`x`, `y`) at its top
left, `w` wide and `h` tall, of the picture as it is shown upright. So it holds at any size the picture is drawn. These
are the terms of a look's `region` (`ashley.looks.pictures.Region`): what she looked at closely and what she points at
are one thing. The smallest she may name is a look's smallest too, held by her tool."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Region:
    x: float
    y: float
    w: float
    h: float


def holds(region: Region) -> bool:
    """Whether `region` has some width and height and lies inside the picture."""
    return region.x >= 0 and region.y >= 0 and region.w > 0 and region.h > 0 and region.x + region.w <= 1 and region.y + region.h <= 1
