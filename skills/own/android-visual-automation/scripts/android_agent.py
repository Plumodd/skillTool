from __future__ import annotations

import logging
import os
import re
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from adb_device import AdbError, AndroidDevice
from vision import MatchResult, match_template, ocr_image

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_ROOT = Path(os.getenv("TEMPLATE_ROOT", BASE_DIR / "assets" / "templates")).resolve()
CAPTURE_ROOT = Path(os.getenv("CAPTURE_ROOT", BASE_DIR / "captures")).resolve()
STOP_FILE = Path(os.getenv("STOP_FILE", BASE_DIR / "logs" / "STOP")).resolve()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("reverse1999-agent")
device = AndroidDevice()
app = FastAPI(title="Reverse 1999 Android Agent API")
action_lock = threading.Lock()
stop_event = threading.Event()


class PointRequest(BaseModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)


class SwipeRequest(BaseModel):
    x1: int = Field(ge=0)
    y1: int = Field(ge=0)
    x2: int = Field(ge=0)
    y2: int = Field(ge=0)
    duration_ms: int = Field(default=400, ge=1, le=10000)


class KeyRequest(BaseModel):
    keycode: int = Field(ge=0)


class AppRequest(BaseModel):
    package: str = Field(pattern=r"^[A-Za-z0-9_.]+$")


class MatchRequest(BaseModel):
    template_path: str
    threshold: float = Field(default=0.85, ge=0, le=1)
    region: list[int] | None = None


class CaptureRequest(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,80}$")


def ensure_not_stopped() -> None:
    if stop_event.is_set() or STOP_FILE.exists():
        raise HTTPException(status_code=409, detail="automation is stopped; call /resume first")


def safe_template_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = TEMPLATE_ROOT / path
    path = path.resolve()
    if TEMPLATE_ROOT != path and TEMPLATE_ROOT not in path.parents:
        raise HTTPException(status_code=400, detail="template_path must be inside TEMPLATE_ROOT")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="template not found")
    return path


def run_action(function, *args):
    ensure_not_stopped()
    with action_lock:
        try:
            return function(*args)
        except AdbError as exc:
            logger.warning("ADB action failed: %s", exc)
            raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/health")
def health():
    try:
        online = device.serial in device.devices()
    except AdbError:
        online = False
    return {"ok": True, "serial": device.serial, "online": online, "stopped": stop_event.is_set() or STOP_FILE.exists()}


@app.post("/session/start")
def start_session():
    run_action(device.wait_for_device)
    return {"ok": True, "serial": device.serial}


@app.post("/session/stop")
def stop_session():
    stop_event.set()
    STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
    STOP_FILE.write_text("stopped\n", encoding="utf-8")
    try:
        device.keycode(3)
    except AdbError:
        pass
    return {"ok": True}


@app.post("/resume")
def resume():
    stop_event.clear()
    STOP_FILE.unlink(missing_ok=True)
    return {"ok": True}


@app.post("/emergency-stop")
def emergency_stop():
    return stop_session()


@app.get("/device")
def get_device():
    try:
        info = device.info()
    except AdbError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "serial": info.serial,
        "android_release": info.release,
        "current_package": info.package,
        "current_activity": info.activity,
        "pid": info.pid,
        "window_size": {"width": info.width, "height": info.height},
    }


@app.get("/screenshot")
def screenshot():
    image = run_action(device.screenshot)
    return Response(content=image, media_type="image/png")


@app.post("/capture")
def capture(request: CaptureRequest):
    image = run_action(device.screenshot)
    CAPTURE_ROOT.mkdir(parents=True, exist_ok=True)
    from datetime import datetime
    path = CAPTURE_ROOT / f"{datetime.now():%Y%m%d-%H%M%S}-{request.name}.png"
    path.write_bytes(image)
    return {"ok": True, "path": str(path)}


@app.post("/tap")
def tap(request: PointRequest):
    run_action(device.tap, request.x, request.y)
    return {"ok": True}


@app.post("/swipe")
def swipe(request: SwipeRequest):
    run_action(device.swipe, request.x1, request.y1, request.x2, request.y2, request.duration_ms)
    return {"ok": True}


@app.post("/keycode")
def keycode(request: KeyRequest):
    run_action(device.keycode, request.keycode)
    return {"ok": True}


@app.post("/open-app")
def open_app(request: AppRequest):
    run_action(device.open_app, request.package)
    return {"ok": True, "package": request.package}


@app.post("/stop-app")
def stop_app(request: AppRequest):
    run_action(device.force_stop, request.package)
    return {"ok": True, "package": request.package}


@app.post("/match")
def match(request: MatchRequest):
    template = safe_template_path(request.template_path)
    if request.region is not None and len(request.region) != 4:
        raise HTTPException(status_code=400, detail="region must be [x, y, width, height]")
    image = run_action(device.screenshot)
    try:
        result = match_template(image, template, request.threshold, tuple(request.region) if request.region else None)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"found": result.found, "score": result.score, "x": result.x, "y": result.y, "width": result.width, "height": result.height}


@app.post("/ocr")
def ocr():
    image = run_action(device.screenshot)
    try:
        words = ocr_image(image)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"words": [{"text": word.text, "confidence": word.confidence, "x": word.x, "y": word.y, "box": word.box} for word in words]}
