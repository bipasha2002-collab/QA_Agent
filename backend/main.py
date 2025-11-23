from __future__ import annotations

from fastapi import FastAPI

from backend.routes import api

app = FastAPI(title="QA Agent Backend", version="1.0.0")
app.include_router(api.router)


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
