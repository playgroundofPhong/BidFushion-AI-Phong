import uuid
from datetime import date, datetime

from pydantic import BaseModel


class CompanyCreate(BaseModel):
    name: str
    short_name: str | None = None
    tax_code: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    representative: str | None = None
    representative_title: str | None = None
    established_date: date | None = None
    charter_capital: int | None = None
    industry: list[str] | None = None
    parent_company: str | None = None
    description: str | None = None


class CompanyResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    short_name: str | None
    tax_code: str | None
    address: str | None
    phone: str | None
    email: str | None
    website: str | None
    representative: str | None
    representative_title: str | None
    established_date: date | None
    charter_capital: int | None
    industry: list[str] | None
    parent_company: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime


class ContractResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    contract_name: str
    contract_number: str | None
    client_name: str | None
    contract_value: int | None
    scope: str | None
    signed_date: date | None
    completion_date: date | None
    status: str | None
    relevant_keywords: list[str] | None


class PersonnelResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    full_name: str
    position: str | None
    certifications: list[str] | None
    cert_expiry: dict | None
    years_experience: int | None
    education: str | None
    availability: str | None


class FinancialResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    year: int
    revenue: int | None
    profit: int | None
    equity: int | None
    total_assets: int | None
    credit_line: int | None = None
    audited: bool | None
    auditor: str | None


class CertificationResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    cert_name: str
    issuer: str | None
    issue_date: date | None
    expiry_date: date | None
    scope: str | None
    status: str | None


class PartnerResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    partner_name: str
    partnership_type: str | None
    capability: str | None
    cooperation_since: str | None
    cooperation_history: str | None


class EquipmentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    equipment_name: str
    quantity: int | None
    status_label: str | None
    description: str | None


class CapabilityEventResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    company_id: uuid.UUID
    event_type: str
    category: str | None
    description: str
    source: str
    source_tender_id: uuid.UUID | None
    source_activity_id: uuid.UUID | None
    evidence_summary: dict | None
    reevaluation_result: dict | None
    created_at: datetime


class CompanyCapabilityResponse(BaseModel):
    company: CompanyResponse
    contracts: list[ContractResponse]
    personnel: list[PersonnelResponse]
    financials: list[FinancialResponse]
    certifications: list[CertificationResponse]
    partners: list[PartnerResponse]
    equipment: list[EquipmentResponse]
