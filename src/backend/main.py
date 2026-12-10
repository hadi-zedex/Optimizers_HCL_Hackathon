"""FastAPI entry point. Run with uvicorn src.backend.main:app."""
import hashlib
import json
import logging
import os
import sqlite3
from contextlib import asynccontextmanager

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import workflow
from .analysis import Generator
from .contract import APIError, ROOT, SPEC, check_range, clean, invalid, timestamp, validate
from .knowledge import Knowledge, mask
from .store import Store
from .worker import Worker

LOG = logging.getLogger(__name__)


def create_app(database_url=None, *, generator=None, retrieval_mode=None, freeze_index=None):
    load_dotenv(ROOT / ".env")
    store = Store(database_url or os.getenv("DATABASE_URL") or f"sqlite:///{ROOT / 'ticket-demo.sqlite3'}")
    knowledge = Knowledge(store, retrieval_mode or os.getenv("RETRIEVAL_MODE", "tfidf"), os.getenv("BGE_REVISION"))
    provider = generator or Generator(os.getenv("GENERATION_MODE", "groq"), os.getenv("GROQ_API_KEY"),
                                     langchain=knowledge.mode == "bge")
    worker = Worker(store, knowledge, provider,
                    os.getenv("FREEZE_INDEX") == "1" if freeze_index is None else freeze_index)

    @asynccontextmanager
    async def lifespan(application):
        worker.thread.start()
        try:
            yield
        finally:
            worker.stop.set()
            worker.wake.set()
            await run_in_threadpool(worker.thread.join, 30)

    application = FastAPI(title=SPEC["info"]["title"], lifespan=lifespan)
    application.openapi = lambda: SPEC
    origins = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
        ).split(",")
        if origin.strip()
    ]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Location", "Retry-After"],
    )

    @application.exception_handler(APIError)
    async def api_error(request, error):
        headers = {"Retry-After": "2"} if error.status == 503 else {}
        return JSONResponse({"error": error.detail}, status_code=error.status, headers=headers)

    @application.exception_handler(HTTPException)
    async def framework_error(request, error):
        code = "NOT_FOUND" if error.status_code == 404 else "INVALID_REQUEST"
        return await api_error(request, APIError(error.status_code, code, str(error.detail)))

    @application.exception_handler(Exception)
    async def unexpected_error(request, error):
        LOG.error("Request failed (%s).", type(error).__name__)
        return await api_error(request, APIError(500, "INTERNAL_ERROR", "The request could not be completed."))

    def perform(operation, method, route, path, query, body, key):
        try:
            if operation == "getHealth":
                return {"status": "ok"}
            if not worker.ready.is_set():
                raise APIError(503, "SERVICE_NOT_READY", "The database or source index is being prepared.")
            with store.transaction(write=method != "GET") as db:
                version = workflow.current_snapshot(db)
                if version != knowledge.index_version:
                    raise APIError(503, "SERVICE_NOT_READY", "The active source index is being prepared.")
                if operation == "getReadiness":
                    return {"status": "ready", "index_version": version}
                if key is not None:
                    encoded = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
                    fingerprint = hashlib.sha256(encoded).hexdigest()
                    replay_id = hashlib.sha256(json.dumps([method, route, key]).encode()).hexdigest()
                    existing = db.get("replay", replay_id)
                    if existing is not None:
                        if fingerprint != existing["fingerprint"]:
                            raise APIError(409, "IDEMPOTENCY_CONFLICT",
                                           "This key has already been used with different input.")
                        return existing["body"]
                result = getattr(workflow, operation)(db, path, query, mask_body(body))
                if key is not None:
                    db.put("replay", replay_id, {"fingerprint": fingerprint, "body": result})
            if method != "GET":
                worker.wake.set()
            return result
        except (sqlite3.OperationalError, psycopg.OperationalError) as error:
            raise APIError(503, "SERVICE_NOT_READY", "The database is temporarily unavailable.") from error

    def endpoint(method, spec):
        status = next(int(code) for code in spec["responses"] if code.startswith("2"))
        operation = spec["operationId"]

        async def handle(request: Request):
            path, query, key = parameters(request, spec)
            body = await request_body(request, spec)
            result = await run_in_threadpool(perform, operation, method, request.url.path, path, query, body, key)
            headers = {"Location": result["run_url"]} if operation == "submitTicket" else {}
            return JSONResponse(result, status_code=status, headers=headers)
        return handle

    for route, methods in SPEC["paths"].items():
        for method, operation in methods.items():
            application.add_api_route(route, endpoint(method.upper(), operation), methods=[method.upper()],
                                      name=operation["operationId"], include_in_schema=False)

    async def list_tickets_route(request: Request):
        limit = request.query_params.get("limit", "50")
        offset = request.query_params.get("offset", "0")
        try:
            query = {"limit": max(1, min(100, int(limit))), "offset": max(0, int(offset))}
        except ValueError:
            raise invalid("limit", "Enter an integer.") from None
        result = await run_in_threadpool(perform, "listTickets", "GET", request.url.path, {}, query, {}, None)
        return JSONResponse(result, status_code=200)

    async def analyze_ticket_route(request: Request):
        ticket_id = request.path_params["ticket_id"].strip()
        key = request.headers.get("Idempotency-Key")
        result = await run_in_threadpool(
            perform, "analyzeTicket", "POST", request.url.path, {"ticket_id": ticket_id}, {}, {}, key
        )
        return JSONResponse(result, status_code=202, headers={"Location": result["run_url"]})

    application.add_api_route("/api/v1/tickets", list_tickets_route, methods=["GET"], include_in_schema=False)
    application.add_api_route("/api/v1/tickets/{ticket_id}/analyze", analyze_ticket_route, methods=["POST"],
                              include_in_schema=False)
    return application


def parameters(request, spec):
    path, query, key = {}, {}, None
    for ref in spec.get("parameters", []):
        param = SPEC["components"]["parameters"][ref["$ref"].split("/")[-1]]
        name, location, schema = param["name"], param["in"], param["schema"]
        inputs = {"path": request.path_params, "query": request.query_params, "header": request.headers}
        value = inputs[location].get(name)
        if value is None:
            if param.get("required"):
                raise invalid(name, "This value is required.")
            continue
        value = value.strip()
        if location == "query" and "enum" in schema:
            value = next((v for v in schema["enum"] if v.casefold() == value.casefold()), value)
        if schema.get("type") == "integer":
            try:
                value = int(value)
            except ValueError:
                raise invalid(name, "Enter an integer.") from None
        validate(schema, value, name)
        if location == "path":
            path[name] = value
        elif location == "query":
            query[name] = value
        else:
            key = value
    check_range(query)
    return path, query, key


async def request_body(request, operation):
    spec = operation.get("requestBody")
    if not spec:
        return {}
    schema = spec["content"]["application/json"]["schema"]
    try:
        raw = await request.json()
    except (ValueError, UnicodeError):
        raise invalid("body", "Send a JSON object.") from None
    body = clean(raw)
    validate(schema, body)
    model = SPEC["components"]["schemas"][schema["$ref"].split("/")[-1]]
    for name, field in model["properties"].items():
        if name not in body:
            body[name] = [] if field.get("type") == "array" else None
    if body.get("created_at"):
        body["created_at"] = timestamp(body["created_at"]).isoformat(timespec="microseconds")
    return body


def mask_body(body):
    labels = {"actor_label", "reviewer_label", "operator_label"}
    references = {"run_id", "source_id", "step_id", "suggestion_id", "target_id", "created_at"}
    names = [body[key] for key in labels if body.get(key)]

    def masked(text, redact_names):
        text = mask(text)
        for name in names if redact_names else []:
            text = mask(text, name)
        return text

    return {key: masked(value, key not in labels) if isinstance(value, str) and key not in references else
            [masked(item, True) for item in value] if isinstance(value, list) else value
            for key, value in body.items()}


app = create_app()
