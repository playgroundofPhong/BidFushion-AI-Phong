import logging
import threading
import uuid

from fastapi import APIRouter, Query

from app.core.exceptions import ForbiddenException, NotFoundException
from app.dal.capability_event_dal import CapabilityEventDAL
from app.dal.capability_dal import (
    CertificationDAL,
    ContractDAL,
    EquipmentDAL,
    FinancialDAL,
    PartnerDAL,
    PersonnelDAL,
)
from app.dal.company_dal import CompanyDAL
from app.dependencies import CurrentUser, DBSession
from app.schemas.company import (
    CapabilityEventResponse,
    CertificationResponse,
    CompanyCapabilityResponse,
    CompanyCreate,
    CompanyResponse,
    ContractResponse,
    EquipmentResponse,
    FinancialResponse,
    PartnerResponse,
    PersonnelResponse,
)

router = APIRouter()


def _check_company_access(company_id: uuid.UUID, current_user: CurrentUser) -> None:
    if current_user.company_id and current_user.company_id != company_id:
        raise ForbiddenException("Bạn không có quyền truy cập hồ sơ công ty khác")


@router.get("", response_model=list[CompanyResponse])
async def list_companies(session: DBSession, current_user: CurrentUser) -> list[CompanyResponse]:
    dal = CompanyDAL(session)
    if current_user.company_id:
        company = await dal.get_by_id(current_user.company_id)
        return [CompanyResponse.model_validate(company)] if company else []
    companies = await dal.get_all()
    return [CompanyResponse.model_validate(c) for c in companies]


@router.get("/{company_id}", response_model=CompanyResponse)
async def get_company(
    company_id: uuid.UUID, session: DBSession, current_user: CurrentUser
) -> CompanyResponse:
    _check_company_access(company_id, current_user)
    dal = CompanyDAL(session)
    company = await dal.get_by_id(company_id)
    if not company:
        raise NotFoundException("Công ty không tồn tại")
    return CompanyResponse.model_validate(company)


@router.post("", response_model=CompanyResponse, status_code=201)
async def create_company(
    data: CompanyCreate, session: DBSession, current_user: CurrentUser
) -> CompanyResponse:
    dal = CompanyDAL(session)
    company = await dal.create(**data.model_dump(exclude_none=True))
    await session.commit()
    return CompanyResponse.model_validate(company)


@router.get("/{company_id}/capabilities", response_model=CompanyCapabilityResponse)
async def get_company_capabilities(
    company_id: uuid.UUID, session: DBSession, current_user: CurrentUser
) -> CompanyCapabilityResponse:
    _check_company_access(company_id, current_user)
    company_dal = CompanyDAL(session)
    company = await company_dal.get_by_id(company_id)
    if not company:
        raise NotFoundException("Công ty không tồn tại")

    contracts = await ContractDAL(session).get_by_company(company_id)
    personnel = await PersonnelDAL(session).get_by_company(company_id)
    financials = await FinancialDAL(session).get_by_company(company_id)
    certifications = await CertificationDAL(session).get_by_company(company_id)
    partners = await PartnerDAL(session).get_by_company(company_id)
    equipment = await EquipmentDAL(session).get_by_company(company_id)

    return CompanyCapabilityResponse(
        company=CompanyResponse.model_validate(company),
        contracts=[ContractResponse.model_validate(c) for c in contracts],
        personnel=[PersonnelResponse.model_validate(p) for p in personnel],
        financials=[FinancialResponse.model_validate(f) for f in financials],
        certifications=[CertificationResponse.model_validate(c) for c in certifications],
        partners=[PartnerResponse.model_validate(p) for p in partners],
        equipment=[EquipmentResponse.model_validate(e) for e in equipment],
    )


@router.get("/{company_id}/capability-events", response_model=list[CapabilityEventResponse])
async def list_capability_events(
    company_id: uuid.UUID,
    session: DBSession,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> list[CapabilityEventResponse]:
    """Lịch sử thay đổi HSNL của công ty."""
    _check_company_access(company_id, current_user)
    dal = CapabilityEventDAL(session)
    events = await dal.get_by_company(
        company_id, offset=(page - 1) * page_size, limit=page_size,
    )
    return [CapabilityEventResponse.model_validate(e) for e in events]


@router.get("/{company_id}/capability-events/count")
async def count_capability_events(
    company_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
) -> dict:
    _check_company_access(company_id, current_user)
    dal = CapabilityEventDAL(session)
    count = await dal.count_by_company(company_id)
    return {"company_id": str(company_id), "total_events": count}


@router.post("/{company_id}/reevaluate-all")
async def reevaluate_all_tenders(
    company_id: uuid.UUID,
    session: DBSession,
    current_user: CurrentUser,
    include_passed: bool = Query(False),
) -> dict:
    """Quét lại tất cả gói thầu ANALYZED của công ty với bằng chứng hiện tại (tự re-index Qdrant)."""
    _check_company_access(company_id, current_user)
    logger = logging.getLogger(__name__)

    company_dal = CompanyDAL(session)
    company = await company_dal.get_by_id(company_id)
    if not company:
        raise NotFoundException("Công ty không tồn tại")

    # Create a capability event for this manual scan
    event_dal = CapabilityEventDAL(session)
    event = await event_dal.create(
        company_id=company_id,
        event_type="manual_reevaluation",
        category="all",
        description="Quét lại toàn bộ gói thầu đã phân tích",
        source="manual_trigger",
    )
    await session.commit()

    def _run():
        try:
            from app.agents.shared.reevaluate import run_cascade_reevaluation
            run_cascade_reevaluation(str(company_id), str(event.id), include_passed=include_passed)
        except Exception as e:
            logger.error(f"[reevaluate_all] Failed: {e}", exc_info=True)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    return {
        "message": "Đang quét lại tất cả gói thầu",
        "company_id": str(company_id),
        "event_id": str(event.id),
        "status": "reevaluating",
    }
