from psycopg_pool import AsyncConnectionPool
from soc_mcp.schemas import DevicePosture


async def get_device_posture_impl(pool: AsyncConnectionPool, device_id: str) -> DevicePosture:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, hostname, ip_address::text, os_family, isolation_status, last_seen
                FROM devices
                WHERE id = %s
                """,
                (device_id,),
            )
            row = await cur.fetchone()
            if row is None:
                raise ValueError(f"Device not found: {device_id}")
            return DevicePosture(
                id=row[0],
                hostname=row[1],
                ip_address=row[2],
                os_family=row[3],
                isolation_status=row[4],
                last_seen=row[5].isoformat(),
            )


async def search_devices_by_ip_impl(pool: AsyncConnectionPool, ip_address: str) -> list[DevicePosture]:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, hostname, ip_address::text, os_family, isolation_status, last_seen
                FROM devices
                WHERE ip_address = %s::inet
                """,
                (ip_address,),
            )
            rows = await cur.fetchall()
            return [
                DevicePosture(
                    id=r[0],
                    hostname=r[1],
                    ip_address=r[2],
                    os_family=r[3],
                    isolation_status=r[4],
                    last_seen=r[5].isoformat(),
                )
                for r in rows
            ]