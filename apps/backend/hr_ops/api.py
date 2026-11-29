import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from .contracts import HireConfirmedEvent
from .persistence import database, Base, OnboardingCase
from .service import confirm, view, Conflict, scoped_cases
from .auth import load_principals, require_role, Role, Principal
from .worker import tick
from . import data_policy
from .settings import ConfigError

logger = logging.getLogger("hr_ops")

def create_app(url: str | None = None) -> FastAPI:
    policy = data_policy.load_policy(data_policy.POLICY_PATH)
    if not os.environ.get("DEMO_HR_TOKEN") and not os.environ.get("DEMO_PRINCIPALS"):
        raise ConfigError("missing required environment variable: DEMO_HR_TOKEN or DEMO_PRINCIPALS")
    principals = load_principals(os.environ)
    engine, factory = database(url)
    @asynccontextmanager
    async def lifespan(app):
        if os.getenv("ADAPTER_MODE", "mock") != "mock":
            raise RuntimeError("only synthetic mock mode is implemented")
        if engine.dialect.name == "sqlite":
            Base.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(title="HR Operations · local synthetic demo", lifespan=lifespan)
    app.state.data_policy = policy
    app.state.factory = factory
    app.state.principals = principals

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Never echo rejected inputs, including unknown sensitive field names.
        return JSONResponse(status_code=422, content={"detail": "invalid handoff contract"})

    @app.middleware("http")
    async def internal_error(request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:
            logger.error("%s", type(exc).__name__)
            return JSONResponse(status_code=500, content={"detail": "internal error"})

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "synthetic-mock", "full_service": False}

    @app.post("/api/hire-confirmations")
    def hire(event: HireConfirmedEvent, principal: Principal = Depends(require_role(Role.HR))):
        try:
            result = confirm(factory, event, principal)
            logger.info("%s", data_policy.project(policy, {"event_id": str(event.event_id), "case_id": result["id"], "status": "confirmed"}, "log"))
            return result
        except Conflict:
            logger.info("%s", data_policy.project(policy, {"event_id": str(event.event_id), "status": "conflict"}, "log"))
            raise HTTPException(409, "event/candidate conflict; HR review required")

    @app.get("/api/cases")
    def cases(principal: Principal = Depends(require_role(*Role))):
        with factory() as session:
            return [data_policy.project(policy, view(session, c), "api_case_view") for c in session.scalars(scoped_cases(principal)).all()]

    @app.get("/api/cases/{case_id}")
    def case(case_id: str, principal: Principal = Depends(require_role(*Role))):
        with factory() as session:
            c = session.scalar(scoped_cases(principal).where(OnboardingCase.id == case_id))
            if not c:
                raise HTTPException(404, "case not found")
            return data_policy.project(policy, view(session, c), "api_case_view")

    @app.post("/api/mock-worker/tick")
    def run_worker(principal: Principal = Depends(require_role(Role.HR))):
        return {"processed": tick(factory, os.getenv("ADAPTER_MODE", "mock"))}

    return app

