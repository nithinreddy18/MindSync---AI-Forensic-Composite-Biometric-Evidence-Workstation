from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from database import AuditLog
from schemas import AuditLogResponse, AuditVerificationResponse

GENESIS_PREVIOUS_HASH = "0" * 64


def compute_audit_hash(
    case_id: str,
    officer_badge: str,
    action: str,
    metadata_json: str,
    timestamp_utc: str,
    previous_hash: str,
) -> str:
    """
    Computes the strict cryptographic SHA-256 chain link:
    sha256(f"{case_id}|{officer_badge}|{action}|{metadata_json}|{timestamp_utc}|{previous_hash}")
    """
    payload = f"{case_id}|{officer_badge}|{action}|{metadata_json}|{timestamp_utc}|{previous_hash}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def record_audit_event(
    db: Session,
    case_id: str,
    officer_badge: str,
    officer_name: str,
    officer_role: str,
    action: str,
    metadata: Optional[Dict[str, Any]] = None,
    ip_address: str = "127.0.0.1",
) -> AuditLog:
    """
    Appends an immutable tamper-evident audit entry linked to the most recent hash for the case.
    """
    last_entry: Optional[AuditLog] = (
        db.query(AuditLog)
        .filter(AuditLog.case_id == case_id)
        .order_by(AuditLog.id.desc())
        .first()
    )
    previous_hash = last_entry.current_hash if last_entry else GENESIS_PREVIOUS_HASH

    timestamp_utc = datetime.now(timezone.utc).isoformat()
    metadata_dict = metadata or {}
    metadata_json = json.dumps(metadata_dict, sort_keys=True, ensure_ascii=False)

    current_hash = compute_audit_hash(
        case_id=case_id,
        officer_badge=officer_badge,
        action=action,
        metadata_json=metadata_json,
        timestamp_utc=timestamp_utc,
        previous_hash=previous_hash,
    )

    entry = AuditLog(
        case_id=case_id,
        officer_badge=officer_badge,
        officer_name=officer_name,
        officer_role=officer_role,
        action=action,
        ip_address=ip_address,
        metadata_json=metadata_json,
        timestamp_utc=timestamp_utc,
        previous_hash=previous_hash,
        current_hash=current_hash,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def get_case_audit_logs(db: Session, case_id: str) -> List[AuditLogResponse]:
    entries = (
        db.query(AuditLog)
        .filter(AuditLog.case_id == case_id)
        .order_by(AuditLog.id.desc())
        .all()
    )
    result: List[AuditLogResponse] = []
    for e in entries:
        try:
            meta = json.loads(e.metadata_json)
        except Exception:
            meta = {}
        result.append(
            AuditLogResponse(
                id=e.id,
                case_id=e.case_id,
                officer_badge=e.officer_badge,
                officer_name=e.officer_name,
                officer_role=e.officer_role,
                action=e.action,
                ip_address=e.ip_address,
                metadata=meta,
                timestamp_utc=e.timestamp_utc,
                previous_hash=e.previous_hash,
                current_hash=e.current_hash,
            )
        )
    return result


def verify_case_audit_chain(db: Session, case_id: str) -> AuditVerificationResponse:
    """
    Recomputes every SHA-256 link from the genesis record forward and verifies both
    previous_hash linkage and payload hash integrity.
    """
    entries = (
        db.query(AuditLog)
        .filter(AuditLog.case_id == case_id)
        .order_by(AuditLog.id.asc())
        .all()
    )
    now_utc = datetime.now(timezone.utc).isoformat()

    if not entries:
        return AuditVerificationResponse(
            case_id=case_id,
            verified=True,
            total_records=0,
            genesis_hash=GENESIS_PREVIOUS_HASH,
            head_hash=GENESIS_PREVIOUS_HASH,
            tampered_record_id=None,
            details="No audit records found for case; chain initialized cleanly.",
            checked_at_utc=now_utc,
        )

    expected_prev = GENESIS_PREVIOUS_HASH
    for idx, entry in enumerate(entries):
        if entry.previous_hash != expected_prev:
            return AuditVerificationResponse(
                case_id=case_id,
                verified=False,
                total_records=len(entries),
                genesis_hash=entries[0].current_hash,
                head_hash=entries[-1].current_hash,
                tampered_record_id=entry.id,
                details=(
                    f"Broken chain link at record #{entry.id} (index {idx}): "
                    f"expected previous_hash={expected_prev[:12]}..., got {entry.previous_hash[:12]}..."
                ),
                checked_at_utc=now_utc,
            )

        recomputed = compute_audit_hash(
            case_id=entry.case_id,
            officer_badge=entry.officer_badge,
            action=entry.action,
            metadata_json=entry.metadata_json,
            timestamp_utc=entry.timestamp_utc,
            previous_hash=entry.previous_hash,
        )
        if recomputed != entry.current_hash:
            return AuditVerificationResponse(
                case_id=case_id,
                verified=False,
                total_records=len(entries),
                genesis_hash=entries[0].current_hash,
                head_hash=entries[-1].current_hash,
                tampered_record_id=entry.id,
                details=(
                    f"Cryptographic hash mismatch at record #{entry.id} (action={entry.action}): "
                    f"expected {recomputed[:12]}..., stored {entry.current_hash[:12]}..."
                ),
                checked_at_utc=now_utc,
            )

        expected_prev = entry.current_hash

    return AuditVerificationResponse(
        case_id=case_id,
        verified=True,
        total_records=len(entries),
        genesis_hash=entries[0].current_hash,
        head_hash=entries[-1].current_hash,
        tampered_record_id=None,
        details=f"All {len(entries)} cryptographic chain-of-custody records verified from genesis to head.",
        checked_at_utc=now_utc,
    )

