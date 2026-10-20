import asyncio

import uvicorn

# ruff: disable[F401]
from app import get_app

# ruff: enable[F401]


async def main():
    print("[*] Starting API...")
    config = uvicorn.Config("main:get_app", log_level="info", factory=True)
    server = uvicorn.Server(config)
    await server.serve()
    print("[*] Shuting down API...")

if __name__ == "__main__":
    asyncio.run(main())
