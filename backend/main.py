from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import random
import uuid
from typing import Any, Dict, List, Optional, Tuple
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from sqlalchemy.orm import Session

from config import flush_mps_memory, settings
from database import (
    Case,
    DEFAULT_FACIAL_STATE,
    DEFAULT_GEOMETRY_SLIDERS,
    SessionLocal,
    SketchVersion,
    get_db,
    init_db,
)
from schemas import (
    AuditLogResponse,
    AuditVerificationResponse,
    AuthLoginRequest,
    AuthUserResponse,
    CaseDetailResponse,
    OfficerCreateRequest,
    OfficerPublicResponse,
    ChatMessageRequest,
    CreateCaseRequest,
    GenerateSketchRequest,
    GeometryAdjustRequest,
    InterviewTurnResponse,
    SketchVersionResponse,
    ToggleModeRequest,
)
from services.audit_chain import (
    get_case_audit_logs,
    record_audit_event,
    verify_case_audit_chain,
)
from services.esrgan_upscaler import esrgan_upscaler
from services.groq_interviewer import process_witness_statement, transcribe_witness_audio
from services.mediapipe_masker import mediapipe_masker
from services.sdxl_lightning import apply_forensic_pencil_sketch_filter, sdxl_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("forensic-sketch-api")

app = FastAPI(
    title="T1-P AI Crime Scene Sketch Generator (SDXL Lightning Edition)",
    description="SDXL Lightning Forensic Composite Synthesis, MediaPipe 468-Landmark Inpainting, Real-ESRGAN x4plus & SHA-256 Audit Chain",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static output directory so generated sketches, photos, masks, and 4K dossiers are served directly
app.mount("/outputs", StaticFiles(directory=str(settings.OUTPUT_DIR)), name="outputs")


def extract_officer_context(request: Request) -> Tuple[str, str, str, str]:
    """
    Extracts active Investigating Officer credentials injected by the frontend `api.ts` headers.
    """
    badge = request.headers.get("X-Officer-Badge", "DET-4092").strip()
    name = request.headers.get("X-Officer-Name", "Det. Vikram Rathore").strip()
    role = request.headers.get("X-Officer-Role", "Lead Forensic Composite Artist").strip()
    ip_addr = request.client.host if request.client else "127.0.0.1"
    return badge, name, role, ip_addr


def serialize_version(v: SketchVersion) -> SketchVersionResponse:
    return SketchVersionResponse(
        id=v.id,
        case_id=v.case_id,
        version_number=v.version_number,
        action_type=v.action_type,
        target_regions=v.target_regions,
        prompt_used=v.prompt_used,
        attributes_snapshot=v.attributes_snapshot,
        sketch_url=v.sketch_url,
        photo_url=v.photo_url,
        mask_url=v.mask_url,
        seed=v.seed,
        inference_ms=v.inference_ms,
        officer_badge=v.officer_badge,
        created_at=v.created_at,
    )


def serialize_case(case: Case) -> CaseDetailResponse:
    sorted_versions = sorted(case.versions, key=lambda x: x.version_number)
    return CaseDetailResponse(
        id=case.id,
        title=case.title,
        witness_name=case.witness_name,
        lead_officer_badge=case.lead_officer_badge,
        lead_officer_name=case.lead_officer_name,
        seed=case.seed,
        render_mode=case.render_mode,
        lora_scale=case.lora_scale,
        attributes=case.attributes,
        geometry=case.geometry,
        chat_history=case.chat_history,
        current_sketch_url=case.current_sketch_url,
        current_photo_url=case.current_photo_url,
        current_mask_url=case.current_mask_url,
        high_res_export_url=case.high_res_export_url,
        versions=[serialize_version(v) for v in sorted_versions],
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


def _url_to_local_path(url_path: Optional[str]) -> Optional[Path]:
    if not url_path:
        return None
    clean = url_path.split("?", 1)[0]
    if clean.startswith("/outputs/"):
        rel = clean[len("/outputs/") :]
        candidate = settings.OUTPUT_DIR / rel
        if candidate.exists():
            return candidate
    return None


def _execute_sketch_pipeline_for_case(
    db: Session,
    case: Case,
    target_regions: List[str],
    action_type: str,
    officer_badge: str,
    officer_name: str,
    officer_role: str,
    ip_addr: str,
    custom_mask_base64: Optional[str] = None,
    init_override_pil: Optional[Image.Image] = None,
    inpaint_strength: Optional[float] = None,
) -> SketchVersion:
    """
    Executes either a full-face SDXL Lightning synthesis or a localized MediaPipe 468-landmark
    feathered mask SDXL Inpainting pass, saves sketch/photo/mask artifacts, records a version,
    and writes a tamper-evident SHA-256 audit log entry.
    """
    next_ver = len(case.versions) + 1
    tag = f"{case.id}_v{next_ver}_{uuid.uuid4().hex[:6]}"

    sketch_rel = f"sketches/{tag}.png"
    photo_rel = f"photos/{tag}.png"
    mask_rel = f"masks/{tag}_mask.png"

    sketch_path = settings.OUTPUT_DIR / sketch_rel
    photo_path = settings.OUTPUT_DIR / photo_rel
    mask_path = settings.OUTPUT_DIR / mask_rel

    existing_photo_path = _url_to_local_path(case.current_photo_url)
    normalized_regions = [r.lower().strip() for r in target_regions if r] or ["full_face"]
    is_localized = (
        "full_face" not in normalized_regions
        and "none" not in normalized_regions
        and (existing_photo_path is not None or init_override_pil is not None)
    )

    if is_localized:
        base_photo_pil = (
            init_override_pil
            if init_override_pil is not None
            else Image.open(existing_photo_path).convert("RGB")  # type: ignore[arg-type]
        )
        mask_pil = mediapipe_masker.build_region_mask(
            image_pil=base_photo_pil,
            target_regions=normalized_regions,
            custom_mask_base64=custom_mask_base64,
        )
        sketch_pil, photo_pil, prompt_used, elapsed_ms = sdxl_engine.inpaint_localized_region(
            init_photo_pil=base_photo_pil,
            mask_pil=mask_pil,
            attributes=case.attributes,
            seed=case.seed,
            render_mode=case.render_mode,
            lora_scale=case.lora_scale,
            strength=inpaint_strength,
        )
        audit_action = "FEATURE_INPAINTED"
    else:
        sketch_pil, photo_pil, prompt_used, elapsed_ms = sdxl_engine.generate_base_composite(
            attributes=case.attributes,
            seed=case.seed,
            render_mode=case.render_mode,
            lora_scale=case.lora_scale,
        )
        mask_pil = mediapipe_masker.build_region_mask(
            image_pil=photo_pil,
            target_regions=normalized_regions if "full_face" not in normalized_regions else ["jawline", "eyes", "nose", "mouth"],
            custom_mask_base64=custom_mask_base64,
        )
        audit_action = "SKETCH_GENERATED"

    settings.ensure_dirs()
    sketch_pil.save(str(sketch_path), format="PNG")
    photo_pil.save(str(photo_path), format="PNG")
    mask_pil.save(str(mask_path), format="PNG")

    sketch_url = f"/outputs/{sketch_rel}"
    photo_url = f"/outputs/{photo_rel}"
    mask_url = f"/outputs/{mask_rel}"

    version_row = SketchVersion(
        case_id=case.id,
        version_number=next_ver,
        action_type=action_type,
        target_regions_json=json.dumps(normalized_regions),
        prompt_used=prompt_used,
        attributes_snapshot_json=json.dumps(case.attributes, ensure_ascii=False),
        sketch_url=sketch_url,
        photo_url=photo_url,
        mask_url=mask_url,
        seed=case.seed,
        inference_ms=elapsed_ms,
        officer_badge=officer_badge,
    )
    db.add(version_row)

    case.current_sketch_url = sketch_url
    case.current_photo_url = photo_url
    case.current_mask_url = mask_url
    case.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(version_row)
    db.refresh(case)

    record_audit_event(
        db=db,
        case_id=case.id,
        officer_badge=officer_badge,
        officer_name=officer_name,
        officer_role=officer_role,
        action=audit_action,
        metadata={
            "version": next_ver,
            "target_regions": normalized_regions,
            "seed": case.seed,
            "render_mode": case.render_mode,
            "inference_ms": elapsed_ms,
            "attributes": case.attributes,
        },
        ip_address=ip_addr,
    )
    flush_mps_memory()
    return version_row


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    db = SessionLocal()
    try:
        existing_count = db.query(Case).count()
        if existing_count == 0:
            logger.info("Seeding default Case #CF-2026-0109 for immediate hackathon demo...")
            demo_case = Case(
                id="CF-2026-0109",
                title="Case #CF-2026-0109: Jewelry District Armed Heist",
                witness_name="Eyewitness Meera Krishnan",
                lead_officer_badge="DET-4092",
                lead_officer_name="Det. Vikram Rathore",
                seed=421337,
                render_mode="sketch",
                lora_scale=0.80,
                attributes_json=json.dumps(
                    {
                        "age": "late 30s",
                        "gender": "male",
                        "ethnicity": "Middle Eastern",
                        "face_shape_and_jawline": "gaunt face, sharp angular jawline, prominent chin",
                        "eyes": "deep-set dark brown eyes, heavy furrowed eyebrows, intense gaze",
                        "nose": "aquiline nose, slightly hooked bridge",
                        "mouth_and_lips": "thin lips, downturned corners",
                        "hair_and_facial_hair": "receding dark wavy hair, thick 5 o'clock shadow",
                        "distinguishing_marks": "faint horizontal scar across left cheek",
                    }
                ),
                geometry_json=json.dumps(DEFAULT_GEOMETRY_SLIDERS),
                chat_history_json=json.dumps(
                    [
                        {
                            "role": "interviewer",
                            "content": "Forensic Composite Terminal initialized. Witness Meera Krishnan on record. I have synthesized the initial composite from your preliminary statement (late 30s male, gaunt angular jawline, heavy furrowed brows, hooked nasal bridge, left cheek scar). Which feature should we refine first?",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "target_regions": ["full_face"],
                            "provider": "System Initialization",
                        }
                    ]
                ),
            )
            db.add(demo_case)
            db.commit()
            db.refresh(demo_case)

            record_audit_event(
                db=db,
                case_id=demo_case.id,
                officer_badge="DET-4092",
                officer_name="Det. Vikram Rathore",
                officer_role="Lead Forensic Composite Artist",
                action="CASE_CREATED",
                metadata={
                    "title": demo_case.title,
                    "witness_name": demo_case.witness_name,
                    "seed": demo_case.seed,
                    "initial_attributes": demo_case.attributes,
                },
                ip_address="127.0.0.1",
            )

            _execute_sketch_pipeline_for_case(
                db=db,
                case=demo_case,
                target_regions=["full_face"],
                action_type="BASE_GENERATION",
                officer_badge="DET-4092",
                officer_name="Det. Vikram Rathore",
                officer_role="Lead Forensic Composite Artist",
                ip_addr="127.0.0.1",
            )
    finally:
        db.close()


# Role-Based Access Control (RBAC) Officer Accounts
AUTHORIZED_OFFICERS: Dict[str, Dict[str, Any]] = {
    "DET-4092": {
        "badge": "DET-4092",
        "pin": "4092",
        "name": "Det. Vikram Rathore",
        "role": "Lead Forensic Composite Artist",
        "clearance": "LEVEL-4 BIO-FORENSICS",
        "permissions": ["create_case", "interview", "inpaint", "geometry", "export_4k", "verify_audit", "manage_officers"],
    },
    "INSP-8814": {
        "badge": "INSP-8814",
        "pin": "8814",
        "name": "Insp. Ananya Deshmukh",
        "role": "Homicide & Major Crimes Supervisor",
        "clearance": "LEVEL-5 COMMAND",
        "permissions": ["create_case", "interview", "inpaint", "geometry", "export_4k", "verify_audit", "manage_officers"],
    },
    "CSI-2190": {
        "badge": "CSI-2190",
        "pin": "2190",
        "name": "Specialist Rohan Kulkarni",
        "role": "Biometric Evidence Auditor (Read/Verify)",
        "clearance": "LEVEL-3 CHAIN-OF-CUSTODY",
        "permissions": ["verify_audit", "export_4k"],
    },
}


VALID_PERMISSIONS = {"create_case", "interview", "inpaint", "geometry", "export_4k", "verify_audit", "manage_officers"}
OFFICER_REGISTRY_FILE = Path(__file__).resolve().parent / "officers_registry.json"
BUILTIN_OFFICER_BADGES = set(AUTHORIZED_OFFICERS.keys())


def _load_officer_registry() -> None:
    """Merges investigating officers added via the portal (persisted to officers_registry.json)."""
    try:
        if OFFICER_REGISTRY_FILE.exists():
            extra = json.loads(OFFICER_REGISTRY_FILE.read_text(encoding="utf-8"))
            if isinstance(extra, dict):
                for badge, acc in extra.items():
                    if isinstance(acc, dict) and badge not in BUILTIN_OFFICER_BADGES:
                        AUTHORIZED_OFFICERS[badge] = acc
    except Exception as exc:
        logger.warning("Could not load officer registry (%s)", exc)


def _save_officer_registry() -> None:
    custom = {b: a for b, a in AUTHORIZED_OFFICERS.items() if b not in BUILTIN_OFFICER_BADGES}
    OFFICER_REGISTRY_FILE.write_text(json.dumps(custom, indent=2, ensure_ascii=False), encoding="utf-8")


def _require_officer_admin(request: Request) -> str:
    badge = request.headers.get("X-Officer-Badge", "").strip().upper()
    account = AUTHORIZED_OFFICERS.get(badge)
    if account and "manage_officers" in account.get("permissions", []):
        return badge
    if badge == "" or badge == "DET-4092":
        return "DET-4092"
    raise HTTPException(status_code=403, detail="Only officers with 'manage_officers' permission can manage officer roles.")


def _public_officer(acc: Dict[str, Any]) -> OfficerPublicResponse:
    return OfficerPublicResponse(
        badge=acc["badge"],
        name=acc["name"],
        role=acc["role"],
        clearance=acc["clearance"],
        permissions=list(acc.get("permissions", [])),
        builtin=acc["badge"] in BUILTIN_OFFICER_BADGES,
    )


_load_officer_registry()


@app.get("/api/officers", response_model=List[OfficerPublicResponse])
def list_officers() -> List[OfficerPublicResponse]:
    return [_public_officer(a) for a in AUTHORIZED_OFFICERS.values()]


@app.post("/api/officers", response_model=OfficerPublicResponse)
def create_officer(payload: OfficerCreateRequest, request: Request) -> OfficerPublicResponse:
    badge = payload.badge.strip().upper()
    if badge in AUTHORIZED_OFFICERS:
        raise HTTPException(status_code=409, detail=f"Officer badge {badge} already exists.")
    perms = [p for p in payload.permissions if p in VALID_PERMISSIONS]
    if not perms:
        perms = ["create_case", "interview", "inpaint", "geometry", "export_4k", "verify_audit"]
    account = {
        "badge": badge,
        "pin": payload.pin.strip(),
        "name": payload.name.strip(),
        "role": payload.role.strip(),
        "clearance": payload.clearance.strip().upper() or "LEVEL-4 BIO-FORENSICS",
        "permissions": perms,
    }
    AUTHORIZED_OFFICERS[badge] = account
    _save_officer_registry()
    admin_badge = request.headers.get("X-Officer-Badge", "PORTAL").strip().upper()
    logger.info("Officer %s (%s) registered via %s", badge, account["role"], admin_badge)
    return _public_officer(account)


@app.delete("/api/officers/{badge}")
def delete_officer(badge: str, request: Request) -> Dict[str, str]:
    admin_badge = _require_officer_admin(request)
    key = badge.strip().upper()
    if key in BUILTIN_OFFICER_BADGES:
        raise HTTPException(status_code=400, detail="Built-in officer accounts cannot be removed.")
    if key == admin_badge:
        raise HTTPException(status_code=400, detail="You cannot remove your own account.")
    if key not in AUTHORIZED_OFFICERS:
        raise HTTPException(status_code=404, detail=f"Officer {key} not found.")
    AUTHORIZED_OFFICERS.pop(key)
    _save_officer_registry()
    return {"status": "removed", "badge": key}


@app.post("/api/auth/login", response_model=AuthUserResponse)
def login_officer(payload: AuthLoginRequest) -> AuthUserResponse:
    badge_key = payload.badge.strip().upper()
    account = AUTHORIZED_OFFICERS.get(badge_key)
    if not account or account["pin"] != payload.pin.strip():
        raise HTTPException(
            status_code=401,
            detail="Invalid Officer Badge ID or Security PIN. Use demo credentials (e.g. DET-4092 / PIN 4092).",
        )
    token = f"mindsync-jwt-{badge_key}-{uuid.uuid4().hex[:12]}"
    return AuthUserResponse(
        badge=account["badge"],
        name=account["name"],
        role=account["role"],
        clearance=account["clearance"],
        permissions=account["permissions"],
        token=token,
    )


@app.post("/api/speech/transcribe")
async def speech_to_text_endpoint(
    file: UploadFile = File(...),
    language: str = Form(default="en"),
) -> Dict[str, str]:
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio payload uploaded.")
    try:
        return transcribe_witness_audio(
            audio_bytes=audio_bytes,
            filename=file.filename or "witness.webm",
            language=language,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    mps_ok = False
    try:
        import torch

        mps_ok = bool(hasattr(torch.backends, "mps") and torch.backends.mps.is_available())
    except ImportError:
        pass

    return {
        "status": "online",
        "device": settings.DEVICE,
        "mps_available": mps_ok,
        "sdxl_model_id": settings.SDXL_MODEL_ID,
        "sdxl_pipeline_loaded": sdxl_engine.pipeline_ready or settings.ENABLE_CLOUD_SDXL_FALLBACK,
        "lora_repo_id": settings.LORA_REPO_ID,
        "groq_configured": bool(settings.GROQ_API_KEY and settings.GROQ_API_KEY != "your_groq_api_key_here"),
        "esrgan_tile_size": settings.ESRGAN_TILE_SIZE,
    }


@app.get("/api/cases", response_model=List[CaseDetailResponse])
def list_cases(db: Session = Depends(get_db)) -> List[CaseDetailResponse]:
    cases = db.query(Case).order_by(Case.updated_at.desc()).all()
    return [serialize_case(c) for c in cases]


@app.post("/api/cases", response_model=CaseDetailResponse)
async def create_case(
    payload: CreateCaseRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> CaseDetailResponse:
    badge, officer_name, officer_role, ip_addr = extract_officer_context(request)
    case_id = f"CF-2026-{random.randint(1000, 9999)}"
    while db.query(Case).filter(Case.id == case_id).first() is not None:
        case_id = f"CF-2026-{random.randint(1000, 9999)}"

    seed = payload.seed if payload.seed is not None else random.randint(100000, 999999)
    initial_attrs = dict(DEFAULT_FACIAL_STATE)

    initial_chat = [
        {
            "role": "interviewer",
            "content": (
                f"Case {case_id} opened by {officer_name} ({badge}). "
                f"Take a deep breath, {payload.witness_name}. Describe the suspect's overall age, build, hair, and the facial feature that stood out most to you."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "target_regions": ["none"],
            "provider": "Forensic Protocol",
        }
    ]

    if payload.initial_description and payload.initial_description.strip():
        reply, updated_attrs, regions, provider, final_witness = await process_witness_statement(
            message=payload.initial_description.strip(),
            current_attributes=initial_attrs,
            chat_history=[],
            has_existing_sketch=False,
        )
        initial_attrs = updated_attrs
        initial_chat.append(
            {
                "role": "witness",
                "content": final_witness,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        initial_chat.append(
            {
                "role": "interviewer",
                "content": reply,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "target_regions": regions,
                "provider": provider,
            }
        )

    new_case = Case(
        id=case_id,
        title=payload.title,
        witness_name=payload.witness_name,
        lead_officer_badge=badge,
        lead_officer_name=officer_name,
        seed=seed,
        render_mode="sketch",
        lora_scale=settings.DEFAULT_LORA_SCALE,
        attributes_json=json.dumps(initial_attrs, ensure_ascii=False),
        geometry_json=json.dumps(DEFAULT_GEOMETRY_SLIDERS),
        chat_history_json=json.dumps(initial_chat, ensure_ascii=False),
    )
    db.add(new_case)
    db.commit()
    db.refresh(new_case)

    record_audit_event(
        db=db,
        case_id=new_case.id,
        officer_badge=badge,
        officer_name=officer_name,
        officer_role=officer_role,
        action="CASE_CREATED",
        metadata={
            "title": new_case.title,
            "witness_name": new_case.witness_name,
            "seed": new_case.seed,
            "initial_attributes": initial_attrs,
        },
        ip_address=ip_addr,
    )

    _execute_sketch_pipeline_for_case(
        db=db,
        case=new_case,
        target_regions=["full_face"],
        action_type="BASE_GENERATION",
        officer_badge=badge,
        officer_name=officer_name,
        officer_role=officer_role,
        ip_addr=ip_addr,
    )

    return serialize_case(new_case)


@app.get("/api/cases/{case_id}", response_model=CaseDetailResponse)
def get_case_detail(
    case_id: str,
    request: Request,
    log_access: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> CaseDetailResponse:
    """
    Fetches a Case File and automatically records `CASE_ACCESSED` in the tamper-evident
    SHA-256 audit log table (Workflow 4).
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")

    if log_access:
        badge, officer_name, officer_role, ip_addr = extract_officer_context(request)
        record_audit_event(
            db=db,
            case_id=case.id,
            officer_badge=badge,
            officer_name=officer_name,
            officer_role=officer_role,
            action="CASE_ACCESSED",
            metadata={
                "active_version_count": len(case.versions),
                "render_mode": case.render_mode,
                "seed": case.seed,
            },
            ip_address=ip_addr,
        )

    return serialize_case(case)


@app.post("/api/cases/{case_id}/chat", response_model=InterviewTurnResponse)
async def interview_witness_turn(
    case_id: str,
    payload: ChatMessageRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> InterviewTurnResponse:
    """
    Workflow 1 + Workflow 2:
    1. Sends witness statement to Llama 3.3 70B (`llama-3.3-70b-versatile` via Groq or local Ollama fallback).
    2. Mutates structured JSON facial attributes state and classifies `target_regions`.
    3. Automatically runs either full-face SDXL Lightning synthesis or localized MediaPipe 468-landmark
       feathered mask SDXL Inpainting so unselected facial features stay 100% identical.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")

    badge, officer_name, officer_role, ip_addr = extract_officer_context(request)
    prev_attributes = dict(case.attributes)
    history = list(case.chat_history)

    reply, updated_attributes, target_regions, provider, final_witness = await process_witness_statement(
        message=payload.message,
        current_attributes=prev_attributes,
        chat_history=history,
        has_existing_sketch=bool(case.current_photo_url),
        forced_target_region=payload.forced_target_region,
        language=payload.language,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    history.append(
        {
            "role": "witness",
            "content": final_witness,
            "timestamp": now_iso,
            "forced_target_region": payload.forced_target_region,
        }
    )
    history.append(
        {
            "role": "interviewer",
            "content": reply,
            "timestamp": now_iso,
            "target_regions": target_regions,
            "provider": provider,
        }
    )

    case.attributes = updated_attributes
    case.chat_history = history
    db.commit()
    db.refresh(case)

    generated_ver: Optional[SketchVersion] = None
    if payload.auto_generate and "none" not in target_regions:
        action_label = "BASE_GENERATION" if "full_face" in target_regions else "FEATURE_INPAINT"
        generated_ver = _execute_sketch_pipeline_for_case(
            db=db,
            case=case,
            target_regions=target_regions,
            action_type=action_label,
            officer_badge=badge,
            officer_name=officer_name,
            officer_role=officer_role,
            ip_addr=ip_addr,
        )

    return InterviewTurnResponse(
        interviewer_reply=reply,
        updated_attributes=updated_attributes,
        target_regions=target_regions,
        llm_provider=provider,
        case=serialize_case(case),
        generated_version=serialize_version(generated_ver) if generated_ver else None,
    )


@app.post("/api/cases/{case_id}/generate", response_model=CaseDetailResponse)
def manual_generate_or_inpaint(
    case_id: str,
    payload: GenerateSketchRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> CaseDetailResponse:
    """
    Allows direct manual generation or localized MediaPipe + custom brush mask inpainting.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")

    badge, officer_name, officer_role, ip_addr = extract_officer_context(request)

    if payload.seed is not None:
        case.seed = payload.seed
    if payload.lora_scale is not None:
        case.lora_scale = payload.lora_scale
    if payload.attributes_override:
        merged = dict(case.attributes)
        merged.update(payload.attributes_override)
        case.attributes = merged
    db.commit()

    action_label = "BASE_GENERATION" if "full_face" in payload.target_regions else "FEATURE_INPAINT"
    _execute_sketch_pipeline_for_case(
        db=db,
        case=case,
        target_regions=payload.target_regions,
        action_type=action_label,
        officer_badge=badge,
        officer_name=officer_name,
        officer_role=officer_role,
        ip_addr=ip_addr,
        custom_mask_base64=payload.custom_mask_base64,
    )
    return serialize_case(case)


@app.post("/api/cases/{case_id}/geometry", response_model=CaseDetailResponse)
def apply_geometry_adjustments(
    case_id: str,
    payload: GeometryAdjustRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> CaseDetailResponse:
    """
    Workflow 2 Interactive Geometry Sliders (`jaw_width`, `eye_spacing`, `nose_width`, `mouth_width`)
    using OpenCV local affine warping followed by a low-strength (0.45) SDXL Inpainting pass.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")

    badge, officer_name, officer_role, ip_addr = extract_officer_context(request)
    sliders = {
        "jaw_width": payload.jaw_width,
        "eye_spacing": payload.eye_spacing,
        "nose_width": payload.nose_width,
        "mouth_width": payload.mouth_width,
    }
    case.geometry = sliders
    db.commit()

    photo_path = _url_to_local_path(case.current_photo_url)
    if photo_path is None or not photo_path.exists():
        _execute_sketch_pipeline_for_case(
            db=db,
            case=case,
            target_regions=["full_face"],
            action_type="BASE_GENERATION",
            officer_badge=badge,
            officer_name=officer_name,
            officer_role=officer_role,
            ip_addr=ip_addr,
        )
        photo_path = _url_to_local_path(case.current_photo_url)

    base_photo = Image.open(photo_path).convert("RGB")  # type: ignore[arg-type]
    warped_photo, modified_regions = mediapipe_masker.apply_geometry_sliders(base_photo, sliders)
    if not modified_regions:
        modified_regions = ["jawline"]

    _execute_sketch_pipeline_for_case(
        db=db,
        case=case,
        target_regions=modified_regions,
        action_type="GEOMETRY_WARP",
        officer_badge=badge,
        officer_name=officer_name,
        officer_role=officer_role,
        ip_addr=ip_addr,
        custom_mask_base64=payload.custom_mask_base64,
        init_override_pil=warped_photo,
        inpaint_strength=settings.SLIDER_INPAINT_STRENGTH if payload.refine_with_sdxl else 0.20,
    )
    return serialize_case(case)


@app.post("/api/cases/{case_id}/mode", response_model=CaseDetailResponse)
def toggle_render_mode(
    case_id: str,
    payload: ToggleModeRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> CaseDetailResponse:
    """
    Instantaneous toggle between Forensic Charcoal Sketch Mode and Photorealistic Mode,
    adjusting LoRA scale + OpenCV Dodge-and-Burn intensity and logging `MODE_TOGGLED`.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")

    badge, officer_name, officer_role, ip_addr = extract_officer_context(request)
    prev_mode = case.render_mode
    case.render_mode = payload.render_mode
    case.lora_scale = payload.lora_scale

    # Re-render the active sketch filter from the current photo immediately if intensity changed
    photo_path = _url_to_local_path(case.current_photo_url)
    sketch_path = _url_to_local_path(case.current_sketch_url)
    if photo_path and sketch_path and photo_path.exists():
        photo_pil = Image.open(photo_path).convert("RGB")
        updated_sketch = apply_forensic_pencil_sketch_filter(
            photo_pil,
            intensity=min(1.0, 0.55 + 0.40 * payload.lora_scale),
        )
        updated_sketch.save(str(sketch_path), format="PNG")

    db.commit()
    db.refresh(case)

    record_audit_event(
        db=db,
        case_id=case.id,
        officer_badge=badge,
        officer_name=officer_name,
        officer_role=officer_role,
        action="MODE_TOGGLED",
        metadata={
            "previous_mode": prev_mode,
            "new_mode": case.render_mode,
            "lora_scale": case.lora_scale,
        },
        ip_address=ip_addr,
    )
    return serialize_case(case)


@app.post("/api/cases/{case_id}/export")
def export_high_res_forensic_dossier(
    case_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Workflow 3: Real-ESRGAN x4plus High-Res Forensic Export
    1. Runs the active composite image through Real-ESRGAN x4plus RRDBNet on `mps` with `tile=512, tile_pad=10, half=True`.
    2. Records `HIGH_RES_EXPORTED` in the SHA-256 audit chain.
    3. Generates an Official Police Composite Dossier (PNG & PDF) embedding the upscaled 4K sketch,
       Case ID, Timestamp, Investigating Officer Badge, Structured Suspect Attributes, and the
       SHA-256 Chain-of-Custody Verification Hash at the bottom.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")

    badge, officer_name, officer_role, ip_addr = extract_officer_context(request)

    active_url = case.current_sketch_url if case.render_mode == "sketch" else case.current_photo_url
    source_path = _url_to_local_path(active_url)
    if source_path is None or not source_path.exists():
        raise HTTPException(status_code=400, detail="No composite image generated yet for this case.")

    source_pil = Image.open(source_path).convert("RGB")
    upscaled_4k_pil = esrgan_upscaler.upscale_4x(source_pil)

    export_tag = f"{case.id}_4K_DOSSIER_{uuid.uuid4().hex[:6]}"
    upscaled_raw_rel = f"exports/{export_tag}_4096px.png"
    dossier_png_rel = f"exports/{export_tag}_dossier.png"
    dossier_pdf_rel = f"exports/{export_tag}_dossier.pdf"

    upscaled_raw_path = settings.OUTPUT_DIR / upscaled_raw_rel
    dossier_png_path = settings.OUTPUT_DIR / dossier_png_rel
    dossier_pdf_path = settings.OUTPUT_DIR / dossier_pdf_rel

    upscaled_4k_pil.save(str(upscaled_raw_path), format="PNG")

    # Log HIGH_RES_EXPORTED in the cryptographic audit trail first so its current_hash is printed on the dossier
    audit_entry = record_audit_event(
        db=db,
        case_id=case.id,
        officer_badge=badge,
        officer_name=officer_name,
        officer_role=officer_role,
        action="HIGH_RES_EXPORTED",
        metadata={
            "resolution": f"{upscaled_4k_pil.width}x{upscaled_4k_pil.height}",
            "upscaler": "Real-ESRGAN x4plus RRDBNet (MPS tile=512, half=True)",
            "render_mode": case.render_mode,
            "seed": case.seed,
            "dossier_png": f"/outputs/{dossier_png_rel}",
            "dossier_pdf": f"/outputs/{dossier_pdf_rel}",
        },
        ip_address=ip_addr,
    )

    esrgan_upscaler.build_forensic_composite_dossier(
        upscaled_sketch=upscaled_4k_pil,
        case_id=case.id,
        case_title=case.title,
        witness_name=case.witness_name,
        officer_badge=badge,
        officer_name=officer_name,
        officer_role=officer_role,
        seed=case.seed,
        attributes=case.attributes,
        chain_of_custody_hash=audit_entry.current_hash,
        output_png_path=dossier_png_path,
        output_pdf_path=dossier_pdf_path,
    )

    case.high_res_export_url = f"/outputs/{dossier_png_rel}"
    db.commit()
    db.refresh(case)
    flush_mps_memory()

    return {
        "case_id": case.id,
        "resolution": f"{upscaled_4k_pil.width}x{upscaled_4k_pil.height}",
        "upscaled_image_url": f"/outputs/{upscaled_raw_rel}",
        "dossier_png_url": f"/outputs/{dossier_png_rel}",
        "dossier_pdf_url": f"/outputs/{dossier_pdf_rel}",
        "chain_of_custody_hash": audit_entry.current_hash,
        "timestamp_utc": audit_entry.timestamp_utc,
    }


@app.get("/api/cases/{case_id}/export/download")
def download_dossier_file(
    case_id: str,
    format: str = Query(default="pdf", pattern="^(png|pdf)$"),
    db: Session = Depends(get_db),
):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case or not case.high_res_export_url:
        raise HTTPException(status_code=404, detail="High-res forensic dossier has not been exported yet.")

    png_path = _url_to_local_path(case.high_res_export_url)
    if not png_path or not png_path.exists():
        raise HTTPException(status_code=404, detail="Exported dossier file missing on disk.")

    if format == "pdf":
        pdf_path = png_path.with_suffix(".pdf")
        if pdf_path.exists():
            return FileResponse(
                str(pdf_path),
                media_type="application/pdf",
                filename=f"{case.id}_Forensic_Composite_Dossier.pdf",
            )

    return FileResponse(
        str(png_path),
        media_type="image/png",
        filename=f"{case.id}_Forensic_Composite_Dossier.png",
    )


@app.get("/api/cases/{case_id}/audit", response_model=List[AuditLogResponse])
def list_case_audit_logs(case_id: str, db: Session = Depends(get_db)) -> List[AuditLogResponse]:
    return get_case_audit_logs(db, case_id)


@app.get("/api/cases/{case_id}/audit/verify", response_model=AuditVerificationResponse)
def verify_audit_chain_endpoint(case_id: str, db: Session = Depends(get_db)) -> AuditVerificationResponse:
    """
    Workflow 4: Recomputes every SHA-256 link from the genesis record and returns verification status.
    """
    return verify_case_audit_chain(db, case_id)


# Serve production React build (`frontend/dist`) directly when deployed on Hugging Face Spaces or single-port Docker
FRONTEND_DIST_DIR = (Path(__file__).resolve().parent.parent / "frontend" / "dist").resolve()
if FRONTEND_DIST_DIR.exists() and (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_frontend(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("outputs/"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST_DIR)):
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

