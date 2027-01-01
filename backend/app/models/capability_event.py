import uuid

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class CapabilityEvent(TimestampMixin, Base):
    """Logs every change to company capabilities (HSNL).

    Used to:
    1. Show a changelog on the company page
    2. Trigger cascade re-evaluation of open tenders
    """

    __tablename__ = "capability_events"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False, index=True,
    )
    # What changed
    event_type: Mapped[str] = mapped_column(
        String(50), nullable=False,
    )  # document_uploaded, contract_added, cert_added, personnel_updated, etc.
    category: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
    )  # contract, personnel, financial, certification, equipment, partner
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # Where did this come from
    source: Mapped[str] = mapped_column(
        String(50), nullable=False, default="manual",
    )  # activity_completion, admin_import, manual_edit
    source_tender_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id"), nullable=True,
    )
    source_activity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tender_activities.id"), nullable=True,
    )

    # Extra details
    evidence_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # e.g. {"file_name": "...", "file_size": 123, "document_type": "certification", "preview_text": "..."}

    # Which tenders were re-evaluated as a result
    reevaluation_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # e.g. {"tenders_checked": 3, "requirements_updated": 2, "details": [...]}
