# MindSync — Complete Operations & Field Administration Manual

> **Document Scope**: End-to-end operating procedures for investigators, forensic sketch artists, evidence auditors, and system administrators running **MindSync — AI Forensic Composite & Biometric Evidence Workstation**.

---

## Table of Contents

1. [System Concept & Investigation Lifecycle](#1-system-concept--investigation-lifecycle)
2. [Clearance Portal & Dynamic Officer Role Management (RBAC)](#2-clearance-portal--dynamic-officer-role-management-rbac)
3. [Opening a Case File & Locked-Seed Protocol](#3-opening-a-case-file--locked-seed-protocol)
4. [Step 01 — Multilingual Voice & Text Cognitive Witness Interview](#4-step-01--multilingual-voice--text-cognitive-witness-interview)
5. [Step 02 — Composite Viewport, Split-Compare Curtain & Version Time-Travel](#5-step-02--composite-viewport-split-compare-curtain--version-time-travel)
6. [Step 03 — Surgical Feature Inpainting, Craniofacial Sliders & Mask Brush](#6-step-03--surgical-feature-inpainting-craniofacial-sliders--mask-brush)
7. [Step 04 — 4K Real-ESRGAN Dossier Export & SHA-256 Chain-of-Custody Auditing](#7-step-04--4k-real-esrgan-dossier-export--sha-256-chain-of-custody-auditing)
8. [Configuration Reference (`backend/.env` & `frontend/.env`)](#8-configuration-reference-backendenv--frontendenv)
9. [Runtime Modes & Resilient Fallbacks](#9-runtime-modes--resilient-fallbacks)
10. [Troubleshooting & Field Playbook](#10-troubleshooting--field-playbook)

---

## 1. System Concept & Investigation Lifecycle

MindSync replaces ad-hoc prompting with a **deterministic, region-isolated forensic workflow**:

1. **Structured Memory State**: Instead of letting prompts drift turn-to-turn, MindSync maintains a live **9-Attribute Forensic Anatomy Schema** (`age`, `gender`, `ethnicity`, `face_shape_and_jawline`, `eyes`, `nose`, `mouth_and_lips`, `hair_and_facial_hair`, `distinguishing_marks`).
2. **Locked Identity Seed**: Every case file is assigned an immutable integer `seed` (e.g., `#421337`). All subsequent localized edits preserve the suspect's underlying biometric identity.
3. **Synchronized Dual Rendering**: Every synthesis step produces both a **1024×1024 Photorealistic Mugshot** and a pixel-aligned **1024×1024 Forensic Graphite Sketch**, enabling instant side-by-side witness verification.
4. **Immutable Audit Trail**: Every read, generation, inpaint, geometry warp, mode switch, and 4K export is hashed into a per-case **SHA-256 Chain of Custody**.

---

## 2. Clearance Portal & Dynamic Officer Role Management (RBAC)

### Signing In
When launching MindSync, operators land on the **Officer Clearance Authentication** portal:
- **Quick-Select Demo Profiles**: Click any built-in role card to auto-fill its Badge ID and PIN, then click **Sign In**.
  - `DET-4092` / PIN `4092` — *Det. Vikram Rathore* (`LEVEL-4 BIO-FORENSICS`, Full Access + Officer Admin)
  - `INSP-8814` / PIN `8814` — *Insp. Ananya Deshmukh* (`LEVEL-5 COMMAND`, Full Access + Officer Admin)
  - `CSI-2190` / PIN `2190` — *Specialist Rohan Kulkarni* (`LEVEL-3 CHAIN-OF-CUSTODY`, Read-Only Auditor)
- **Read-Only Auditor Safeguard**: Signing in as an officer without the `inpaint` permission locks all modification controls (chat submission, geometry sliders, mask brush, and new case creation) while permitting timeline inspection, split-curtain comparison, 4K export, and SHA-256 audit verification.

### Adding & Managing Investigating Officer Roles
MindSync supports adding new investigating officers at runtime from **two locations**:
- **Before Sign-In**: Click **`+ Add Officer Role`** on the Landing Login Portal.
- **After Sign-In**: Click **`Officers`** in the Top Navigation Bar (visible to officers carrying the `manage_officers` permission).

#### Role Templates Included
| Template | Default Clearance | Default Permissions |
| :--- | :--- | :--- |
| **Lead Investigating Officer** | `LEVEL-4 INVESTIGATIONS` | `create_case`, `interview`, `inpaint`, `geometry`, `export_4k`, `verify_audit` |
| **Forensic Composite Artist** | `LEVEL-4 BIO-FORENSICS` | `interview`, `inpaint`, `geometry`, `export_4k` |
| **Field Investigator (Interview Only)** | `LEVEL-2 FIELD` | `create_case`, `interview` |
| **Evidence Auditor (Read/Verify)** | `LEVEL-3 CHAIN-OF-CUSTODY` | `verify_audit`, `export_4k` |
| **Station Commander (Administrator)** | `LEVEL-5 COMMAND` | All 7 permissions including `manage_officers` |

#### Operating Steps to Register a New Officer
1. Select one of the 5 role templates (auto-generates a suggested Badge ID prefix like `IO-5482`, role title, clearance, and default checkboxes) or customize any field manually.
2. Enter the **Badge ID** (3–32 alphanumeric/dash characters), **4–12 digit Security PIN**, **Full Name & Rank**, **Role Title**, and **Clearance Level**.
3. Check or uncheck any of the **7 granular permissions** and click **Register Officer**.
4. The new officer immediately appears in the **Login Portal role cards** (with PIN hidden for security) and in the **Top Navigation Bar officer switcher**.
5. To revoke a custom officer account, click the **Trash** icon next to their name in the Active Roster. *(Built-in accounts and the currently signed-in account are protected from deletion.)*

> **Storage Note**: Custom officer accounts persist on the backend in `backend/officers_registry.json` (gitignored so PINs are never committed to Git) and mirror into browser `localStorage` when running in offline/serverless mode.

---

## 3. Opening a Case File & Locked-Seed Protocol

1. Click **`+ New Case`** in the Top Navigation Bar (requires `create_case` permission).
2. Fill in:
   - **Case Title** (e.g., `Case #2026-9042: Bank Vault Witness Composite`)
   - **Eyewitness Identifier** (e.g., `Eyewitness R. Sharma`)
   - **Initial Suspect Statement**: Type directly or click the **Microphone button** inside the modal to dictate hands-free.
3. Click **Create Case & Generate Sketch**.
4. MindSync automatically:
   - Generates a unique Case ID (`CF-2026-XXXX`) and locks a deterministic `seed` displayed as `#XXXXXX` in the top bar.
   - Extracts all 9 facial anatomy attributes from the opening statement.
   - Synthesizes **Version 1 (`v1`)** in both Sketch and Photo modes.
   - Appends `CASE_CREATED` and `SKETCH_GENERATED` links to the case's SHA-256 audit chain.

> **Switching Cases**: Use the **Active Case Dossier** dropdown in the top bar to switch between open cases at any time; each access appends a `CASE_ACCESSED` custody record.

---

## 4. Step 01 — Multilingual Voice & Text Cognitive Witness Interview

Located in the **Left Panel**, this module guides the eyewitness step by step:

### Language Selection (7 Supported Languages)
Use the globe switcher (`🌐`) on the Login Portal or Top Navigation Bar to choose:
- **English (`en`)** · **हिन्दी (`hi`)** · **ಕನ್ನಡ (`kn`)** · **తెలుగు (`te`)** · **தமிழ் (`ta`)** · **Español (`es`)** · **Français (`fr`)**

**Important Behavior**:
- When a regional language (e.g., Telugu, Hindi, Kannada, Tamil) is selected, the UI labels, speech recognition locale, and AI interviewer replies switch to that language while internal diffusion prompts are compiled in clean English.
- When **English (`en`)** is selected, even if an eyewitness speaks or enters regional text (e.g., Telugu), MindSync automatically translates the input via Groq Whisper's translation endpoint + LLM safeguard so the official English transcript stays strictly in English.

### Using Voice Dictation & Readback
1. Click **`Speak`** (microphone button) next to the chat input.
2. Speak naturally while the animated 4-bar waveform indicator listens:
   - In Chrome/Edge/Safari, low-latency browser `SpeechRecognition` streams live interim transcripts.
   - In browsers without Web Speech API, MindSync records WebM audio via `MediaRecorder` and transcribes/translates it server-side through `/api/speech/transcribe` (**Groq Whisper `whisper-large-v3-turbo`**).
3. Click **Stop / Finish Dictation**, verify the transcript in the text box, and press **Send** (`Update Sketch`).
4. Click **`Listen`** on any AI Forensic Artist message to read follow-up questions aloud via browser Text-to-Speech in the active language.

### Inspecting the Live 9-Attribute Anatomy Profile
Toggle the header pill at the top of the Left Panel from **`Interview Chat`** to **`Suspect Profile`** to audit all 9 structured anatomical slots extracted from the interview (`Estimated Age`, `Gender Identity`, `Complexion / Heritage`, `Craniofacial & Jawline`, `Ocular & Eyebrow Anatomy`, `Nasal Bridge & Nostrils`, `Oral Commissure & Lips`, `Cranial Hair & Beard`, and `Scars / Tattoos / Marks`).

### Target Facial Region Filter Chips
At the top of the interview panel, operators can control isolation scope before sending a statement:
- **`Auto-Detect (AI)`** *(Default)*: The LLM automatically classifies whether the statement changes 1–2 localized regions or requires a full-face synthesis.
- **`Jawline & Chin`**, **`Eyes & Brows`**, **`Nose Bridge`**, **`Mouth & Lips`**, **`Hair & Beard`**: Forces surgical masking strictly to that anatomical zone so all other facial features stay untouched.
- **`Full Face`**: Re-synthesizes the full composite while respecting the locked case seed.

---

## 5. Step 02 — Composite Viewport, Split-Compare Curtain & Version Time-Travel

Located in the **Center Panel**:

1. **Three Viewing Modes**:
   - **`Pencil Sketch`**: Displays the hand-shaded forensic graphite rendering (`RealVisXL` + Sketch LoRA + Tonal Graphite Dodge-and-Burn pipeline).
   - **`Photo Mode`**: Displays the synchronized photorealistic suspect mugshot.
   - **`Split Compare`**: Overlays Sketch (left) and Photo (right) with an interactive vertical drag handle (`◄►`) so witnesses can verify bone structure, scars, and lighting alignment pixel-for-pixel.
2. **Graphite Intensity Slider**: Adjusts the Sketch LoRA adapter weight (`0.0` to `1.2`) in real time when switching or regenerating Sketch Mode.
3. **468-Landmark Mask Overlay**: Click **`Show Mask`** to superimpose the exact feathered anatomical polygon mask used on the selected version.
4. **Precision Magnification**: Zoom from **`100%` to `200%`** to inspect fine details such as eye creases, nasal bridge contour, or scar placement.
5. **Version History Timeline**: Click any version card (`v1`, `v2`, `v3`, ...) along the bottom strip to inspect earlier iterations, their target regions, prompts, and inference latency (`ms`) without losing newer versions.

---

## 6. Step 03 — Surgical Feature Inpainting, Craniofacial Sliders & Mask Brush

Located in the **Right Panel** (disabled automatically for Read-Only Auditors):

### A. Craniofacial Geometry Sliders (`OpenCV cv2.remap` + `0.45`-Strength SDXL Refinement)
Fine-tune four biometric proportions from **`-0.80`** (narrower) to **`+0.80`** (wider):
- **Jawline / Mandibular Width**
- **Inter-Pupillary Eye Spacing**
- **Nasal Bridge / Nostril Width**
- **Oral Commissure / Mouth Width**

Click **`Apply Geometry Warp + Refine`**:
1. `backend/services/mediapipe_masker.py` extracts the 468 facial landmarks and applies localized OpenCV `cv2.remap` displacement fields.
2. Builds a feathered mask over only the altered zones.
3. Runs a `0.45`-strength SDXL inpainting pass to restore natural skin texture and pencil grain seamlessly.

### B. Freehand Viewport Mask Brush
For localized distinguishing marks (e.g., a cheek scar, mole, eyebrow cut, or specific birthmark):
1. Click **`Brush on Sketch`** in the Right Panel and adjust the brush radius.
2. Paint directly over the target zone on the Center Composite Viewport.
3. Either submit a targeted description in chat (e.g., *"Add a faint diagonal scar across the left cheek"*) or click **`Redraw Masked Region`** to inpaint strictly inside your painted strokes.
4. Click **`Clear Brush`** to discard the custom mask.

### C. One-Click Isolated Region Redraws
Use the dedicated region redraw buttons (`Jawline`, `Eyes`, `Nose`, `Mouth`, `Hair`, `Full Face`) to trigger an isolated pass using the current 9-slot anatomy profile without entering a new chat turn.

---

## 7. Step 04 — 4K Real-ESRGAN Dossier Export & SHA-256 Chain-of-Custody Auditing

### Exporting a 4K Courtroom-Ready Police Dossier
1. Click **`Export 4K Dossier`** in the Top Navigation Bar.
2. The backend runs [`backend/services/esrgan_upscaler.py`](../backend/services/esrgan_upscaler.py):
   - Auto-downloads `RealESRGAN_x4plus.pth` (`64 MB`) into `backend/weights/` on first use.
   - Runs pure-PyTorch `RRDBNet` (`23 RRDB blocks`, `tile=512`, `tile_pad=10`) to super-resolve `1024×1024` → **`4096×4096`**.
   - Assembles an official formatted **Police Composite Dossier** containing Case ID, Officer Badge & Name, Witness ID, Locked Seed, 9-Attribute Forensic Profile, 4K Composite Image, and the active **SHA-256 Chain-of-Custody Head Hash**.
3. From the export preview modal, download either:
   - **Official PDF Dossier** (`/api/cases/{id}/export/download?format=pdf`)
   - **High-Res PNG Dossier** (`/api/cases/{id}/export/download?format=png`)

### Verifying the SHA-256 Chain of Custody
Located in the **Bottom Audit Dock**:
1. Review the chronological **Blockchain-Style Hash Strip** (`GENESIS ➔ #1 CASE_CREATED ➔ #2 SKETCH_GENERATED ➔ ...`), inspecting each event's timestamp, officer badge, IP address, and truncated hash.
2. Click **`Verify Chain of Custody`** (`GET /api/cases/{id}/audit/verify`).
3. The backend recomputes every single SHA-256 digest from `GENESIS` (`"0" × 64`) to `HEAD`:
   - **Green Verified Banner**: Confirms zero tampering across all records.
   - **Red Tamper Alert**: Pinpoints the exact `tampered_record_id` where a hash mismatch or broken link occurred.

---

## 8. Configuration Reference (`backend/.env` & `frontend/.env`)

### Backend (`backend/.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | `""` | Free API key from [console.groq.com/keys](https://console.groq.com/keys) for fast multilingual LLM & Whisper STT. |
| `GROQ_MODEL` | `qwen/qwen3.8-27b` | Primary Groq chat model (falls back automatically to `openai/gpt-oss-120b` → Ollama → Forensic NLP). |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint for offline LLM interviewing. |
| `OLLAMA_MODEL` | `llama3.2:3b` | Local Ollama fallback model tag. |
| `DEVICE` | `auto` | Auto-detects `cuda`, `mps`, or `cpu` at runtime (`fp16` on GPU accelerators, `fp32` on CPU). |
| `ENABLE_SDXL_AUTOLOAD` | `true` | `true` loads local 6.6 GB SDXL Lightning; `false` skips local download and uses instant cloud/lightweight synthesis. |
| `ENABLE_CLOUD_SDXL_FALLBACK` | `true` | Enables free cloud ZeroGPU diffusion fallback on CPU-only hosts. |
| `HF_TOKEN` | `""` | Optional Hugging Face Read token for higher download/ZeroGPU rate limits. |
| `SDXL_MODEL_ID` | `SG161222/RealVisXL_V4.0_Lightning` | Base SDXL Lightning checkpoint ID. |
| `LORA_REPO_ID` | `ostris/crayon_style_lora_sdxl` | Forensic sketch LoRA repository ID. |
| `LORA_WEIGHT_NAME` | `crayons_v1_sdxl.safetensors` | LoRA safetensors weight filename. |
| `DEFAULT_LORA_SCALE` | `0.75` | Default LoRA strength in Sketch Mode (`0.0`–`1.2`). |
| `SDXL_NUM_STEPS` | `6` | Diffusion inference steps (`4`–`6` recommended for Lightning). |
| `SDXL_GUIDANCE_SCALE` | `1.5` | Classifier-Free Guidance (CFG) scale for Lightning trailing scheduler. |
| `ESRGAN_TILE_SIZE` | `512` | Tiled patch size (`px`) for memory-safe 4K upscaling. |
| `ESRGAN_TILE_PAD` | `10` | Overlap padding (`px`) eliminating tile seam artifacts. |
| `DATABASE_URL` | `sqlite:///./forensic_cases.db` | SQLAlchemy database connection string. |

### Frontend (`frontend/.env` — Optional for Split Cloud Deployments)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | `""` | Leave empty for local dev (Vite proxies `/api` and `/outputs` to port `8000`) or Docker single-container deployments. Set only when hosting the static frontend separately from FastAPI. |
| `VITE_GROQ_API_KEY` | `""` | Optional key for static-only browser serverless fallback mode. |
| `VITE_HF_TOKEN` | `""` | Optional Hugging Face token for static-only ZeroGPU fallback mode. |

---

## 9. Runtime Modes & Resilient Fallbacks

| Deployment Scenario | Recommended Settings | Expected Behavior |
| :--- | :--- | :--- |
| **GPU Workstation (NVIDIA CUDA / Apple Silicon)** | `ENABLE_SDXL_AUTOLOAD=true` | Full local 1024×1024 `RealVisXL_V4.0_Lightning` + `crayons_v1_sdxl` LoRA + Zero-Copy `AutoPipelineForInpainting` + Pure-PyTorch Real-ESRGAN 4K. |
| **Standard CPU Laptop / Low-RAM Cloud** | `ENABLE_SDXL_AUTOLOAD=false`, `ENABLE_CLOUD_SDXL_FALLBACK=true` | Zero 6.6 GB download; uses cloud ZeroGPU FLUX/SDXL + local 468-landmark masking + Tonal Graphite Sketch filter + full SQLite & SHA-256 custody chain. |
| **100% Air-Gapped / Offline Workstation** | Install Ollama (`ollama pull llama3.2:3b`) + pre-cached Hugging Face weights | Runs local Ollama interviewer + cached SDXL Lightning + local OpenCV/MediaPipe masking with zero external network traffic. |
| **Single-Container Docker** | `docker build` + `docker run -p 7860:7860` | FastAPI serves both REST APIs and compiled React static bundle on port `7860`. |

---

## 10. Troubleshooting & Field Playbook

| Symptom | Cause | Resolution |
| :--- | :--- | :--- |
| **First generation takes 2–5 minutes** | Hugging Face is caching the `6.6 GB` `RealVisXL_V4.0_Lightning` checkpoint on first run. | Wait for download once (cached in `~/.cache/huggingface/hub/`), or set `ENABLE_SDXL_AUTOLOAD=false` in `backend/.env` for instant lightweight mode. |
| **`Ignoring mediapipe` during `pip install` on Python 3.13** | Google MediaPipe wheels currently target Python `≤ 3.12`. | Expected and safe! `mediapipe_masker.py` automatically engages its built-in **OpenCV 468-Landmark Proportional Anatomical Projector**. For native MediaPipe C++, use Python `3.11` or `3.12`. |
| **Microphone button doesn't capture audio** | Browser blocked mic permission or insecure origin. | Use Chrome/Edge on `http://localhost:5173` (or HTTPS) and click **Allow** on the microphone prompt. |
| **Windows PowerShell blocks `.venv\Scripts\Activate.ps1`** | Default PowerShell execution policy. | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` before activating. |
| **Backend port `8000` already in use** | Another Uvicorn instance is running. | Stop the existing process or pass `--port 8001` and update `frontend/vite.config.ts`. |
