<div align="center">

```text
╔══════════════════════════════════════════════════════════════════════════════╗
║  CASE CLASSIFICATION // OPEN-SOURCE FORENSIC AI WORKSTATION                  ║
║  SYSTEM DESIGNATION  // MINDSYNC — AI CRIME SCENE COMPOSITE ENGINE           ║
║  DIFFUSION KERNEL    // SDXL LIGHTNING (6-STEP) + 468-LANDMARK INPAINTING    ║
║  EVIDENCE INTEGRITY  // SHA-256 GENESIS-TO-HEAD CRYPTOGRAPHIC LEDGER         ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

# MindSync — AI Forensic Composite & Biometric Evidence Workstation

**Transforming fleeting eyewitness recall into courtroom-ready 4K forensic sketches, pixel-locked facial refinements, and cryptographically audited police dossiers — in 7 languages.**

<p>
  <img src="https://img.shields.io/badge/Python-3.10%20--%203.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React_18-TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=0f172a" alt="React TypeScript" />
  <img src="https://img.shields.io/badge/PyTorch-SDXL_Lightning-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch SDXL" />
  <img src="https://img.shields.io/badge/Real--ESRGAN-4K_Upscaler-06B6D4?style=for-the-badge" alt="Real-ESRGAN 4K" />
  <img src="https://img.shields.io/badge/Audit_Chain-SHA--256-10B981?style=for-the-badge" alt="SHA-256 Chain" />
  <img src="https://img.shields.io/badge/Docker-Multi--Stage-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
</p>

<p>
  <a href="#-01--what-exactly-is-mindsync">What Is MindSync</a> •
  <a href="#-02--system-architecture">Architecture</a> •
  <a href="#-03--why-this-implementation-is-unique">Engineering Deep-Dive</a> •
  <a href="#-04--how-to-operate-the-workstation">Operator Quickstart</a> •
  <a href="docs/OPERATIONS_GUIDE.md">Full Operations Manual</a> •
  <a href="#-05--installation--deployment">Setup &amp; Docker</a> •
  <a href="#-06--rest-api-reference">API Reference</a>
</p>

</div>

---

## 01 // What Exactly Is MindSync?

In real criminal investigations, the first **24–48 hours** determine whether an eyewitness's memory remains sharp enough to identify a suspect. Yet conventional forensic sketching suffers from four systemic bottlenecks: trained sketch artists are scarce, language barriers distort subtle anatomical descriptions, manual redraws take hours, and generic text-to-image AI tools **destroy the suspect's identity** every time you try to tweak a single feature like the nose or jawline.

**MindSync** is a full-stack **Investigative Forensic Composite Command Center** built from the ground up to solve every link in that chain:

| Investigation Bottleneck | Generic Text-to-Image AI | **MindSync Forensic Workstation** |
| :--- | :--- | :--- |
| **Multilingual Witness Recall** | English-only prompt box | **7-Language Voice & Text Cognitive Interviewer** (`EN`, `HI`, `KN`, `TE`, `TA`, `ES`, `FR`) with dual-engine STT (Web Speech + Whisper `whisper-large-v3-turbo`), auto-translation guard, and TTS audio readback |
| **Editing One Feature** | Regenerates an entirely different person | **468-Landmark Surgical Inpainting** (`40px`/`25px` anatomical dilation + `31×31` Gaussian feathering) with **locked seed** — untouched regions stay **100% pixel-identical** |
| **Anatomical Proportions** | Text guessing ("slightly wider jaw") | **Interactive Craniofacial Geometry Sliders** (`Mandibular Width`, `Inter-Pupillary Spacing`, `Nasal Bridge`, `Oral Commissure`) driven by OpenCV `cv2.remap` + `0.45`-strength diffusion refinement + **Freehand Mask Brush** |
| **Visual Fidelity** | Cartoonish or plastic renders | **1024×1024 6-Step SDXL Lightning** (`RealVisXL_V4.0_Lightning` + `crayons_v1_sdxl` LoRA) + **Tonal Graphite Pencil Filter** + **Split-Screen Sketch ↔ Photo Curtain Slider (`◄►`)** |
| **Print & Court Admissibility** | Low-res PNG with zero audit trail | **Pure-PyTorch Real-ESRGAN x4plus (`4096×4096`) Printable Police Dossier (PDF/PNG)** sealed with an **Immutable SHA-256 Chain-of-Custody Ledger** & **Dynamic RBAC Officer Roles** |

---

## 02 // System Architecture

MindSync orchestrates a **4-Stage Multimodal AI & Cryptographic Evidence Pipeline** backed by FastAPI, SQLAlchemy/SQLite, and a real-time React + TypeScript tactical HUD.

### End-to-End 4-Stage Pipeline

```mermaid
flowchart TD
    subgraph UI["Tactical Forensic Command UI (React 18 + TypeScript + Tailwind)"]
        A1["RBAC Portal & Dynamic Officer Registry"] --> A2["Step 01: 7-Language Voice / Text Interview"]
        A2 --> A3["Step 02: 1024px Composite Canvas & Split Curtain"]
        A3 --> A4["Step 03: Geometry Sliders & Freehand Mask Brush"]
        A4 --> A5["Step 04: SHA-256 Custody Strip & 4K Dossier Modal"]
    end

    subgraph S1["Stage 1: Cognitive Interview & Prompt Compiler"]
        B1["Groq Whisper STT / Auto-Translate"] --> B2["3-Tier LLM Interviewer<br/>Groq Qwen/GPT-OSS -> Ollama Llama 3.2 -> Forensic NLP"]
        B2 --> B3["9-Attribute Anatomy State + Contradiction-Stripping<br/>CLIP-Safe Prompt Compiler (&lt;75 Tokens)"]
    end

    subgraph S2["Stage 2 & 3: Zero-Copy Diffusion & 468-Landmark Surgery"]
        C1["MediaPipe 468-Landmark FaceMesh<br/>(OpenCV Anatomical Fallback on Py3.13)"] --> C2["Region Dilation (40px / 25px) + 31x31 Gaussian Feather"]
        C1 --> C3["OpenCV cv2.remap Craniofacial Warping"]
        B3 --> C4["Zero-Copy Shared SDXL Lightning Pipeline<br/>RealVisXL V4.0 Lightning + Crayon Sketch LoRA"]
        C2 --> C4
        C3 --> C4
        C4 --> C5["Calibrated Tonal Graphite Pencil Filter<br/>(Sketch + Photo Synchronized Pair)"]
    end

    subgraph S4["Stage 4: 4K Super-Resolution & Tamper-Evident Ledger"]
        D1["Pure-PyTorch RRDBNet Real-ESRGAN x4plus<br/>Tiled 512px -> 4096x4096"] --> D2["ReportLab Printable Police Dossier (PDF & PNG)"]
        D3["SQLite Case & Version Store"] --> D4["SHA-256 Genesis-to-Head Hash Chain<br/>1-Click Cryptographic Tamper Verifier"]
    end

    A2 -->|REST / Multipart Audio| B1
    C5 --> A3
    A4 -->|Slider Deltas / Brush Mask| C1
    C5 --> D3
    A5 -->|POST /export| D1
    D2 --> A5
    D4 --> A5
```

### Surgical Evidence Lifecycle (Single Localized Refinement)

```mermaid
sequenceDiagram
    actor Witness as Eyewitness (Any of 7 Languages)
    participant UI as MindSync Tactical UI
    participant LLM as Stage 1: Cognitive Interviewer
    participant MP as Stage 3: 468-Landmark Masker
    participant SDXL as Stage 2: Zero-Copy SDXL Inpaint
    participant Chain as Stage 4: SHA-256 Audit Ledger

    Witness->>UI: Speaks or types: "Make his nose wider, keep everything else"
    UI->>LLM: POST /api/cases/{id}/chat (statement + language + current 9-slot state)
    LLM-->>UI: Empathetic reply + updated English anatomy JSON + target_regions=["nose"]
    LLM->>MP: Extract 468 facial landmarks on current 1024x1024 portrait
    MP-->>SDXL: Feathered 1024x1024 mask (nose convex hull + 25px dilation + 31x31 blur)
    SDXL->>SDXL: Inpaint masked latents only (locked seed, strength=0.65, 6 steps)
    SDXL->>SDXL: Pixel-blend inside feathered mask + generate Tonal Graphite Sketch
    SDXL->>Chain: Record FEATURE_INPAINTED + compute SHA-256 linked to previous_hash
    Chain-->>UI: Return Version N+1 (Sketch, Photo, Mask Overlay, Verified Custody Hash)
```

---

## 03 // Why This Implementation Is Unique

Unlike hackathon prototypes that glue a single API call to a form, MindSync includes several production-grade systems engineering patterns:

### 1. Zero-Copy Shared `txt2img` + `inpaint` Diffusion Memory (`0 MB` Overhead)
Loading separate SDXL text-to-image and inpainting pipelines normally doubles RAM/VRAM footprint (`~13+ GB`). MindSync instantiates `inpaint_pipe = AutoPipelineForInpainting.from_pipe(txt2img_pipe)` in [`backend/services/sdxl_lightning.py`](backend/services/sdxl_lightning.py), sharing the exact same UNet, VAE, and dual CLIP encoders in memory—protected by:
- A thread-safe `_PIPELINE_LOCK` (`threading.Lock`) preventing concurrent requests from corrupting Euler Ancestral timestep sigmas.
- Automatic `vae.enable_slicing()`, `vae.enable_tiling()`, `enable_attention_slicing()`, and post-inference accelerator cache flushing (`CUDA` / `MPS` / Python GC).

### 2. Pure-PyTorch `RRDBNet` Real-ESRGAN x4plus (Zero `basicsr` Dependency Hell)
The official `realesrgan` and `basicsr` packages frequently fail C++ compilation on modern Python `3.11`–`3.13` environments. [`backend/services/esrgan_upscaler.py`](backend/services/esrgan_upscaler.py) implements the exact 23-block `RRDBNet` architecture (`ResidualDenseBlock` → `RRDB` → `4×` nearest-neighbor upsampling) in **pure PyTorch**, loads the official `RealESRGAN_x4plus.pth` checkpoint directly, and runs memory-safe **512px tiled super-resolution (`tile_pad=10`)** to produce crisp `4096×4096` dossiers.

### 3. Triple-Redundant Fault-Tolerant AI Cascade
Every AI subsystem degrades gracefully so live demonstrations and low-spec laptops never encounter an HTTP 500 crash:
- **Cognitive Interviewer**: Groq Cloud (`qwen/qwen3.8-27b` → `openai/gpt-oss-120b`) → Local Ollama (`llama3.2:3b`) → Deterministic Forensic NLP Engine.
- **Image Synthesis**: Local GPU (`CUDA` / `MPS` `fp16` SDXL Lightning + Sketch LoRA) → Cloud Serverless ZeroGPU Diffusion Fallback → Pre-rendered `RealVisXL` Forensic Portrait Bank.
- **Facial Landmark Masking**: Google MediaPipe 468-Landmark FaceMesh (`<20ms` CPU) → OpenCV Proportional 468-Landmark Anatomical Projector (seamless Python 3.13 compatibility).

### 4. Contradiction-Stripping Anti-Hallucination Prompt Compiler
In [`backend/services/groq_interviewer.py`](backend/services/groq_interviewer.py), witness statements are compiled into a 9-attribute forensic JSON schema before diffusion:
- Resets unmentioned legacy traits (e.g., old scars, beards, hooked bridges) whenever a new suspect description starts.
- Strips contradictory descriptors before CLIP tokenization (e.g., removing facial-hair tokens on female or clean-shaven suspects, or conflicting hair styles on bald profiles).
- Front-loads exact physical suspect attributes within the `<75` CLIP token window so facial geometry never gets truncated.
- Enforces **English output integrity**: when the session language is set to English, spoken regional languages (such as Telugu, Hindi, Kannada, or Tamil) are translated via Whisper's translation pipeline + LLM safeguard so English is cleanly recorded in the transcript.

### 5. Dynamic Investigating Officer RBAC & Immutable SHA-256 Chain of Custody
- **Runtime Role Management**: Supervisors can add or remove investigating officers directly from the Login Portal (`+ Add Officer Role`) or top bar (`Officers`), choosing from **5 investigative role templates** and **7 granular permissions** (`create_case`, `interview`, `inpaint`, `geometry`, `export_4k`, `verify_audit`, `manage_officers`).
- **Cryptographic Chain**: Every event (`CASE_CREATED`, `CASE_ACCESSED`, `SKETCH_GENERATED`, `FEATURE_INPAINTED`, `GEOMETRY_ADJUSTED`, `MODE_TOGGLED`, `HIGH_RES_EXPORTED`) is hash-chained:
  ```text
  H(n) = SHA-256( case_id | officer_badge | action | sorted_metadata_json | timestamp_utc | H(n-1) )
  ```
  Starting from `H(0) = "0" × 64` (`GENESIS`), any single-character database modification invalidates every downstream link and is immediately flagged by the **Verify Chain of Custody** engine.

---

## 04 // How to Operate the Workstation

> **Looking for the complete step-by-step field manual?** Read **[`docs/OPERATIONS_GUIDE.md`](docs/OPERATIONS_GUIDE.md)** for exhaustive operating procedures, voice/multilingual workflows, mask-brushing techniques, RBAC administration, and troubleshooting playbooks.

### Guided 4-Step Investigation Flow

| Phase | Workspace Zone | Core Operator Actions |
| :--- | :--- | :--- |
| **00 // Auth** | **Clearance Portal** | Sign in with a demo badge or click **`+ Add Officer Role`** to register a custom investigator with granular permissions. |
| **01 // Interview** | **Left Panel** | Select any of **7 languages**, click **`Speak`** (microphone) or type a suspect description, inspect the live **9-Attribute Anatomy Profile** tab, or click **`Listen`** for AI readback. |
| **02 // Inspect** | **Center Viewport** | Toggle **`Sketch`**, **`Photo`**, or **`Split Compare`** (drag the `◄►` curtain slider across the face), adjust **Charcoal Intensity**, toggle the **468-Landmark Mask Overlay**, zoom `100%–200%`, and time-travel across versions (`v1`, `v2`, `v3`...). |
| **03 // Refine** | **Right Panel** | Lock a specific region chip (`Jawline`, `Eyes`, `Nose`, `Mouth`, `Hair`), drag **Craniofacial Geometry Sliders** + **`Apply Geometry Warp + Refine`**, or paint a custom inpaint region with the **Viewport Mask Brush**. |
| **04 // Certify** | **Bottom Dock & Top Bar** | Audit the **SHA-256 Hash Strip** (`GENESIS ➔ #1 ➔ #2...`), click **`Verify Chain of Custody`**, and click **`Export 4K Dossier`** to upscale to `4096×4096` and download the official **PDF / PNG Police Dossier**. |

### Pre-Seeded Investigating Officer Accounts (RBAC)

| Badge ID | PIN | Officer Name & Role | Clearance Tier | Capabilities |
| :--- | :--- | :--- | :--- | :--- |
| **`DET-4092`** | `4092` | Det. Vikram Rathore — *Lead Forensic Composite Artist* | `LEVEL-4 BIO-FORENSICS` | Full Synthesis, Inpainting, Geometry, 4K Export, Audit Verify, Officer Admin |
| **`INSP-8814`** | `8814` | Insp. Ananya Deshmukh — *Homicide & Major Crimes Supervisor* | `LEVEL-5 COMMAND` | Full Command Access + Officer Role Administration |
| **`CSI-2190`** | `2190` | Specialist Rohan Kulkarni — *Biometric Evidence Auditor* | `LEVEL-3 CHAIN-OF-CUSTODY` | **Read-Only Mode**: Inspect versions, verify SHA-256 chain & export dossiers (cannot modify evidence) |

---

## 05 // Installation & Deployment

### Prerequisites
- **Python**: `3.10`, `3.11`, `3.12`, or `3.13`
- **Node.js & npm**: `v18+` (`v20 LTS` recommended)
- **Groq Free API Key** *(recommended for fastest multilingual LLM + Whisper STT)*: Create a free key at [console.groq.com/keys](https://console.groq.com/keys) *(offline Ollama + Forensic NLP fallbacks work even without a key)*.
- **Disk Space**: `~8 GB` for full local SDXL Lightning weights (`ENABLE_SDXL_AUTOLOAD=true`), or `~500 MB` in instant cloud/lightweight mode (`ENABLE_SDXL_AUTOLOAD=false`).

<details open>
<summary><b>Option A: macOS / Linux (Quick Local Setup)</b></summary>

```bash
# 1. Clone the repository
git clone https://github.com/nithinreddy18/MindSync---AI-Forensic-Composite-Biometric-Evidence-Workstation.git
cd MindSync---AI-Forensic-Composite-Biometric-Evidence-Workstation

# 2. Backend setup (Terminal 1)
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Configure environment variables (add your GROQ_API_KEY in backend/.env)
cp .env.example .env

# Start FastAPI backend on port 8000
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

```bash
# 3. Frontend setup (Terminal 2)
cd frontend
npm install
npm run dev
```
Open **[http://localhost:5173](http://localhost:5173)** in Chrome, Edge, or Safari. *(Interactive Swagger API docs: **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**).*

</details>

<details>
<summary><b>Option B: Windows 10 / 11 (PowerShell — NVIDIA CUDA or CPU)</b></summary>

```powershell
# 1. Clone the repository
git clone https://github.com/nithinreddy18/MindSync---AI-Forensic-Composite-Biometric-Evidence-Workstation.git
cd MindSync---AI-Forensic-Composite-Biometric-Evidence-Workstation

# 2. Create & activate virtual environment
python -m venv .venv
# If scripts are blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# Optional (NVIDIA RTX GPU): install CUDA-enabled PyTorch first
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121

# Install backend dependencies & configure .env
pip install -r backend\requirements.txt
copy backend\.env.example backend\.env
# Edit backend\.env to add your GROQ_API_KEY

# Launch FastAPI backend (Terminal 1)
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

```powershell
# Launch React frontend (Terminal 2)
cd frontend
npm install
npm run dev
```

</details>

<details>
<summary><b>Option C: Production Multi-Stage Docker Container (Single-Port Full-Stack)</b></summary>

```bash
# Build single-container image (compiles React frontend + packages FastAPI backend)
docker build -t mindsync-forensic .

# Run on port 7860 with your Groq API key
docker run -p 7860:7860 \
  -e GROQ_API_KEY=your_groq_api_key_here \
  -e ENABLE_SDXL_AUTOLOAD=false \
  -e ENABLE_CLOUD_SDXL_FALLBACK=true \
  mindsync-forensic
```
Access the unified full-stack application at **[http://localhost:7860](http://localhost:7860)**.

</details>

<details>
<summary><b>Optional: Pre-Download 6.6 GB Local SDXL Lightning + Sketch LoRA Weights</b></summary>

To avoid waiting on first generation when using `ENABLE_SDXL_AUTOLOAD=true`:

```bash
python -c "
from huggingface_hub import snapshot_download, hf_hub_download
hf_hub_download(repo_id='ostris/crayon_style_lora_sdxl', filename='crayons_v1_sdxl.safetensors')
snapshot_download(
    repo_id='SG161222/RealVisXL_V4.0_Lightning',
    allow_patterns=['*.json', '*.txt', '*fp16.safetensors']
)
"
```

</details>

---

## 06 // REST API Reference

All 17 endpoints are live and interactive at `/docs` (OpenAPI 3.1 / Swagger UI):

| Category | Method | Endpoint | Purpose |
| :--- | :--- | :--- | :--- |
| **System** | `GET` | `/api/health` | Active compute accelerator, SDXL pipeline status, LoRA & Groq health |
| **RBAC & Auth** | `POST` | `/api/auth/login` | Badge + PIN authentication returning role clearance and capability list |
| **RBAC & Auth** | `GET` | `/api/officers` | Lists built-in and dynamically registered investigating officers |
| **RBAC & Auth** | `POST` | `/api/officers` | Registers a new investigating officer with custom role, clearance & permissions |
| **RBAC & Auth** | `DELETE` | `/api/officers/{badge}` | Removes a custom investigating officer from the registry |
| **Speech AI** | `POST` | `/api/speech/transcribe` | Transcribes/auto-translates recorded witness audio via Groq Whisper `whisper-large-v3-turbo` |
| **Case Files** | `GET` | `/api/cases` | Lists all forensic cases ordered by most recently updated |
| **Case Files** | `POST` | `/api/cases` | Opens a new case, runs initial interview extraction, logs `CASE_CREATED`, synthesizes `v1` |
| **Case Files** | `GET` | `/api/cases/{case_id}` | Fetches full case record, versions & anatomy state; logs `CASE_ACCESSED` |
| **Synthesis** | `POST` | `/api/cases/{case_id}/chat` | Runs multilingual witness turn, updates 9-slot state & triggers localized inpainting |
| **Synthesis** | `POST` | `/api/cases/{case_id}/generate` | Executes full-face redraw or isolated MediaPipe + custom brush mask inpainting |
| **Synthesis** | `POST` | `/api/cases/{case_id}/geometry` | Applies OpenCV `cv2.remap` craniofacial geometry warp + `0.45`-strength SDXL refinement |
| **Synthesis** | `POST` | `/api/cases/{case_id}/mode` | Switches `sketch` ↔ `photo` mode & LoRA graphite strength; logs `MODE_TOGGLED` |
| **4K Dossier** | `POST` | `/api/cases/{case_id}/export` | Upscales `1024px` → `4096px` via Real-ESRGAN x4plus & builds signed PDF/PNG dossier |
| **4K Dossier** | `GET` | `/api/cases/{case_id}/export/download` | Streams the official printable Police Composite Dossier (`?format=pdf` or `?format=png`) |
| **Audit Chain** | `GET` | `/api/cases/{case_id}/audit` | Returns full chronological SHA-256 chain-of-custody log entries |
| **Audit Chain** | `GET` | `/api/cases/{case_id}/audit/verify` | Recomputes every SHA-256 link from `GENESIS` to `HEAD` to detect tampering |

---

## 07 // Project Blueprint

```text
mindsync/
├── Dockerfile                                # Multi-stage Node 20 + Python 3.11 production container
├── render.yaml                               # Cloud deployment blueprint
├── README.md                                 # Architectural overview & quickstart
├── docs/
│   └── OPERATIONS_GUIDE.md                   # Complete operator & field administration manual
├── backend/
│   ├── .env.example                          # Sanitized environment template
│   ├── requirements.txt                      # Cross-OS Python dependencies
│   ├── requirements-cloud.txt                # Slim cloud deployment dependencies
│   ├── config.py                             # Hardware-adaptive device & memory configuration
│   ├── database.py                           # SQLAlchemy ORM (Case, SketchVersion, AuditLog)
│   ├── schemas.py                            # Pydantic v2 request/response contracts
│   ├── main.py                               # FastAPI application (17 endpoints + SPA static serving)
│   ├── app/main.py                           # Cross-directory Uvicorn ASGI shim
│   └── services/
│       ├── groq_interviewer.py               # 7-language LLM + Whisper STT/Translate + CLIP prompt compiler
│       ├── sdxl_lightning.py                 # Zero-copy SDXL Lightning + LoRA + Tonal Graphite + cloud fallback
│       ├── mediapipe_masker.py               # 468-landmark region masking + OpenCV cv2.remap geometry warp
│       ├── esrgan_upscaler.py                # Pure-PyTorch 23-block RRDBNet 4K upscaler + ReportLab PDF builder
│       └── audit_chain.py                    # SHA-256 tamper-evident blockchain-style custody ledger
└── frontend/
    ├── .env.example                          # Optional frontend cloud environment template
    ├── index.html                            # Application shell
    ├── package.json                          # React 18, TypeScript 5.6, Tailwind CSS, Vite 5, Lucide
    └── src/
        ├── App.tsx                           # Workstation orchestrator & 4-step workflow ribbon
        ├── api.ts                            # Typed REST client, live officer roster store & fallback router
        ├── i18n.ts                           # Complete 7-language UI dictionary & speech locale registry
        ├── serverlessEngine.ts               # Browser-side resilient fallback & canvas tonal graphite engine
        └── components/
            ├── LandingLoginPortal.tsx        # Split hero landing + RBAC clearance cards + officer registration
            ├── OfficerManagementPanel.tsx    # Dynamic investigating officer role & permission manager
            ├── TopNavBar.tsx                 # Case switcher, voice New Case modal, language & badge selectors
            ├── InterviewPanel.tsx            # Step 01: Voice/Text chat, TTS Listen, 9-slot Anatomy Profile
            ├── CompositeViewport.tsx         # Step 02: 1024px canvas, Sketch/Photo/Split Curtain, zoom, timeline
            ├── FeatureAdjusters.tsx          # Step 03: Craniofacial sliders, freehand mask brush, region locks
            └── AuditLogPanel.tsx             # Step 04: Visual SHA-256 hash chain strip & integrity verifier
```

---

## 08 // Technology Matrix

| Layer | Technologies |
| :--- | :--- |
| **Generative Vision** | PyTorch, Hugging Face `diffusers`, `SG161222/RealVisXL_V4.0_Lightning`, `ostris/crayon_style_lora_sdxl` (LoRA), `AutoPipelineForInpainting`, Pure-PyTorch `RRDBNet` (`Real-ESRGAN x4plus`) |
| **Computer Vision** | Google MediaPipe Face Mesh (468 landmarks), OpenCV (`cv2.remap`, morphological dilation, `31×31` Gaussian feathering, Tonal Graphite Dodge-and-Burn), NumPy, Pillow |
| **Conversational & Speech AI** | Groq API (`qwen/qwen3.8-27b`, `openai/gpt-oss-120b`), Groq Whisper (`whisper-large-v3-turbo`), Local Ollama (`llama3.2:3b`), Web Speech API (`SpeechRecognition` & `speechSynthesis`) |
| **Backend & Security** | FastAPI, Uvicorn, Pydantic v2, SQLAlchemy, SQLite, ReportLab (PDF), `hashlib` SHA-256 Chain-of-Custody, Dynamic Role-Based Access Control (RBAC) |
| **Frontend & Infra** | React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons, Multi-Stage Docker |
