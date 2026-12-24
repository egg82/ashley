"""The app factory: `uvicorn ashley.main:create_app --factory`, port 8080."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from . import logs, services, settings as settings_module, wiring, wiring_singletons
from .api import (accounts, admin_gate, bench_choices, bench_files, bench_jobs, bench_runs, bench_saved, bench_search, bench_talk, bench_turn_undo, bench_versions, benches, camera_piece, chat, chat_continue, chat_drops, chat_projects, chats, claude_screen, connection_devices, connection_holders, connection_oauth, connection_settings, connections, device_controls, device_writes, devices, errand_card, files, find, health, history, household, household_voice, house, kiosk, lexicon, look, mail_bridge, mail_bridge_login,
                  kiosk_device, live, memory, messages, model_catalogue, outside_actions, people, person, persona, print_piece, captures, push, ready, reminders, screen_feed, screens, signin, signin_waiting, skills, spend, spend_budgets, spend_routes, spoken,
                  trust, validation, voice_clips, voice_enrol, voice_turns, wakes, work)
from .api.access import AccessLog
from .api.contract import operation_id
from .db.database import Database
from .web import assetlinks, legal
from .web.static import mount_client


ROUTED = (health, ready, messages, wakes, voice_clips, voice_turns, signin, memory, voice_enrol, outside_actions, reminders,
           accounts, connections, connection_oauth, connection_holders, connection_settings, connection_devices, mail_bridge,
           mail_bridge_login, devices, device_controls, device_writes, spend, spend_budgets, spend_routes, model_catalogue, lexicon, household, household_voice,
           people, signin_waiting, persona, chat, chats, chat_continue, chat_projects, chat_drops, history, find, live, push, screens, house, kiosk, screen_feed, spoken, bench_search, bench_saved, benches, bench_turn_undo, bench_talk, bench_runs,
           bench_choices, bench_jobs, bench_files, bench_versions, claude_screen, camera_piece, print_piece, captures, files, look, skills, trust, work, errand_card, legal, assetlinks)
"""Every route module, included in this order (an earlier path wins a clash)."""


def create_app(settings: settings_module.Settings | None = None, database: Database | None = None) -> FastAPI:
    """Wire the services and build the app; `settings` defaults to the environment's, and `database` to a pool over
    `settings.database_url` with production's timeouts."""
    settings = settings or settings_module.from_env()
    logs.setup()
    closers = wiring.wire(settings, database=database)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        database = services.get(Database)
        await database.open()
        running = [asyncio.create_task(job) for job in (*wiring.warmups(settings), *wiring_singletons.singletons(settings, wiring.leased()))]
        try:
            yield
        finally:
            for task in running:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            for close in closers:
                await close()
            await database.close()

    app = FastAPI(title="Ashley", version="1", lifespan=lifespan, generate_unique_id_function=operation_id,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.add_middleware(AccessLog)
    for module in ROUTED:
        app.include_router(module.router)
    app.add_exception_handler(messages.Unauthorized, messages.unauthorized)
    app.add_exception_handler(messages.Unavailable, messages.unavailable)
    app.add_exception_handler(messages.RateLimited, messages.rate_limited)
    app.add_exception_handler(person.NotSignedIn, person.not_signed_in)
    app.add_exception_handler(person.CrossSite, person.cross_site)
    app.add_exception_handler(person.SessionsDown, person.sessions_down)
    app.add_exception_handler(admin_gate.NotAdmin, admin_gate.not_admin)
    app.add_exception_handler(kiosk_device.NotPaired, kiosk_device.not_paired)
    app.add_exception_handler(RequestValidationError, validation.invalid_request)
    mount_client(app)
    return app
