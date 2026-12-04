import asyncio

from app.services.pricing import prepayment_minor


class FakeSession:
    async def scalars(self, _):
        return type("Result", (), {"all": lambda self: []})()


def test_prepaid_bands_are_deterministic():
    async def run():
        assert await prepayment_minor(FakeSession(), 50000) == 15000
        assert await prepayment_minor(FakeSession(), 60000) == 30000
        assert await prepayment_minor(FakeSession(), 120000) == 50000
    asyncio.run(run())
