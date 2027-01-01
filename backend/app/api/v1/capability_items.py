"""
Thêm / sửa / xoá từng mục trong hồ sơ năng lực (HSNL).
GET một mục dùng để điền đủ các trường vào form sửa.
"""
import uuid
from datetime import date

from fastapi import APIRouter
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel, Field, ValidationError
from app.core.exceptions import BadRequestException, NotFoundException
from app.dal.company_dal import CompanyDAL
from app.dal.capability_dal import (
    CertificationDAL,
    ContractDAL,
    EquipmentDAL,
    FinancialDAL,
    PartnerDAL,
    PersonnelDAL,
)
from app.dependencies import CurrentUser, DBSession
from app.schemas.company import CompanyCreate, CompanyResponse

router = APIRouter()


class ContractInput(BaseModel):
    contract_name: str = Field(min_length=1, max_length=500)
    contract_number: str | None = None
    client_name: str | None = None
    contract_value: int | None = Field(None, ge=0)
    signed_date: date | None = None
    completion_date: date | None = None
    status: str | None = None
    scope: str | None = None
    acceptance_note: str | None = None
    relevant_keywords: list[str] | None = None


class PersonnelInput(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    position: str | None = None
    years_experience: int | None = Field(None, ge=0)
    education: str | None = None
    certifications: list[str] | None = None
    availability: str | None = None
    description: str | None = None


class FinancialInput(BaseModel):
    year: int = Field(ge=1900, le=2100)
    revenue: int | None = None
    profit: int | None = None
    equity: int | None = None
    total_assets: int | None = None
    credit_line: int | None = None
    audited: bool | None = False
    auditor: str | None = None


class CertificationInput(BaseModel):
    cert_name: str = Field(min_length=1, max_length=500)
    issuer: str | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    status: str | None = None
    scope: str | None = None
    description: str | None = None


class PartnerInput(BaseModel):
    partner_name: str = Field(min_length=1, max_length=255)
    partnership_type: str | None = None
    cooperation_since: str | None = None
    capability: str | None = None
    cooperation_history: str | None = None
    description: str | None = None


class EquipmentInput(BaseModel):
    equipment_name: str = Field(min_length=1, max_length=500)
    quantity: int | None = Field(None, ge=0)
    status_label: str | None = None
    description: str | None = None


# kind → (DAL, schema nhập)
KINDS = {
    "contracts": (ContractDAL, ContractInput),
    "personnel": (PersonnelDAL, PersonnelInput),
    "financials": (FinancialDAL, FinancialInput),
    "certifications": (CertificationDAL, CertificationInput),
    "partners": (PartnerDAL, PartnerInput),
    "equipment": (EquipmentDAL, EquipmentInput),
}


def _kind(kind: str, company_id: uuid.UUID, current_user) -> tuple:
    if kind not in KINDS:
        raise NotFoundException("Loại mục không tồn tại")
    if current_user.company_id and current_user.company_id != company_id:
        raise BadRequestException("Bạn không có quyền với hồ sơ năng lực này")
    return KINDS[kind]


def _to_dict(item) -> dict:
    data = {}
    for column in item.__table__.columns:
        value = getattr(item, column.name)
        if isinstance(value, uuid.UUID):
            value = str(value)
        elif hasattr(value, "isoformat"):
            value = value.isoformat()
        data[column.name] = value
    return data


def _parse(schema: type[BaseModel], payload: dict) -> dict:
    try:
        return schema.model_validate(payload).model_dump()
    except ValidationError as e:
        fields = ", ".join(str(err["loc"][0]) for err in e.errors())
        raise BadRequestException(f"Dữ liệu không hợp lệ: {fields}") from e


async def _get_item(dal, company_id: uuid.UUID, item_id: uuid.UUID):
    item = await dal.get_by_id(item_id)
    if not item or item.company_id != company_id:
        raise NotFoundException("Mục không tồn tại")
    return item


@router.get("/{company_id}/items/{kind}/{item_id}")
async def get_item(
    company_id: uuid.UUID, kind: str, item_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
) -> dict:
    dal_cls = _kind(kind, company_id, current_user)[0]
    return _to_dict(await _get_item(dal_cls(session), company_id, item_id))


@router.post("/{company_id}/items/{kind}", status_code=201)
async def create_item(
    company_id: uuid.UUID, kind: str, payload: dict, session: DBSession, current_user: CurrentUser,
) -> dict:
    dal_cls, schema = _kind(kind, company_id, current_user)
    item = await dal_cls(session).create(company_id=company_id, **_parse(schema, payload))
    data = _to_dict(item)
    await session.commit()
    return data


@router.put("/{company_id}/items/{kind}/{item_id}")
async def update_item(
    company_id: uuid.UUID, kind: str, item_id: uuid.UUID, payload: dict,
    session: DBSession, current_user: CurrentUser,
) -> dict:
    dal_cls, schema = _kind(kind, company_id, current_user)
    dal = dal_cls(session)
    await _get_item(dal, company_id, item_id)
    data = _to_dict(await dal.update(item_id, **_parse(schema, payload)))
    await session.commit()
    return data


@router.delete("/{company_id}/items/{kind}/{item_id}", status_code=204)
async def delete_item(
    company_id: uuid.UUID, kind: str, item_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
) -> None:
    dal = _kind(kind, company_id, current_user)[0](session)
    await _get_item(dal, company_id, item_id)
    await dal.delete(item_id)
    await session.commit()


@router.put("/{company_id}", response_model=CompanyResponse)
async def update_company(
    company_id: uuid.UUID, payload: CompanyCreate, session: DBSession, current_user: CurrentUser,
) -> CompanyResponse:
    if current_user.company_id and current_user.company_id != company_id:
        raise BadRequestException("Bạn không có quyền sửa doanh nghiệp này")
    try:
        company = await CompanyDAL(session).update(company_id, **payload.model_dump())
        if not company:
            raise NotFoundException("Công ty không tồn tại")
        await session.commit()
    except IntegrityError as e:
        raise BadRequestException("Mã số thuế đã thuộc doanh nghiệp khác") from e
    return CompanyResponse.model_validate(company)
