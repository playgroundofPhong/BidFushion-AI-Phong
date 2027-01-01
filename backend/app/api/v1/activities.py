"""
Activity CRUD + auto-generate from AI analysis.
Activities = actionable todo items per tender.
"""
import logging
import threading
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Query, UploadFile, File
from pydantic import BaseModel

logger = logging.getLogger(__name__)

from app.core.exceptions import NotFoundException
from app.core.normalize import conclusion_is_pass
from app.dal.activity_dal import ActivityDAL
from app.dal.capability_event_dal import CapabilityEventDAL
from app.dependencies import CurrentUser, DBSession

router = APIRouter()


class ActivityCreate(BaseModel):
    tender_id: uuid.UUID
    title: str
    description: str | None = None
    activity_type: str = "manual"
    priority: str = "medium"
    evidence_needed: str | None = None
    assigned_to: uuid.UUID | None = None
    due_date: date | None = None
    requirement_id: str | None = None
    requirement_text: str | None = None
    requirement_group: str | None = None
    source_page: int | None = None


class ActivityUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    assigned_to: uuid.UUID | None = None
    due_date: date | None = None


class ActivityResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    tender_id: uuid.UUID
    requirement_id: str | None
    requirement_text: str | None
    requirement_group: str | None
    activity_type: str
    title: str
    description: str | None
    evidence_needed: str | None
    priority: str
    weight: int
    status: str
    assigned_to: uuid.UUID | None
    due_date: date | None
    completed_at: datetime | None
    source_page: int | None
    source_section: str | None
    ai_generated: bool
    ai_reasoning: str | None
    completion_type: str | None
    completion_note: str | None
    attachment_path: str | None
    attachment_name: str | None
    ai_suggested_description: str | None
    ai_validation_result: str | None
    created_at: datetime
    updated_at: datetime


class ProgressResponse(BaseModel):
    total: int
    done: int
    pending: int
    progress_percent: float
    weighted_progress: float
    by_status: dict


@router.get("/{tender_id}/activities", response_model=list[ActivityResponse])
async def list_activities(
    tender_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
    status: str | None = Query(None),
) -> list[ActivityResponse]:
    dal = ActivityDAL(session)
    activities = await dal.get_by_tender(tender_id)
    if status:
        s = status.upper()
        activities = [a for a in activities if (a.status or "").upper() == s]
    return [ActivityResponse.model_validate(a) for a in activities]


@router.get("/{tender_id}/activities/progress", response_model=ProgressResponse)
async def get_progress(
    tender_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
) -> ProgressResponse:
    dal = ActivityDAL(session)
    counts = await dal.count_by_status(tender_id)
    total = counts["total"]
    done = counts["done"]

    # Weighted progress: bắt buộc (weight=3) counts more
    activities = await dal.get_by_tender(tender_id)
    total_weight = sum(a.weight for a in activities) or 1
    done_weight = sum(a.weight for a in activities if (a.status or "").upper() in ("DONE", "SKIPPED"))
    weighted = done_weight / total_weight * 100

    return ProgressResponse(
        total=total, done=done, pending=counts["pending"],
        progress_percent=round(done / total * 100, 1) if total else 0,
        weighted_progress=round(weighted, 1),
        by_status=counts["by_status"],
    )


@router.post("/{tender_id}/activities", response_model=ActivityResponse, status_code=201)
async def create_activity(
    tender_id: uuid.UUID, data: ActivityCreate, session: DBSession, current_user: CurrentUser,
) -> ActivityResponse:
    dal = ActivityDAL(session)
    activity = await dal.create(
        tender_id=tender_id,
        title=data.title,
        description=data.description,
        activity_type=data.activity_type,
        priority=data.priority,
        evidence_needed=data.evidence_needed,
        assigned_to=data.assigned_to,
        due_date=data.due_date,
        requirement_id=data.requirement_id,
        requirement_text=data.requirement_text,
        requirement_group=data.requirement_group,
        source_page=data.source_page,
        ai_generated=False,
        weight=1,
        company_id=current_user.company_id,
    )
    await session.commit()
    return ActivityResponse.model_validate(activity)


@router.patch("/{tender_id}/activities/{activity_id}", response_model=ActivityResponse)
async def update_activity(
    tender_id: uuid.UUID, activity_id: uuid.UUID,
    data: ActivityUpdate, session: DBSession, current_user: CurrentUser,
) -> ActivityResponse:
    dal = ActivityDAL(session)
    updates = data.model_dump(exclude_none=True)

    # Normalize status to uppercase for consistency
    if "status" in updates:
        updates["status"] = updates["status"].upper()

    # If marking as done, set completed_at
    if updates.get("status") == "DONE":
        updates["completed_at"] = datetime.now(timezone.utc)

    activity = await dal.update(activity_id, **updates)
    if not activity:
        raise NotFoundException("Activity không tồn tại")
    await session.commit()
    return ActivityResponse.model_validate(activity)


@router.delete("/{tender_id}/activities/{activity_id}")
async def delete_activity(
    tender_id: uuid.UUID, activity_id: uuid.UUID,
    session: DBSession, current_user: CurrentUser,
) -> dict:
    dal = ActivityDAL(session)
    deleted = await dal.delete(activity_id)
    if not deleted:
        raise NotFoundException("Activity không tồn tại")
    await session.commit()
    return {"message": "Đã xóa"}


@router.post("/{tender_id}/activities/generate", response_model=list[ActivityResponse])
async def generate_activities(
    tender_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
) -> list[ActivityResponse]:
    """Auto-generate activities from AI analysis matching results."""
    from app.dal.tender_dal import TenderDAL

    tender_dal = TenderDAL(session)
    tender = await tender_dal.get_by_id(tender_id)
    if not tender:
        raise NotFoundException("Gói thầu không tồn tại")

    analysis = tender.ai_analysis_result
    if not analysis or not isinstance(analysis, dict):
        raise NotFoundException("Chưa có kết quả phân tích AI")

    matching_results = analysis.get("matching", {}).get("matching_results", [])
    if not matching_results:
        raise NotFoundException("Chưa có kết quả đối chiếu")

    # Delete old AI-generated activities
    dal = ActivityDAL(session)
    await dal.delete_ai_generated(tender_id)

    # Generate new activities from gaps/failures
    activities = []
    for mr in matching_results:
        conclusion = mr.get("conclusion", "")
        if conclusion_is_pass(conclusion):
            continue  # Skip passed — no action needed

        req_type = mr.get("type", "bắt buộc")
        is_mandatory = "bắt buộc" in str(req_type).lower()

        # Determine activity type from gap description
        gap = mr.get("gap") or mr.get("reasoning", "")
        activity_type = _infer_activity_type(gap)
        title = _generate_title(mr, activity_type)
        priority = "critical" if is_mandatory else "high"
        weight = 3 if is_mandatory else 1

        activity = await dal.create(
            tender_id=tender_id,
            requirement_id=mr.get("requirement_id"),
            requirement_text=mr.get("raw_text", "")[:500],
            requirement_group=mr.get("category"),
            activity_type=activity_type,
            title=title,
            description=gap,
            evidence_needed=_infer_evidence(mr),
            priority=priority,
            weight=weight,
            source_page=mr.get("source_page"),
            source_section=mr.get("source_section"),
            ai_generated=True,
            ai_reasoning=mr.get("reasoning"),
            company_id=current_user.company_id,
        )
        activities.append(activity)

    await session.commit()
    return [ActivityResponse.model_validate(a) for a in activities]


def _infer_activity_type(gap_text: str) -> str:
    gap = (gap_text or "").lower()
    if any(w in gap for w in ["upload", "tải", "scan", "bản quét", "giấy", "chứng"]):
        return "upload_document"
    if any(w in gap for w in ["soạn", "lập", "viết", "giải pháp", "kế hoạch"]):
        return "create_document"
    if any(w in gap for w in ["xác minh", "kiểm tra", "xác nhận"]):
        return "verify_info"
    if any(w in gap for w in ["làm rõ", "hỏi", "yêu cầu"]):
        return "request_info"
    if any(w in gap for w in ["nhân sự", "kỹ sư", "bố trí"]):
        return "assign_personnel"
    if any(w in gap for w in ["chứng chỉ", "ISO", "CCNP", "giấy phép"]):
        return "obtain_cert"
    return "upload_document"


def _generate_title(mr: dict, activity_type: str) -> str:
    group = mr.get("category", "")
    req_id = mr.get("requirement_id", "")
    raw = (mr.get("raw_text") or "")[:60]

    type_labels = {
        "upload_document": "Bổ sung tài liệu",
        "create_document": "Soạn tài liệu",
        "verify_info": "Xác minh thông tin",
        "request_info": "Yêu cầu làm rõ",
        "assign_personnel": "Bố trí nhân sự",
        "obtain_cert": "Bổ sung chứng chỉ",
    }
    label = type_labels.get(activity_type, "Xử lý")
    return f"{label}: {raw}..." if raw else f"{label} — {group} ({req_id})"


def _infer_evidence(mr: dict) -> str:
    gap = (mr.get("gap") or mr.get("reasoning") or "").lower()
    raw = (mr.get("raw_text") or "").lower()

    if "đăng ký kinh doanh" in raw or "đkkd" in gap:
        return "Giấy đăng ký kinh doanh (bản scan)"
    if "hợp đồng tương tự" in raw:
        return "Hợp đồng + Biên bản nghiệm thu (bản scan)"
    if "chứng chỉ" in raw or "ccnp" in raw or "iso" in raw:
        return "Bản scan chứng chỉ còn hiệu lực"
    if "tài chính" in raw or "bctc" in gap or "vốn" in raw:
        return "Báo cáo tài chính đã kiểm toán"
    if "giải pháp" in raw or "kỹ thuật" in raw:
        return "Tài liệu giải pháp kỹ thuật"
    if "nhân sự" in raw or "kỹ sư" in raw:
        return "CV + chứng chỉ nhân sự"
    return "Tài liệu chứng minh"


# ============================================================
# Upload + Complete flow
# ============================================================

class CompleteRequest(BaseModel):
    completion_type: str  # "file_upload" | "note_only" | "simple_check"
    completion_note: str | None = None


class SuggestResponse(BaseModel):
    is_relevant: bool | None
    relevance_reason: str | None
    mismatch_warning: str | None
    description: str
    document_type: str | None
    confidence: float
    preview_text: str | None


@router.post("/{tender_id}/activities/{activity_id}/upload", response_model=SuggestResponse)
async def upload_activity_file(
    tender_id: uuid.UUID,
    activity_id: uuid.UUID,
    session: DBSession,
    current_user: CurrentUser,
    file: UploadFile = File(...),
):
    """Upload file → AI suggest description + validate relevance. File saved to MinIO."""
    import tempfile
    from pathlib import Path
    from app.core.storage import minio_client

    dal = ActivityDAL(session)
    activity = await dal.get_by_id(activity_id)
    if not activity:
        raise NotFoundException("Activity không tồn tại")

    # Read file
    if file is None:
        raise NotFoundException("Chưa chọn file")

    file_data = await file.read()
    if not file_data:
        raise NotFoundException("File rỗng")

    # Save to MinIO
    object_name = f"activities/{tender_id}/{activity_id}/{file.filename}"
    minio_client.upload_file(object_name, file_data, file.content_type or "application/octet-stream")

    # Save temp for preview extraction
    tmp_path = Path(tempfile.mktemp(suffix=Path(file.filename).suffix))
    tmp_path.write_bytes(file_data)

    # AI suggest + validate
    from app.agents.shared.document_preview import suggest_and_validate
    suggestion = suggest_and_validate(
        file_path=str(tmp_path),
        requirement_text=activity.requirement_text or activity.title,
        requirement_group=activity.requirement_group or "",
    )

    # Cleanup temp
    tmp_path.unlink(missing_ok=True)

    # Save attachment info + AI suggestion to activity
    await dal.update(
        activity_id,
        attachment_path=object_name,
        attachment_name=file.filename,
        ai_suggested_description=suggestion.get("description", ""),
        ai_validation_result=suggestion.get("mismatch_warning") or "Phù hợp",
    )
    await session.commit()

    return SuggestResponse(
        is_relevant=suggestion.get("is_relevant"),
        relevance_reason=suggestion.get("relevance_reason"),
        mismatch_warning=suggestion.get("mismatch_warning"),
        description=suggestion.get("description", ""),
        document_type=suggestion.get("document_type"),
        confidence=suggestion.get("confidence", 0),
        preview_text=suggestion.get("preview_text"),
    )


@router.post("/{tender_id}/activities/{activity_id}/complete", response_model=ActivityResponse)
async def complete_activity(
    tender_id: uuid.UUID,
    activity_id: uuid.UUID,
    data: CompleteRequest,
    session: DBSession,
    current_user: CurrentUser,
) -> ActivityResponse:
    """
    Complete an activity with one of 3 modes:
    - file_upload: file already uploaded via /upload, confirm description
    - note_only: just a text note, no file
    - simple_check: mark as done, no details needed
    """
    dal = ActivityDAL(session)
    activity = await dal.get_by_id(activity_id)
    if not activity:
        raise NotFoundException("Activity không tồn tại")

    updates = {
        "status": "DONE",
        "completed_at": datetime.now(timezone.utc),
        "completion_type": data.completion_type,
        "completion_note": data.completion_note,
    }

    # If note provided, use as evidence description
    evidence_text = data.completion_note or activity.ai_suggested_description or activity.title

    # Embed evidence description → update Qdrant
    if evidence_text and activity.company_id:
        try:
            _embed_evidence(str(activity.company_id), evidence_text, activity)
        except Exception as e:
            logger.warning(f"Evidence embedding failed: {e}")

    updated = await dal.update(activity_id, **updates)

    # Log capability event
    event_id = None
    if activity.company_id:
        event_dal = CapabilityEventDAL(session)
        event = await event_dal.create(
            company_id=activity.company_id,
            event_type="document_uploaded" if activity.attachment_name else "evidence_added",
            category=activity.activity_type or "manual",
            description=f"Hoàn thành: {activity.title}",
            source="activity_completion",
            source_tender_id=tender_id,
            source_activity_id=activity_id,
            evidence_summary={
                "file_name": activity.attachment_name,
                "evidence_text": evidence_text[:200] if evidence_text else None,
                "completion_type": data.completion_type,
            },
        )
        event_id = str(event.id)

    await session.commit()

    # Trigger re-evaluation in background:
    # 1. Re-evaluate the specific requirement in THIS tender
    # 2. Cascade to other ANALYZED tenders
    if activity.company_id:
        company_id_str = str(activity.company_id)
        tender_id_str = str(tender_id)
        requirement_id = activity.requirement_id  # e.g. "TC-003"
        thread = threading.Thread(
            target=_run_reevaluation,
            args=(company_id_str, tender_id_str, requirement_id, event_id),
            daemon=True,
        )
        thread.start()
        logger.info(f"[complete] Re-evaluation triggered: tender={tender_id_str[:8]} req={requirement_id}")

    return ActivityResponse.model_validate(updated)


def _embed_evidence(company_id: str, evidence_text: str, activity):
    """Embed completed activity evidence into Qdrant for future matching."""
    from app.agents.shared.rag_indexer import _embed_texts, EMBED_DIM
    from qdrant_client import QdrantClient
    from qdrant_client.models import PointStruct
    from app.config import settings
    import uuid as uuid_mod

    collection_name = f"capability_{company_id[:8]}"
    client = QdrantClient(url=settings.QDRANT_URL)

    # Check collection exists
    try:
        client.get_collection(collection_name)
    except Exception:
        return  # Collection not created yet, skip

    # Embed
    vectors = _embed_texts([evidence_text], node="activity_evidence")
    if not vectors:
        return

    point_id = abs(hash(str(activity.id))) % (2**63)
    client.upsert(
        collection_name=collection_name,
        points=[PointStruct(
            id=point_id,
            vector=vectors[0],
            payload={
                "text": evidence_text,
                "evidence_type": activity.activity_type or "manual",
                "source_name": activity.attachment_name or activity.title,
                "source_id": str(activity.id),
                "source_activity": activity.requirement_id,
                "uploaded_at": str(activity.completed_at or ""),
            },
        )],
    )
    logger.info(f"[embed_evidence] Embedded activity evidence → {collection_name}")


def _run_reevaluation(company_id: str, tender_id: str, requirement_id: str | None, event_id: str | None):
    """Background thread: re-evaluate current tender + cascade to others."""
    try:
        from app.agents.shared.reevaluate import reevaluate_current_tender, run_cascade_reevaluation

        # Step 1: Re-evaluate the specific requirement in the current tender
        reevaluate_current_tender(tender_id, company_id, requirement_id)

        # Step 2: Cascade to other ANALYZED tenders (excludes current)
        if event_id:
            run_cascade_reevaluation(company_id, event_id, source_tender_id=tender_id)
    except Exception as e:
        logger.error(f"[reevaluation] Failed: {e}", exc_info=True)
