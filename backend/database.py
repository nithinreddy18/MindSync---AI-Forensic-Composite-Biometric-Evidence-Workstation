from datetime import datetime, timezone
import json
from typing import Any, Dict, List
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

DEFAULT_FACIAL_STATE: Dict[str, str] = {
    "age": "mid 30s",
    "gender": "male",
    "ethnicity": "unspecified",
    "face_shape_and_jawline": "oval face, medium jawline, proportionate chin",
    "eyes": "medium almond eyes, natural eyebrows, neutral gaze",
    "nose": "straight nasal bridge, medium width nostrils",
    "mouth_and_lips": "medium lips, neutral expression",
    "hair_and_facial_hair": "short dark hair, clean-shaven",
    "distinguishing_marks": "none reported",
}

DEFAULT_GEOMETRY_SLIDERS: Dict[str, float] = {
    "jaw_width": 0.0,
    "eye_spacing": 0.0,
    "nose_width": 0.0,
    "mouth_width": 0.0,
}


class Case(Base):
    __tablename__ = "cases"

    id = Column(String(64), primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    witness_name = Column(String(128), nullable=False, default="Anonymous Witness #1")
    lead_officer_badge = Column(String(64), nullable=False)
    lead_officer_name = Column(String(128), nullable=False)
    seed = Column(Integer, nullable=False, default=421337)
    render_mode = Column(String(32), nullable=False, default="sketch")  # "sketch" | "photo"
    lora_scale = Column(Float, nullable=False, default=0.75)

    attributes_json = Column(Text, nullable=False, default=lambda: json.dumps(DEFAULT_FACIAL_STATE))
    geometry_json = Column(Text, nullable=False, default=lambda: json.dumps(DEFAULT_GEOMETRY_SLIDERS))
    chat_history_json = Column(Text, nullable=False, default="[]")

    current_sketch_url = Column(String(512), nullable=True)
    current_photo_url = Column(String(512), nullable=True)
    current_mask_url = Column(String(512), nullable=True)
    high_res_export_url = Column(String(512), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    versions = relationship("SketchVersion", back_populates="case", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="case", cascade="all, delete-orphan")

    @property
    def attributes(self) -> Dict[str, str]:
        try:
            return json.loads(self.attributes_json)
        except Exception:
            return dict(DEFAULT_FACIAL_STATE)

    @attributes.setter
    def attributes(self, value: Dict[str, str]) -> None:
        self.attributes_json = json.dumps(value, ensure_ascii=False)

    @property
    def geometry(self) -> Dict[str, float]:
        try:
            return json.loads(self.geometry_json)
        except Exception:
            return dict(DEFAULT_GEOMETRY_SLIDERS)

    @geometry.setter
    def geometry(self, value: Dict[str, float]) -> None:
        self.geometry_json = json.dumps(value, ensure_ascii=False)

    @property
    def chat_history(self) -> List[Dict[str, Any]]:
        try:
            return json.loads(self.chat_history_json)
        except Exception:
            return []

    @chat_history.setter
    def chat_history(self, value: List[Dict[str, Any]]) -> None:
        self.chat_history_json = json.dumps(value, ensure_ascii=False)


class SketchVersion(Base):
    __tablename__ = "sketch_versions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    case_id = Column(String(64), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False)
    action_type = Column(String(64), nullable=False)  # "BASE_GENERATION", "FEATURE_INPAINT", "GEOMETRY_WARP"
    target_regions_json = Column(Text, nullable=False, default='["full_face"]')
    prompt_used = Column(Text, nullable=False, default="")
    attributes_snapshot_json = Column(Text, nullable=False, default="{}")
    sketch_url = Column(String(512), nullable=False)
    photo_url = Column(String(512), nullable=False)
    mask_url = Column(String(512), nullable=True)
    seed = Column(Integer, nullable=False)
    inference_ms = Column(Integer, nullable=False, default=0)
    officer_badge = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    case = relationship("Case", back_populates="versions")

    @property
    def target_regions(self) -> List[str]:
        try:
            return json.loads(self.target_regions_json)
        except Exception:
            return ["full_face"]

    @property
    def attributes_snapshot(self) -> Dict[str, str]:
        try:
            return json.loads(self.attributes_snapshot_json)
        except Exception:
            return {}


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    case_id = Column(String(64), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    officer_badge = Column(String(64), nullable=False)
    officer_name = Column(String(128), nullable=False)
    officer_role = Column(String(128), nullable=False)
    action = Column(String(64), nullable=False)
    ip_address = Column(String(64), nullable=False, default="127.0.0.1")
    metadata_json = Column(Text, nullable=False, default="{}")
    timestamp_utc = Column(String(64), nullable=False)
    previous_hash = Column(String(64), nullable=False)
    current_hash = Column(String(64), nullable=False, index=True)

    case = relationship("Case", back_populates="audit_logs")


def init_db() -> None:
    from sqlalchemy import inspect

    Base.metadata.create_all(bind=engine)
    try:
        inspector = inspect(engine)
        required_case_cols = {c.name for c in Case.__table__.columns}
        existing_case_cols = {c["name"] for c in inspector.get_columns("cases")}
        if not required_case_cols.issubset(existing_case_cols):
            Base.metadata.drop_all(bind=engine)
            Base.metadata.create_all(bind=engine)
    except Exception:
        Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

