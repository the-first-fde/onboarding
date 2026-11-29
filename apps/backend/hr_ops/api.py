import os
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

def create_app(url: str | None = None) -> FastAPI:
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
    app.state.factory = factory
    app.state.principals = principals

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Never echo rejected inputs, including unknown sensitive field names.
        return JSONResponse(status_code=422, content={"detail": "invalid handoff contract"})

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "synthetic-mock", "full_service": False}

    @app.post("/api/hire-confirmations")
    def hire(event: HireConfirmedEvent, principal: Principal = Depends(require_role(Role.HR))):
        try:
            return confirm(factory, event, principal)
        except Conflict:
            raise HTTPException(409, "event/candidate conflict; HR review required")

    @app.get("/api/cases")
    def cases(principal: Principal = Depends(require_role(*Role))):
        with factory() as session:
            return [view(session, c) for c in session.scalars(scoped_cases(principal)).all()]

    @app.get("/api/cases/{case_id}")
    def case(case_id: str, principal: Principal = Depends(require_role(*Role))):
        with factory() as session:
            c = session.scalar(scoped_cases(principal).where(OnboardingCase.id == case_id))
            if not c:
                raise HTTPException(404, "case not found")
            return view(session, c)

    @app.post("/api/mock-worker/tick")
    def run_worker(principal: Principal = Depends(require_role(Role.HR))):
        return {"processed": tick(factory, os.getenv("ADAPTER_MODE", "mock"))}

    return app

app = create_app()
