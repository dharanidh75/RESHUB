from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from api_errors import register_errors
from bootstrap import initialize
from routers import auth_router, folders, resources, notes, tasks, chat, history, document, drive_router
from settings import ORIGINS


@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_in_threadpool(initialize)
    yield


app = FastAPI(title="ResHub API", version="3.0.0", lifespan=lifespan)
register_errors(app)
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.get("/ping")
def ping():
    return {"status": "alive"}


app.include_router(auth_router.router)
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