import os
from contextlib import asynccontextmanager
from psycopg_pool import AsyncConnectionPool


def get_dsn(env_var: str) -> str:
    dsn = os.environ.get(env_var, "").strip()
    if not dsn:
        raise RuntimeError(f"Missing required environment variable: {env_var}")
    return dsn


@asynccontextmanager
async def create_db_pools():
    ro_pool = AsyncConnectionPool(conninfo=get_dsn("RO_DSN"), open=False, min_size=1, max_size=5)
    rw_pool = AsyncConnectionPool(conninfo=get_dsn("RW_DSN"), open=False, min_size=1, max_size=5)
    await ro_pool.open()
    await rw_pool.open()
    try:
        yield {"ro": ro_pool, "rw": rw_pool}
    finally:
        await rw_pool.close()
        await ro_pool.close()