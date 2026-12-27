from pathlib import Path
from io import BytesIO
from threading import Lock
from collections import OrderedDict
from hashlib import sha256
import os
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps, UnidentifiedImageError
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from edges import refine

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="BgRemover")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
Image.MAX_IMAGE_PIXELS = 40_000_000
session = None
engine_lock = Lock()
cache = OrderedDict()


def get_mask(image, data):
    global session
    key = sha256(data).digest()
    with engine_lock:
        if key in cache:
            cache.move_to_end(key)
            return cache[key]
        if session is None:
            options = ort.SessionOptions()
            options.intra_op_num_threads = min(8, os.cpu_count() or 4)
            session = ort.InferenceSession(str(ROOT / "models" / "birefnet-general-lite.onnx"),
                sess_options=options, providers=["CPUExecutionProvider"])
        rgb = image.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        pixels = np.asarray(rgb, dtype=np.float32)
        pixels /= max(float(pixels.max()), 1e-6)
        pixels = (pixels - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array([0.229, 0.224, 0.225], dtype=np.float32)
        tensor = pixels.transpose(2, 0, 1)[None].astype(np.float32)
        raw = session.run(None, {session.get_inputs()[0].name: tensor})[0][0, 0]
        mask = 1 / (1 + np.exp(-np.clip(raw, -80, 80)))
        mask = ((mask - mask.min()) / max(float(mask.max() - mask.min()), 1e-8)).astype(np.float32)
        cache[key] = mask
        while len(cache) > 4:
            cache.popitem(last=False)
        return mask


def remove_background(data, softness=35, shift=0, refine_edges=True, clean_color=True):
    try:
        with Image.open(BytesIO(data)) as source:
            if source.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Unsupported image format.")
            if source.width * source.height > 40_000_000:
                raise ValueError("Image exceeds 40 megapixels.")
            image = ImageOps.exif_transpose(source).convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid or oversized image.") from exc
    mask = get_mask(image, data)
    image = refine(image, mask, softness, shift, refine_edges, clean_color)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html", headers={"Cache-Control": "no-cache"})


@app.post("/api/remove")
async def remove(file: UploadFile = File(...),
                 softness: int = Form(35, ge=0, le=100),
                 shift: int = Form(0, ge=-10, le=10),
                 refine_edges: bool = Form(True),
                 clean_color: bool = Form(True)):
    data = await file.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "Image must be 20 MB or smaller.")
    if not data:
        raise HTTPException(400, "The image is empty.")
    try:
        result = await run_in_threadpool(remove_background, data, softness, shift, refine_edges, clean_color)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return Response(result, media_type="image/png")
