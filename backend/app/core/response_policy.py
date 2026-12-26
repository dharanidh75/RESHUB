"""Apply API response defaults without buffering files or streamed chat."""
from typing import Any


class ResponsePolicy:
    def __init__(self, app: Any):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def forward(message):
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                headers[:] = [(k, v) for k, v in headers if k.lower() not in
                              (b"cache-control", b"x-content-type-options", b"referrer-policy")]
                headers.extend([(b"cache-control", b"private, no-store"),
                                (b"x-content-type-options", b"nosniff"),
                                (b"referrer-policy", b"no-referrer")])
            await send(message)

        await self.app(scope, receive, forward)
