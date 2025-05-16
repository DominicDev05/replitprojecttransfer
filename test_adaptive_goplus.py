import asyncio
from adaptive_goplus_client import AdaptiveGoPlusClient

async def test():
    client = AdaptiveGoPlusClient()
    await client.ensure_session()
    print('Session created successfully:', client.session is not None)
    await client.close()
    print('Session closed successfully')

if __name__ == "__main__":
    asyncio.run(test())