import json
from typing import Any
from psycopg_pool import AsyncConnectionPool
from soc_mcp.schemas import AuditEntry, WriteMeta


async def query_audit_logs_impl(
    pool: AsyncConnectionPool,
    incident_id: str,
    limit: int = 50,
) -> list[AuditEntry]:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, incident_id, actor, action, reason, details, created_at
                FROM audit_logs
                WHERE incident_id = %s
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (incident_id, limit),
            )
            rows = await cur.fetchall()
            return [
                AuditEntry(
                    id=r[0],
                    incident_id=r[1],
                    actor=r[2],
                    action=r[3],
                    reason=r[4],
                    details=r[5] if isinstance(r[5], dict) else {},
                    created_at=r[6].isoformat(),
                )
                for r in rows
            ]


async def append_audit_entry_impl(
    pool: AsyncConnectionPool,
    action: str,
    meta: WriteMeta,
    details: dict[str, Any] | None = None,
) -> AuditEntry:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO audit_logs (incident_id, actor, action, reason, details)
                VALUES (%s, %s, %s, %s, %s::jsonb)
                RETURNING id, incident_id, actor, action, reason, details, created_at
                """,
                (
                    meta.incident_id,
                    meta.actor,
                    action,
                    meta.reason,
                    json.dumps(details or {}),
                ),
            )
            row = await cur.fetchone()
            return AuditEntry(
                id=row[0],
                incident_id=row[1],
                actor=row[2],
                action=row[3],
                reason=row[4],
                details=row[5] if isinstance(row[5], dict) else {},
                created_at=row[6].isoformat(),
            )