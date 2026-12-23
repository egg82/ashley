"""Which images CI builds (tools/ci_images.py): one a registry lacks or cannot answer for, never one all of them hold."""
from pathlib import Path

import pytest

from tools import ci_images

ROOT = Path(__file__).resolve().parents[2]
REPOS = ["hub.example/owner", "ghcr.example/owner"]
NAMES = [image for image, _, _ in ci_images.IMAGES]


def test_nothing_is_built_when_every_registry_holds_every_image() -> None:
    assert ci_images.missing(REPOS, has=lambda ref: True) == []


@pytest.mark.parametrize("lacking", REPOS)
def test_an_image_one_registry_lacks_is_built(lacking: str) -> None:
    wanted = ci_images.missing(REPOS, has=lambda ref: not ref.startswith(f"{lacking}/ashley-cad:"))
    assert [w["image"] for w in wanted] == ["ashley-cad"]
    assert wanted[0]["context"] == "deploy/cad" and wanted[0]["local"].startswith("ashley-cad:")


@pytest.mark.parametrize("status,built", [(0, []), (1, NAMES)])
def test_a_registry_that_cannot_answer_means_build(status: int, built: list[str], tmp_path: Path,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    docker = tmp_path / "docker"
    docker.write_text(f"#!/bin/sh\necho 'dial tcp: connection refused' >&2\nexit {status}\n")
    docker.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert [w["image"] for w in ci_images.missing(REPOS)] == built


def test_every_image_is_built_from_a_context_that_exists() -> None:
    assert len(NAMES) == 6
    assert all((ROOT / context / "Containerfile").is_file() for _, context, _ in ci_images.IMAGES)
