import asyncio

from .db import init_db
from .bot import run_polling


async def main():
    await init_db()
    await run_polling()


if __name__ == "__main__":
    asyncio.run(main())
