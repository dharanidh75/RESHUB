"""Exercise the actual routers against disposable local data, without production credentials."""
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from unittest.mock import patch

import uvicorn
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def fixture(root):
    engine = create_engine(f"sqlite:///{root}/workspace.db")
    with patch("sqlalchemy.create_engine", return_value=engine):
        from app.core.auth import verified_claims
        from app.core.api_errors import register_errors
        from app.models import Base, Folder, Note, Task, User
        from app.routers import tasks, folders, notes, resources, history, auth_router, calendar_router, chat
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        db.add(User(id=1, username="Test", firebase_uid="fixture", unique_id="demo", email="qa@example.org"))
        db.add(Folder(id=1, name="Research", user_id=1))
        db.add_all(Task(folder_id=1, text=f"Task {i}") for i in range(50))
        db.add_all(Note(folder_id=1, title=f"Note {i}", content="Research") for i in range(20))
    app = FastAPI()
    register_errors(app)
    app.dependency_overrides[verified_claims] = lambda: {"uid": "fixture"}
    for module in (tasks, folders, notes, resources, history, auth_router, calendar_router, chat):
        app.include_router(module.router)
    return app, engine


def browser_check(url, root):
    from playwright.sync_api import sync_playwright, expect
    subprocess.run(["node", "tests/buildWorkspace.mjs", str(root)], check=True,
                   cwd=Path(__file__).resolve().parents[2] / "frontend")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("TEST_CHROMIUM") or None)
        page = browser.new_page()
        page.set_default_timeout(10000)
        page.route(url + "/workspace", lambda route: route.fulfill(
            content_type="text/html", body='<link rel="stylesheet" href="/fixture.css"><div id="root"></div>'
            '<script src="/fixture.js"></script>'))
        for suffix in ("js", "css"):
            page.route(url + "/fixture." + suffix, lambda route, request, ext=suffix:
                       route.fulfill(path=root / ("fixture." + ext)))
        page.goto(url + "/workspace")
        page.locator(".tab-btn").last.click()
        page.locator(".todo-section .add_button, .section-header .add_button").first.click()
        page.get_by_placeholder("e.g. Write unit tests").fill("Verify retry")
        page.get_by_role("button", name="Add Task", exact=True).click()
        expect(page.locator(".todo-list").get_by_text("Verify retry", exact=True)).to_have_count(1)
        page.reload()
        page.locator(".tab-btn").last.click()
        expect(page.locator(".todo-list").get_by_text("Verify retry", exact=True)).to_have_count(1)
        page.get_by_label("Message ResHub").fill("hello")
        page.get_by_label("Send message").click()
        expect(page.get_by_role("log")).to_contain_text("How can I help with your research")
        page.get_by_label("Chat history").click()
        expect(page.locator(".history-card-title").first).to_be_visible()
        browser.close()
        print("Browser task creation, reload, streaming and history passed")


def main():
    with TemporaryDirectory() as tmp, socket.socket() as sock:
        root = Path(tmp)
        app, engine = fixture(root)
        sock.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:" + str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                sleep(0.05)
            if not server.started:
                raise RuntimeError("Fixture did not start")
            browser_check(url, root)
            subprocess.run([sys.executable, "-m", "locust", "-f", "scripts/load_check.py",
                            "--host", url, "--headless", "-u", "5", "-r", "5", "-t", "12s",
                            "--only-summary"], check=True, timeout=45)
        finally:
            server.should_exit = True
            thread.join(10)
            engine.dispose()


if __name__ == "__main__":
    main()
