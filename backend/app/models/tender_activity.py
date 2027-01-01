"""Activities generated from AI analysis gaps — actionable todo items per tender."""
import enum
import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class ActivityStatus(str, enum.Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    BLOCKED = "blocked"
    SKIPPED = "skipped"


class ActivityPriority(str, enum.Enum):
    CRITICAL = "critical"  # Tiêu chí bắt buộc — fail = loại hồ sơ
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ActivityType(str, enum.Enum):
    UPLOAD_DOCUMENT = "upload_document"    # Upload tài liệu thiếu
    CREATE_DOCUMENT = "create_document"    # Soạn tài liệu mới (giải pháp KT, bảng giá...)
    VERIFY_INFO = "verify_info"           # Xác minh thông tin đã có
    REQUEST_INFO = "request_info"         # Yêu cầu bên mời thầu làm rõ
    ASSIGN_PERSONNEL = "assign_personnel" # Bố trí nhân sự
    OBTAIN_CERT = "obtain_cert"           # Xin/gia hạn chứng chỉ
    MANUAL = "manual"                     # User tự tạo


class TenderActivity(TimestampMixin, Base):
    __tablename__ = "tender_activities"

    tender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenders.id"), nullable=False, index=True
    )
    requirement_id: Mapped[str | None] = mapped_column(String(50), nullable=True)  # TC-001
    requirement_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirement_group: Mapped[str | None] = mapped_column(String(100), nullable=True)  # Tư cách, Năng lực...

    activity_type: Mapped[str] = mapped_column(
        Enum(ActivityType, native_enum=False), default=ActivityType.UPLOAD_DOCUMENT, nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_needed: Mapped[str | None] = mapped_column(String(500), nullable=True)  # Loại tài liệu cần

    priority: Mapped[str] = mapped_column(
        Enum(ActivityPriority, native_enum=False), default=ActivityPriority.MEDIUM, nullable=False
    )
    weight: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 3=bắt buộc, 1=chấm điểm

    status: Mapped[str] = mapped_column(
        Enum(ActivityStatus, native_enum=False), default=ActivityStatus.TODO, nullable=False
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_section: Mapped[str | None] = mapped_column(String(100), nullable=True)

    ai_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Completion
    completion_type: Mapped[str | None] = mapped_column(String(50), nullable=True)  # file_upload | note_only | simple_check
    completion_note: Mapped[str | None] = mapped_column(Text, nullable=True)  # Evidence statement / mô tả kết quả
    attachment_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # MinIO path
    attachment_name: Mapped[str | None] = mapped_column(String(500), nullable=True)  # Original filename
    ai_suggested_description: Mapped[str | None] = mapped_column(Text, nullable=True)  # AI suggest khi upload
    ai_validation_result: Mapped[str | None] = mapped_column(Text, nullable=True)  # Match/mismatch warning

    company_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=True
    )
