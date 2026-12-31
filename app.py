"""GTM OS: one sign-in protected dashboard. Needs APP_PASSWORD, APP_SECRET and SUPABASE_DB_URL."""
import os, hmac, hashlib, time, pathlib
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import leads

PASSWORD = os.environ.get("APP_PASSWORD", "")
SECRET = os.environ.get("APP_SECRET", "").encode()
READY = bool(PASSWORD and SECRET)   # without both, nobody can sign in
HERE = pathlib.Path(__file__).parent
COOKIE, HOURS = "gtm_os", 12

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


def _sign(exp: int) -> str:
    return f"{exp}.{hmac.new(SECRET, str(exp).encode(), hashlib.sha256).hexdigest()}"


def signed_in(request: Request) -> bool:
    if not READY: return False
    try:
        token = request.cookies.get(COOKIE, "")
        exp = int(token.split(".", 1)[0])
        return exp > time.time() and hmac.compare_digest(token.encode(), _sign(exp).encode())
    except ValueError:
        return False


class Login(BaseModel):
    password: str


@app.post("/api/login")
def login(body: Login, response: Response):
    if not READY: raise HTTPException(503, "sign-in is not set up")
    if not hmac.compare_digest(body.password.encode(), PASSWORD.encode()):
        time.sleep(1); raise HTTPException(401, "wrong password")
    response.set_cookie(COOKIE, _sign(int(time.time()) + HOURS * 3600), httponly=True, secure=True, samesite="strict", max_age=HOURS * 3600)
    return {"ok": True}


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE); return {"ok": True}


@app.get("/healthz")
def health(): return {"ok": True}


@app.get("/")
def index(request: Request):
    if signed_in(request): return leads.page()
    return FileResponse(HERE / "web" / "login.html", headers={"Cache-Control": "no-store"})


@app.post("/api/leads/save")
async def save(request: Request):
    if not signed_in(request): raise HTTPException(401, "login required")
    try: return leads.save(await request.json())
    except (ValueError, TypeError, AttributeError) as e: raise HTTPException(400, str(e)[:200])
