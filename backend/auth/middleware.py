from fastapi import Request
from fastapi.responses import JSONResponse


_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def browser_security(request: Request, call_next):
    if request.method not in _SAFE_METHODS and request.headers.getlist("origin") != [
        request.app.state.auth.settings.origin
    ]:
        response = JSONResponse({"detail": "Request origin is not allowed."}, status_code=403)
    else:
        response = await call_next(request)

    response.headers["Cache-Control"] = "no-store"
    return response
