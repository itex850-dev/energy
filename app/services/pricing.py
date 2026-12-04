from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Setting


async def settings_map(session: AsyncSession) -> dict[str, int]:
    rows = (await session.scalars(select(Setting))).all()
    return {row.key: int(row.value) for row in rows}


async def prepayment_minor(session: AsyncSession, total_minor: int) -> int:
    values = await settings_map(session)
    if total_minor < 10000:
        return 0
    if total_minor < 60000:
        return values.get("prepay_100_to_600_minor", 15000)
    if total_minor < 120000:
        return values.get("prepay_600_to_1200_minor", 30000)
    return values.get("prepay_1200_plus_minor", 50000)


def uah(minor: int) -> str:
    return f"{minor / 100:.2f} ₴"
