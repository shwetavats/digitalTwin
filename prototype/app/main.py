from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, settings as default_settings
from app.db import Database
from app.ml.inference import RiskModel
from app.ml.train import train_model
from app.schemas import CanonicalEventIn, FhirResourceIn, ResetRequest, WhatIfIn
from app.services.fhir import map_fhir_resource
from app.services.seed import seed_demo
from app.services.twin import TwinService


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or default_settings

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not app_settings.model_path.exists() or not app_settings.metadata_path.exists():
            train_model(app_settings.model_path, app_settings.metadata_path)
        database = Database(app_settings.database_path)
        database.initialize()
        model = RiskModel(app_settings.model_path, app_settings.metadata_path)
        model.load()
        service = TwinService(database, model, app_settings.disclaimer)
        seed_demo(service)
        app.state.settings = app_settings
        app.state.database = database
        app.state.model = model
        app.state.service = service
        yield

    app = FastAPI(
        title="OncoTwin-BRCA Research API",
        version="0.1.0",
        description=(
            "Event-sourced breast-cancer recurrence-risk digital-twin prototype. "
            "Research demonstration only; not a medical device."
        ),
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[app_settings.allowed_origin],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Research-Token"],
    )

    @app.middleware("http")
    async def safety_headers(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["X-Research-Only"] = "true"
        response.headers["Server-Timing"] = f"app;dur={(time.perf_counter() - started) * 1000:.1f}"
        return response

    def require_token(
        authorization: str | None = Header(default=None),
        x_research_token: str | None = Header(default=None),
    ) -> None:
        expected = app_settings.api_token
        if not expected:
            return
        supplied = x_research_token
        if authorization and authorization.lower().startswith("bearer "):
            supplied = authorization.split(" ", 1)[1]
        if supplied != expected:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid research token")

    def service(request: Request) -> TwinService:
        return request.app.state.service

    @app.exception_handler(KeyError)
    async def missing_patient(_: Request, exc: KeyError):
        return JSONResponse(status_code=404, content={"detail": f"Twin not found: {exc.args[0]}"})

    @app.get("/api/health")
    def health(request: Request):
        return {
            "status": "ok",
            "application": app_settings.app_name,
            "environment": app_settings.environment,
            "model_ready": request.app.state.model.ready,
            "model_version": request.app.state.model.version,
            "database": "ready" if request.app.state.database.is_seeded() else "empty",
            "research_only": True,
        }

    @app.get("/api/config")
    def public_config():
        return {
            "application": app_settings.app_name,
            "environment": app_settings.environment,
            "token_required": bool(app_settings.api_token),
            "disclaimer": app_settings.disclaimer,
        }

    @app.get("/api/summary", dependencies=[Depends(require_token)])
    def summary(twin_service: TwinService = Depends(service)):
        patients = twin_service.list_patients()
        counts = {"low": 0, "moderate": 0, "high": 0}
        for patient in patients:
            if patient["risk_band"]:
                counts[patient["risk_band"]] += 1
        return {
            "twin_count": len(patients),
            "risk_bands": counts,
            "model_version": twin_service.model.version,
            "synthetic_demo": True,
        }

    @app.get("/api/patients", dependencies=[Depends(require_token)])
    def patients(twin_service: TwinService = Depends(service)):
        return {"items": twin_service.list_patients(), "synthetic_demo": True}

    @app.get("/api/patients/{patient_id}", dependencies=[Depends(require_token)])
    def patient(patient_id: str, twin_service: TwinService = Depends(service)):
        return twin_service.get_patient(patient_id)

    @app.get("/api/patients/{patient_id}/audit", dependencies=[Depends(require_token)])
    def audit(patient_id: str, twin_service: TwinService = Depends(service)):
        twin_service.state_at(patient_id)
        return {"items": twin_service.audit_log(patient_id)}

    @app.post("/api/patients/{patient_id}/events", status_code=201, dependencies=[Depends(require_token)])
    def add_event(patient_id: str, event: CanonicalEventIn, twin_service: TwinService = Depends(service)):
        try:
            result = twin_service.append_event(patient_id, event)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"status": "accepted", **result, "disclaimer": app_settings.disclaimer}

    @app.post("/api/patients/{patient_id}/fhir", status_code=201, dependencies=[Depends(require_token)])
    def add_fhir(patient_id: str, resource: FhirResourceIn, twin_service: TwinService = Depends(service)):
        try:
            event = map_fhir_resource(resource)
            result = twin_service.append_event(patient_id, event)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "status": "accepted",
            "mapped_event": event.model_dump(mode="json"),
            **result,
            "disclaimer": app_settings.disclaimer,
        }

    @app.post("/api/patients/{patient_id}/what-if", dependencies=[Depends(require_token)])
    def what_if(patient_id: str, payload: WhatIfIn, twin_service: TwinService = Depends(service)):
        try:
            return twin_service.what_if(patient_id, payload.changes)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/patients/{patient_id}/report", response_class=HTMLResponse, dependencies=[Depends(require_token)])
    def report(patient_id: str, download: bool = False, twin_service: TwinService = Depends(service)):
        response = HTMLResponse(twin_service.report_html(patient_id))
        if download:
            response.headers["Content-Disposition"] = f'attachment; filename="{patient_id}-oncotwin-report.html"'
        return response

    @app.get("/api/model-card", dependencies=[Depends(require_token)])
    def model_card(request: Request):
        return {**request.app.state.model.metadata, "research_only": True, "disclaimer": app_settings.disclaimer}

    @app.post("/api/admin/reset-demo", dependencies=[Depends(require_token)])
    def reset_demo(payload: ResetRequest, twin_service: TwinService = Depends(service)):
        seed_demo(twin_service, reset=True)
        return {"status": "reset", "patients": len(twin_service.list_patients())}

    app.mount("/static", StaticFiles(directory=app_settings.static_path), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(app_settings.static_path / "index.html")

    @app.get("/{path:path}", include_in_schema=False)
    def spa_fallback(path: str):
        candidate = (app_settings.static_path / path).resolve()
        if app_settings.static_path.resolve() in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(app_settings.static_path / "index.html")

    return app


app = create_app()
