# ==============================================================================
# Stage 1: Build React + TypeScript + Tailwind Futuristic Forensic Workstation
# ==============================================================================
FROM node:20-slim AS frontend-builder

WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# ==============================================================================
# Stage 2: FastAPI + MediaPipe 468-Landmark + Cloud/Local SDXL Runtime (HF Spaces)
# ==============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    ENABLE_CLOUD_SDXL_FALLBACK=true

# System dependencies for OpenCV, MediaPipe C++ FaceMesh, and ReportLab PDF fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    fonts-dejavu-core \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user with UID 1000 (Mandatory for Hugging Face Spaces Docker SDK)
RUN useradd -m -u 1000 user
WORKDIR /app

# Install lightweight CPU PyTorch first so HF Spaces builds in ~1 min without 4GB CUDA bloat
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && \
    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu && \
    pip install -r /app/backend/requirements.txt

# Copy backend application and compiled frontend dist
COPY --chown=user:user backend/ /app/backend/
COPY --from=frontend-builder --chown=user:user /build/frontend/dist /app/frontend/dist

# Ensure writable directories for SQLite DB, generated sketches, masks, and 4K dossiers
RUN mkdir -p /app/backend/outputs/sketches \
             /app/backend/outputs/photos \
             /app/backend/outputs/masks \
             /app/backend/outputs/exports \
             /app/backend/weights && \
    chown -R user:user /app

USER user
WORKDIR /app/backend

EXPOSE 7860

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]

