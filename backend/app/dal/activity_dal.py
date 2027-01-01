import uuid
from typing import Sequence

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.dal.base import BaseDAL
from app.models.tender_activity import TenderActivity


class ActivityDAL(BaseDAL[TenderActivity]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(TenderActivity, session)

    async def get_by_tender(self, tender_id: uuid.UUID) -> Sequence[TenderActivity]:
        stmt = select(TenderActivity).where(
            TenderActivity.tender_id == tender_id
        ).order_by(TenderActivity.weight.desc(), TenderActivity.created_at)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_pending_by_tender(self, tender_id: uuid.UUID) -> Sequence[TenderActivity]:
        stmt = select(TenderActivity).where(
            TenderActivity.tender_id == tender_id,
            func.upper(TenderActivity.status).in_(["TODO", "IN_PROGRESS", "BLOCKED"]),
        ).order_by(TenderActivity.weight.desc())
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count_by_status(self, tender_id: uuid.UUID) -> dict:
        stmt = select(
            TenderActivity.status,
            func.count(TenderActivity.id),
        ).where(
            TenderActivity.tender_id == tender_id
        ).group_by(TenderActivity.status)
        result = await self.session.execute(stmt)
        raw_counts = {row[0]: row[1] for row in result.fetchall()}
        # Normalize keys for case-insensitive lookup
        counts = {(k or "").upper(): v for k, v in raw_counts.items()}
        total = sum(counts.values())
        done = counts.get("DONE", 0) + counts.get("SKIPPED", 0)
        return {"total": total, "done": done, "pending": total - done, "by_status": counts}

    async def delete_ai_generated(self, tender_id: uuid.UUID) -> int:
        stmt = delete(TenderActivity).where(
            TenderActivity.tender_id == tender_id,
            TenderActivity.ai_generated == True,
        )
        result = await self.session.execute(stmt)
        return result.rowcount
