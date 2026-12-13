from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class FacialAttributes(BaseModel):
    age: str = Field(default="late 30s")
    gender: str = Field(default="male")
    ethnicity: str = Field(default="Middle Eastern")
    face_shape_and_jawline: str = Field(default="gaunt face, sharp angular jawline, prominent chin")
    eyes: str = Field(default="deep-set dark brown eyes, heavy furrowed eyebrows, intense gaze")
    nose: str = Field(default="aquiline nose, slightly hooked bridge")
    mouth_and_lips: str = Field(default="thin lips, downturned corners")
    hair_and_facial_hair: str = Field(default="receding dark wavy hair, thick 5 o'clock shadow")
    distinguishing_marks: str = Field(default="faint horizontal scar across left cheek")


class GeometrySliders(BaseModel):
    jaw_width: float = Field(default=0.0, ge=-1.0, le=1.0)
    eye_spacing: float = Field(default=0.0, ge=-1.0, le=1.0)
    nose_width: float = Field(default=0.0, ge=-1.0, le=1.0)
    mouth_width: float = Field(default=0.0, ge=-1.0, le=1.0)


class CreateCaseRequest(BaseModel):
    title: str = Field(default="Case #2026-8841: Armed Robbery Suspect")
    witness_name: str = Field(default="Witness A. Verma")
    seed: Optional[int] = Field(default=None)
    initial_description: Optional[str] = Field(default=None)


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1)
    forced_target_region: Optional[str] = Field(default=None)
    auto_generate: bool = Field(default=True)
    language: str = Field(default="en")


class AuthLoginRequest(BaseModel):
    badge: str = Field(..., min_length=2)
    pin: str = Field(..., min_length=4)


class AuthUserResponse(BaseModel):
    badge: str
    name: str
    role: str
    clearance: str
    permissions: List[str]
    token: str


class OfficerCreateRequest(BaseModel):
    badge: str = Field(..., min_length=3, max_length=32, pattern=r"^[A-Za-z0-9-]+$")
    pin: str = Field(..., min_length=4, max_length=12)
    name: str = Field(..., min_length=2, max_length=128)
    role: str = Field(..., min_length=2, max_length=128)
    clearance: str = Field(default="LEVEL-2 FIELD", max_length=64)
    permissions: List[str] = Field(default_factory=list)


class OfficerPublicResponse(BaseModel):
    badge: str
    name: str
    role: str
    clearance: str
    permissions: List[str]
    builtin: bool = False


class GenerateSketchRequest(BaseModel):
    target_regions: List[str] = Field(default_factory=lambda: ["full_face"])
    custom_mask_base64: Optional[str] = Field(default=None)
    lora_scale: Optional[float] = Field(default=None)
    seed: Optional[int] = Field(default=None)
    attributes_override: Optional[Dict[str, str]] = Field(default=None)


class GeometryAdjustRequest(BaseModel):
    jaw_width: float = Field(default=0.0, ge=-1.0, le=1.0)
    eye_spacing: float = Field(default=0.0, ge=-1.0, le=1.0)
    nose_width: float = Field(default=0.0, ge=-1.0, le=1.0)
    mouth_width: float = Field(default=0.0, ge=-1.0, le=1.0)
    custom_mask_base64: Optional[str] = Field(default=None)
    refine_with_sdxl: bool = Field(default=True)


class ToggleModeRequest(BaseModel):
    render_mode: Literal["sketch", "photo"]
    lora_scale: float = Field(default=0.75, ge=0.0, le=1.5)


class SketchVersionResponse(BaseModel):
    id: int
    case_id: str
    version_number: int
    action_type: str
    target_regions: List[str]
    prompt_used: str
    attributes_snapshot: Dict[str, str]
    sketch_url: str
    photo_url: str
    mask_url: Optional[str] = None
    seed: int
    inference_ms: int
    officer_badge: str
    created_at: datetime


class AuditLogResponse(BaseModel):
    id: int
    case_id: str
    officer_badge: str
    officer_name: str
    officer_role: str
    action: str
    ip_address: str
    metadata: Dict[str, Any]
    timestamp_utc: str
    previous_hash: str
    current_hash: str


class AuditVerificationResponse(BaseModel):
    case_id: str
    verified: bool
    total_records: int
    genesis_hash: str
    head_hash: str
    tampered_record_id: Optional[int] = None
    details: str
    checked_at_utc: str


class CaseDetailResponse(BaseModel):
    id: str
    title: str
    witness_name: str
    lead_officer_badge: str
    lead_officer_name: str
    seed: int
    render_mode: str
    lora_scale: float
    attributes: Dict[str, str]
    geometry: Dict[str, float]
    chat_history: List[Dict[str, Any]]
    current_sketch_url: Optional[str] = None
    current_photo_url: Optional[str] = None
    current_mask_url: Optional[str] = None
    high_res_export_url: Optional[str] = None
    versions: List[SketchVersionResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class InterviewTurnResponse(BaseModel):
    interviewer_reply: str
    updated_attributes: Dict[str, str]
    target_regions: List[str]
    llm_provider: str
    case: CaseDetailResponse
    generated_version: Optional[SketchVersionResponse] = None

