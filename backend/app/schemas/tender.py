import uuid
from datetime import datetime

from pydantic import BaseModel


class TenderCreate(BaseModel):
    title: str
    description: str | None = None
    tender_code: str | None = None
    estimated_value: int | None = None
    procuring_entity: str | None = None
    procuring_entity_address: str | None = None
    procurement_method: str | None = None
    selection_procedure: str | None = None
    evaluation_method: str | None = None
    funding_source: str | None = None
    publish_date: datetime | None = None
    submission_deadline: datetime | None = None
    contract_duration_days: int | None = None
    bid_security_amount: int | None = None
    technical_weight: int | None = None
    price_weight: int | None = None
    minimum_technical_score: int | None = None
    warranty_period: str | None = None


class TenderResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    title: str
    description: str | None
    tender_code: str | None
    estimated_value: int | None
    procuring_entity: str | None
    procuring_entity_address: str | None = None
    procurement_method: str | None
    selection_procedure: str | None = None
    evaluation_method: str | None
    funding_source: str | None
    publish_date: datetime | None
    submission_deadline: datetime | None
    validity_period_days: int | None = None
    contract_duration_days: int | None
    bid_security_amount: int | None
    technical_weight: int | None
    price_weight: int | None
    minimum_technical_score: int | None
    warranty_period: str | None
    status: str
    win_probability: float | None
    win_probability_basis: str | None
    decision: str | None
    decision_reason: str | None
    company_id: uuid.UUID
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class TenderListResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    title: str
    tender_code: str | None
    estimated_value: int | None
    procuring_entity: str | None
    submission_deadline: datetime | None
    status: str
    win_probability: float | None
    created_at: datetime


class TenderUpdate(BaseModel):
    title: str | None = None
    tender_code: str | None = None
    estimated_value: int | None = None
    procuring_entity: str | None = None
    submission_deadline: datetime | None = None
    procurement_method: str | None = None
    funding_source: str | None = None
    bid_security_amount: int | None = None
    contract_duration_days: int | None = None
    technical_weight: int | None = None
    price_weight: int | None = None


class TenderStatusUpdate(BaseModel):
    status: str


class TenderDeactivate(BaseModel):
    reason: str
