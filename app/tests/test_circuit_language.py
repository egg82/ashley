"""The `circuit` language and piece kind: a third profile of the one Sandbox, run in the image the app is given as
`CIRCUIT_IMAGE` (pinned by digest, needing the sandbox settings) and not offered without it; a `circuit` piece is code
whose Run offers `circuit`; and a circuit run shows under her answer as any run does."""

import ssl
import typing
from collections.abc import Callable, Coroutine, Generator
from datetime import UTC, datetime
from typing import Any

import pytest
from ashley import services, wiring_sandbox as wiring
from ashley.api.run_models import ChatRun
from ashley.runs import config
from ashley.runs.config import Profile
from ashley.runs.model import Language
from ashley.runs.sandbox import Sandbox
from ashley.settings import Settings, from_env
from ashley.workshop import rules
from speech_support import no_whisper

CIRCUIT = "registry.example/ashley-circuit@sha256:" + "e" * 64
CAD = "registry.example/ashley-cad@sha256:" + "c" * 64
SANDBOX = {"sandbox_token_file": "/token", "sandbox_ca_file": "/ca"}


@pytest.fixture(autouse=True)
def no_ca(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    plain = ssl.create_default_context

    def without_file(cafile: str) -> ssl.SSLContext:
        return plain()

    monkeypatch.setattr(ssl, "create_default_context", without_file)
    yield
    services.unregister(Sandbox)


def wired(settings: Settings) -> Sandbox:
    closers: list[Callable[[], Coroutine[Any, Any, None]]] = []
    wiring.wire_sandbox(settings, closers, no_whisper)
    return services.get(Sandbox)


def test_the_shipped_profile_is_a_minute_one_cpu_and_a_gibibyte_with_no_image() -> None:
    loaded = config.load()
    assert loaded.languages["circuit"] == Profile("", 120, 240, "1", "500m", "1Gi", 32, 8 * 1024 * 1024, 8 * 1024 * 1024,
                                                  artifact_suffixes=(".svg", ".net", ".kicad_sch", ".kicad_pro", ".kicad_pcb", ".glb", ".zip", ".csv"))
    assert loaded.profile("circuit") is None and "circuit" not in loaded.offered()


def test_the_environment_variable_is_read_and_trimmed() -> None:
    env = {"DATABASE_URL": "postgresql://x", "CIRCUIT_IMAGE": f" {CIRCUIT}\n", **{k.upper(): v for k, v in SANDBOX.items()}}
    assert from_env(env).circuit_image == CIRCUIT


def test_the_image_needs_the_sandbox_settings() -> None:
    with pytest.raises(ValueError, match="CIRCUIT_IMAGE needs"):
        Settings(database_url="postgresql://x", build_version="t", circuit_image=CIRCUIT)


def test_an_image_pinned_by_digest_makes_the_sandbox_run_circuits() -> None:
    assert wired(Settings(database_url="postgresql://x", build_version="t", circuit_image=CIRCUIT,
                          **SANDBOX)).languages() == ("python", "circuit")
    services.unregister(Sandbox)
    assert wired(Settings(database_url="postgresql://x", build_version="t", circuit_image=CIRCUIT, cad_image=CAD,
                          **SANDBOX)).languages() == ("python", "build123d", "circuit")


def test_a_floating_tag_is_refused() -> None:
    with pytest.raises(ValueError, match="pinned"):
        wired(Settings(database_url="postgresql://x", build_version="t", circuit_image="registry.example/c:latest",
                       **SANDBOX))


def test_a_circuit_piece_is_code_in_the_circuit_language() -> None:
    kind = rules.load().kinds["circuit"]
    assert (kind.family, kind.format, kind.language, kind.label) == ("stored", "code", "circuit", "Circuit")


def test_a_circuit_run_is_a_run_language_and_shows_under_her_answer() -> None:
    assert "circuit" in typing.get_args(Language)
    shown = ChatRun(id=1, language="circuit", script="", stdin="", started_at=datetime.now(UTC), finished_at=None,
                    result=None, exit_code=None, stdout="", stderr="", cut=False, made=[], skipped=[])
    assert shown.language == "circuit"
