# Nasal AI Backend v2 (Hybrid)

- Supports ONNX classifier **(optional)**: `model/nasal_v2.onnx`
- If the ONNX model is missing, falls back to a **texture+shape heuristic** to avoid turbinate/polyp confusion.
- Returns overlay mask (PNG base64), extended features, and robust diagnosis.

## Endpoints
- `GET /` -> status
- `POST /api/predict` -> multipart form with `file` (image)

## Deploy (Hugging Face: Docker SDK)
- Add these files to your Space repo root:
  - `app.py`, `requirements.txt`, `Dockerfile`, `model/`

The server listens on port 7860 for Spaces.
