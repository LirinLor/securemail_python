import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.document.router import router as document_router
from app.email.router import router as email_router
from app.exceptions import AppError, app_error_handler
from app.sync.router import router as sync_router
from app.sync.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="SecureMail",
    description="Digital signature, encryption, and email delivery system",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_exception_handler(AppError, app_error_handler)

app.include_router(auth_router, prefix="/api", tags=["auth"])
app.include_router(document_router, prefix="/api", tags=["documents", "keys"])
app.include_router(email_router, prefix="/api", tags=["email"])
app.include_router(sync_router, prefix="/api", tags=["sync", "reports"])


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok"}
