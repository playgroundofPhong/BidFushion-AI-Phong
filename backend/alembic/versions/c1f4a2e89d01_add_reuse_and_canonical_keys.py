"""add_reuse_and_canonical_keys

Revision ID: c1f4a2e89d01
Revises: b0d0df6a6329
Create Date: 2026-12-31 22:30:00.000000

Adds reusable scan indexing fields:
- extracted_requirements.req_code (e.g. TC-001)
- extracted_requirements.canonical_key (standardized cross-tender key, indexed)
- tender_documents.file_hash (SHA-256 hex digest for PDF cache reuse, indexed)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c1f4a2e89d01"
down_revision: Union[str, Sequence[str], None] = "b0d0df6a6329"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("extracted_requirements", sa.Column("req_code", sa.String(length=40), nullable=True))
    op.add_column("extracted_requirements", sa.Column("canonical_key", sa.String(length=80), nullable=True))
    op.create_index(
        op.f("ix_extracted_requirements_canonical_key"),
        "extracted_requirements",
        ["canonical_key"],
        unique=False,
    )
    op.add_column("tender_documents", sa.Column("file_hash", sa.String(length=64), nullable=True))
    op.create_index(
        op.f("ix_tender_documents_file_hash"),
        "tender_documents",
        ["file_hash"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_tender_documents_file_hash"), table_name="tender_documents")
    op.drop_column("tender_documents", "file_hash")
    op.drop_index(op.f("ix_extracted_requirements_canonical_key"), table_name="extracted_requirements")
    op.drop_column("extracted_requirements", "canonical_key")
    op.drop_column("extracted_requirements", "req_code")
