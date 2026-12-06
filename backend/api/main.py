from contextlib import asynccontextmanager
from pathlib import PurePosixPath
from io import BytesIO
import zipfile
import logging

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from backend.models import workflow as w
from backend.models.violation import PatchRequest
from backend.mcp.client import MCPClient, WorkflowError
from backend.services.llm import LLMService


@asynccontextmanager
async def lifespan(app):
    client = MCPClient()
    app.state.client = client
    try:
        try:
            await client.connect()
        except WorkflowError as exc:
            logging.warning("%s", exc)
        yield
    finally:
        await client.close()


app = FastAPI(title="MISRA C:2012 Analysis Platform", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(WorkflowError)
async def workflow_error(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.get("/api/rules")
async def rules(request: Request):
    return await request.app.state.client.call("get_supported_rules")


@app.get("/api/agent-status")
async def status(request: Request):
    client = request.app.state.client
    try:
        return {
            **await client.call("get_agent_status"),
            "protocol_version": client.protocol,
        }
    except WorkflowError as exc:
        return JSONResponse(
            {
                "mcp_connected": False,
                "tools": [],
                "model": "tinyllama:latest",
                "error": str(exc),
            },
            503,
        )


@app.post("/api/upload")
async def upload(
    request: Request,
    file: UploadFile = File(...),
    relative_path: str | None = Form(None),
):
    name = relative_path or file.filename or ""
    if not name.lower().endswith(".c"):
        raise HTTPException(400, "Only .c source files are supported.")
    data = await file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Source exceeds 10 MiB.")
    try:
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            source = data.decode("utf-16")
        else:
            try:
                source = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                source = data.decode("latin-1")
    except UnicodeError as exc:
        raise HTTPException(400, "Invalid source encoding.") from exc
    return await request.app.state.client.call(
        "analyze_source", {"file_name": name, "source_code": source}
    )


@app.post("/api/explain")
async def explain(body: w.EvidenceInput, request: Request):
    result = await LLMService(request.app.state.client).explain(body)
    return {
        "explanation": result["finding"],
        "structured": {**result, "success": True, "is_available": True},
    }


@app.post("/api/chat")
async def chat(body: w.ChatInput, request: Request):
    return await LLMService(request.app.state.client).answer(body)


@app.post("/api/review-patch")
async def review(body: w.ReviewInput, request: Request):
    return await request.app.state.client.call("review_patch", body.model_dump())


@app.post("/api/preview-patch")
async def preview(body: PatchRequest, request: Request):
    return await request.app.state.client.call(
        "preview_patch", body.model_dump(mode="json")
    )


@app.post("/api/apply-patch")
async def apply(body: PatchRequest, request: Request):
    return await request.app.state.client.call(
        "apply_patch", body.model_dump(mode="json")
    )


@app.post("/api/apply-patches")
async def bulk(body: w.BulkInput, request: Request):
    return await request.app.state.client.call(
        "apply_bulk_patches", body.model_dump(mode="json")
    )


@app.post("/api/verify")
async def verify(body: w.VerificationInput, request: Request):
    return await request.app.state.client.call("verify_source", body.model_dump())


class FixedFile(BaseModel):
    file_name: str
    corrected_code: str


class ZipRequest(BaseModel):
    folder_name: str
    files: list[FixedFile]


@app.post("/api/download-zip")
async def download_zip(body: ZipRequest):
    stream = BytesIO()
    seen = set()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in body.files:
            path = PurePosixPath(item.file_name.replace("\\", "/"))
            if (
                path.is_absolute()
                or ".." in path.parts
                or not path.name
                or ":" in str(path)
            ):
                raise HTTPException(422, "Invalid archive member name.")
            name = str(path.with_name(path.stem + "_fixed.c"))
            if name.casefold() in seen:
                raise HTTPException(422, "Duplicate archive member.")
            seen.add(name.casefold())
            archive.writestr(name, item.corrected_code)
    return Response(
        stream.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="corrected_sources.zip"'},
    )
