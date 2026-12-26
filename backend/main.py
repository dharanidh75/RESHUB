import asyncio
import logging
from contextlib import asynccontextmanager
from app.integrations.account_cleanup import delete_identity
from app.db.session import SessionLocal
from app.services.user import retry_pending
from app.jobs.index_jobs import recover_pending
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import run_in_threadpool

from app.core.api_errors import register_errors
from app.core.bootstrap import initialize
from app.routers import health, calendar_router, plans, auth_router, folders, resources, notes, tasks, chat, history, document, drive_router
from app.core.settings import ORIGINS


async def maintenance_loop(stop: asyncio.Event, job, *args):
    while not stop.is_set():
        try:
            await run_in_threadpool(job, SessionLocal, *args)
        except Exception as exc:
            logging.error("maintenance_failed job=%s error=%s", job.__name__, type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), 60)
        except asyncio.TimeoutError:
            continue


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.readiness = await run_in_threadpool(initialize)
    stop = asyncio.Event()
    workers = [asyncio.create_task(maintenance_loop(stop, retry_pending, delete_identity)),
               asyncio.create_task(maintenance_loop(stop, recover_pending))]
    try:
        yield
    finally:
        stop.set()
        await asyncio.gather(*workers)


app = FastAPI(title="ResHub API", version="3.0.0", lifespan=lifespan)
register_errors(app)
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.get("/ping")
def ping():
    return {"status": "alive"}


app.include_router(health.router)
app.include_router(auth_router.router)
app.include_router(plans.router)
app.include_router(calendar_router.router)
app.include_router(folders.router)
app.include_router(resources.router)
app.include_router(notes.router)
app.include_router(tasks.router)
app.include_router(chat.router)
app.include_router(history.router)
app.include_router(document.router)
app.include_router(drive_router.router)


@app.get("/")
def root():
    return {"message": "ResHub API running 🚀"}