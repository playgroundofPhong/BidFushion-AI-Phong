import enum
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class TenderStatus(str, enum.Enum):
    DRAFT = "draft"
    OPEN = "open"
    ANALYZING = "analyzing"
    ANALYZED = "analyzed"
    MATCHING = "matching"
    MATCHED = "matched"
    BID = "bid"
    NO_BID = "no_bid"
    PREPARING = "preparing"
    SUBMITTED = "submitted"
    WON = "won"
    LOST = "lost"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class Tender(TimestampMixin, Base):
    __tablename__ = "tenders"

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tender_code: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    estimated_value: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[TenderStatus] = mapped_column(
        Enum(TenderStatus, native_enum=False), default=TenderStatus.DRAFT, nullable=False
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    # New fields
    procuring_entity: Mapped[str | None] = mapped_column(String(500), nullable=True)
    procuring_entity_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    procurement_method: Mapped[str | None] = mapped_column(String(100), nullable=True)
    selection_procedure: Mapped[str | None] = mapped_column(String(100), nullable=True)
    evaluation_method: Mapped[str | None] = mapped_column(String(100), nullable=True)
    funding_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    publish_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submission_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    bid_opening_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    validity_period_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    contract_duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bid_security_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    technical_weight: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_weight: Mapped[int | None] = mapped_column(Integer, nullable=True)
    minimum_technical_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    warranty_period: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    raw_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ai_analysis_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    win_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    win_probability_basis: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Bid decision fields
    decision: Mapped[str | None] = mapped_column(String(50), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    decision_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    competitiveness: Mapped[str | None] = mapped_column(String(50), nullable=True)
    expected_profit: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    estimated_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Tender filtering fields
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    suitability: Mapped[str | None] = mapped_column(String(50), nullable=True)
    suitability_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_tracked: Mapped[bool | None] = mapped_column(Boolean, default=False, nullable=True)
    is_fixed: Mapped[bool | None] = mapped_column(Boolean, default=False, nullable=True)

    company: Mapped["Company"] = relationship("Company", back_populates="tenders")
    documents: Mapped[list["TenderDocument"]] = relationship("TenderDocument", back_populates="tender")
    requirements: Mapped[list["ExtractedRequirement"]] = relationship(
        "ExtractedRequirement", back_populates="tender"
    )


class TenderDocument(TimestampMixin, Base):
    __tablename__ = "tender_documents"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    tender: Mapped["Tender"] = relationship("Tender", back_populates="documents")
