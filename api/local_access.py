"""Browser origin and host checks for the loopback demo. No remote users."""
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

HOSTS = {f"{host}:{port}" for host in ("127.0.0.1", "localhost") for port in (8010, 5173)}
ORIGINS = {"http://" + host for host in HOSTS}


class LocalAccess:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in {"http", "websocket"}:
            headers = Headers(scope=scope)
            host = headers.get("host")
            test = (scope.get("client") or ("",))[0] == "testclient" and host == "testserver"
            if (not test and host not in HOSTS) or headers.get("origin") not in ORIGINS | {None}:
                if scope["type"] == "websocket":
                    await send({"type":"websocket.close","code":1008})
                else:
                    await JSONResponse({"detail":"Local access only"},403)(scope,receive,send)
                return
        await self.app(scope, receive, send)
