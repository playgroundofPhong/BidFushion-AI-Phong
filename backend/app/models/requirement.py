import enum
import uuid

from sqlalchemy import Enum, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class RequirementType(str, enum.Enum):
    MANDATORY = "mandatory"
    SCORED = "scored"
    PREFERENCE = "preference"


class ExtractedRequirement(TimestampMixin, Base):
    __tablename__ = "extracted_requirements"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id"), nullable=False
    )
    req_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    canonical_key: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    section: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    requirement_type: Mapped[RequirementType] = mapped_column(
        Enum(RequirementType, native_enum=False), default=RequirementType.MANDATORY, nullable=False
    )
    max_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_page: Mapped[int | None] = mapped_column(nullable=True)
    source_document: Mapped[str | None] = mapped_column(String(500), nullable=True)

    tender: Mapped["Tender"] = relationship("Tender", back_populates="requirements")
    evidence_matches: Mapped[list["EvidenceMatch"]] = relationship(
        "EvidenceMatch", back_populates="requirement"
    )
