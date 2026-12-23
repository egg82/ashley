"""Which of the content-hashed images CI has to build: those a registry does not answer for. One job asks for all six, so
ci.yml starts a build job only for a missing one. An inspect that fails for any reason, an unreachable registry included,
means build.

    python tools/ci_images.py <repo> ...    print `missing=<JSON list>`, one {image, context, local} per image to build"""
import json
import subprocess
import sys
from collections.abc import Callable

import ci_image_hash

# (image, build context, its hash). Each image's in-image tests are steps of ci.yml's `hashed-images` job.
IMAGES: tuple[tuple[str, str, Callable[[], str]], ...] = (
    ("ashley-look", "deploy/look", ci_image_hash.look_hash),
    ("ashley-media", "deploy/media", ci_image_hash.media_hash),
    ("ashley-cad", "deploy/cad", ci_image_hash.cad_hash),
    ("ashley-circuit", "deploy/circuit", ci_image_hash.circuit_hash),
    ("ashley-python-run", "deploy/python-run", ci_image_hash.python_run_hash),
    ("ashley-mail-bridge", "deploy/mail-bridge", ci_image_hash.bridge_hash),
)


def registry_has(ref: str) -> bool:
    return subprocess.run(["docker", "buildx", "imagetools", "inspect", ref], capture_output=True).returncode == 0


def missing(repos: list[str], has: Callable[[str], bool] = registry_has) -> list[dict[str, str]]:
    """The images some repository of `repos` lacks."""
    wanted: list[dict[str, str]] = []
    for image, context, digest in IMAGES:
        local = f"{image}:{digest()}"
        absent = next((repo for repo in repos if not has(f"{repo}/{local}")), None)
        if absent is None:
            print(f"{local} is in every registry: nothing to build", file=sys.stderr)
        else:
            print(f"{absent}/{local} is missing: building", file=sys.stderr)
            wanted.append({"image": image, "context": context, "local": local})
    return wanted


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit("name at least one repository")
    print("missing=" + json.dumps(missing(sys.argv[1:]), separators=(",", ":")))
