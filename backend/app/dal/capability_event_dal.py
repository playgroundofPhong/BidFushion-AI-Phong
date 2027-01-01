import uuid
from typing import Sequence

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.dal.base import BaseDAL
from app.models.capability_event import CapabilityEvent


class CapabilityEventDAL(BaseDAL[CapabilityEvent]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(CapabilityEvent, session)

    async def get_by_company(
        self, company_id: uuid.UUID, *, offset: int = 0, limit: int = 50,
    ) -> Sequence[CapabilityEvent]:
        stmt = (
            select(CapabilityEvent)
            .where(CapabilityEvent.company_id == company_id)
            .order_by(CapabilityEvent.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count_by_company(self, company_id: uuid.UUID) -> int:
        stmt = (
            select(func.count(CapabilityEvent.id))
            .where(CapabilityEvent.company_id == company_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def get_by_tender(
        self, tender_id: uuid.UUID, *, limit: int = 20,
    ) -> Sequence[CapabilityEvent]:
        """Events that triggered re-evaluation for a specific tender."""
        stmt = (
            select(CapabilityEvent)
            .where(CapabilityEvent.source_tender_id == tender_id)
            .order_by(CapabilityEvent.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
