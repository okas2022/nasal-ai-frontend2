from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from io import BytesIO
from PIL import Image, ImageDraw
import numpy as np
import onnxruntime as ort
import cv2
from skimage.filters.rank import entropy
from skimage.morphology import disk
import base64
import io
import os

app = FastAPI(title="Nasal AI Backend v2 (Hybrid)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Model loading (optional) ----------
MODEL_PATH = "model/nasal_v2.onnx"
ort_session = None
model_loaded = False
if os.path.exists(MODEL_PATH):
    try:
        ort_session = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])
        model_loaded = True
    except Exception as e:
        print(f"⚠️ ONNX model load failed: {e}")
        ort_session = None
        model_loaded = False
else:
    print("ℹ️ No ONNX model found. Using fallback heuristic classifier.")

@app.get("/")
def root():
    return {"status": "running", "model_loaded": model_loaded, "model_path": MODEL_PATH}

# ---------- Feature extraction ----------
def compute_overlay(img_rgb: np.ndarray) -> str:
    """
    Generate a simple pseudo-overlay:
      - Blue for likely lumen (dark, low saturation)
      - Green for mucosa/tissue (rest)
    Returns base64 PNG.
    """
    h, w, _ = img_rgb.shape
    hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV)
    v = hsv[:, :, 2] / 255.0
    s = hsv[:, :, 1] / 255.0

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Lumen mask: dark & low saturation
    lumen_mask = (v < 0.25) & (s < 0.35)
    tissue_mask = ~lumen_mask

    # Draw blue (lumen)
    ys, xs = np.where(lumen_mask)
    for y, x in zip(ys[::4], xs[::4]):  # subsample for speed
        draw.point((int(x), int(y)), fill=(20, 30, 200, 160))

    # Draw green (tissue)
    ys2, xs2 = np.where(tissue_mask)
    for y, x in zip(ys2[::4], xs2[::4]):
        draw.point((int(x), int(y)), fill=(30, 180, 60, 120))

    buf = io.BytesIO()
    overlay.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")

def extract_features(img_rgb: np.ndarray):
    """Compute texture/shape/appearance features robust to turbinate vs polyp."""
    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    # Normalize to [0,1]
    g = gray.astype(np.float32) / 255.0
    # Local entropy (texture complexity)
    ent = entropy((g*255).astype(np.uint8), disk(3)).mean() / 8.0  # 0~1
    # Edge density (polyp tends to be smoother -> lower edges)
    edges = cv2.Canny(gray, 80, 160)
    edge_density = float((edges > 0).mean())
    # Gloss index (specular highlights)
    gloss = float(((img_rgb[:, :, 0] > 235) & (img_rgb[:, :, 1] > 235) & (img_rgb[:, :, 2] > 235)).mean())
    # Brightness
    brightness = float(img_rgb.mean() / 255.0)
    # Redness index
    r = img_rgb[:, :, 0].astype(np.float32)
    gch = img_rgb[:, :, 1].astype(np.float32)
    b = img_rgb[:, :, 2].astype(np.float32)
    redness = float(np.maximum(r - gch, 0).mean() / 255.0)
    # Narrowness (airway lumen proportion via dark/low-sat mask)
    hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV)
    v = hsv[:, :, 2] / 255.0
    s = hsv[:, :, 1] / 255.0
    narrowness = float(((v < 0.25) & (s < 0.35)).mean())  # higher -> narrower visual lumen

    feats = np.array([ent, edge_density, gloss, brightness, redness, narrowness], dtype=np.float32)
    names = ["entropy", "edge_density", "gloss", "brightness", "redness", "narrowness"]
    return feats, names

def classify_fallback(feats: np.ndarray):
    """
    Heuristic ensemble to separate Polyp vs Turbinate Hypertrophy vs Normal.
    Intuition:
      - Polyp: high gloss, low entropy, low edge density, moderate brightness, low redness
      - Turbinate hypertrophy: higher entropy + edge density, higher redness, variable brightness
      - Normal: balanced features, narrowness low
    """
    ent, edge_d, gloss, bright, red, narrow = feats.tolist()

    polyp_score = 1.8*gloss + 0.8*(1.0 - ent) + 0.8*(1.0 - edge_d) + 0.3*(0.5 - red)
    turb_score  = 1.2*ent + 1.0*edge_d + 1.2*red + 0.6*narrow
    normal_score = 0.8*(1.0 - narrow) + 0.6*bright + 0.3*(1.0 - red) + 0.3*(1.0 - edge_d)

    scores = np.array([normal_score, turb_score, polyp_score, 0.1], dtype=np.float32)
    labels = ["Normal", "Turbinate Hypertrophy", "Nasal Polyp", "Mixed"]
    idx = int(np.argmax(scores))
    # Softmax-like
    exp_s = np.exp(scores - scores.max())
    conf = float(exp_s[idx] / (exp_s.sum() + 1e-8))
    return labels[idx], conf, scores.tolist()

@app.post("/api/predict")
async def predict(file: UploadFile = File(...)):
    img = Image.open(BytesIO(await file.read())).convert("RGB")
    img_rgb = np.array(img)
    feats, names = extract_features(img_rgb)
    overlay_b64 = compute_overlay(img_rgb)

    diagnosis, confidence, raw_scores = "Unknown", 0.0, None

    if ort_session is not None:
        try:
            inp = feats.reshape(1, -1).astype(np.float32)
            out = ort_session.run(None, {"input": inp})[0][0]
            labels = ["Normal", "Turbinate Hypertrophy", "Nasal Polyp", "Mixed"]
            idx = int(np.argmax(out))
            diagnosis = labels[idx]
            confidence = float(np.max(out))
            raw_scores = out.tolist()
        except Exception as e:
            # Fall back if ONNX inference fails
            diagnosis, confidence, raw_scores = classify_fallback(feats)
    else:
        diagnosis, confidence, raw_scores = classify_fallback(feats)

    # Hypertrophy grade heuristic from brightness + redness
    brightness = float(feats[3])
    hypertrophy_grade = "Severe" if brightness < 0.22 else ("Moderate" if brightness < 0.35 else "Mild")

    return {
        "diagnosis": diagnosis,
        "confidence": confidence,
        "hypertrophy_grade": hypertrophy_grade,
        "narrowness": float(feats[5]),
        "redness_index": float(feats[4]),
        "gloss_ratio": float(feats[2]),
        "entropy": float(feats[0]),
        "edge_density": float(feats[1]),
        "brightness": brightness,
        "feature_names": names,
        "raw_scores": raw_scores,
        "overlay_mask_png_b64": overlay_b64,
    }
