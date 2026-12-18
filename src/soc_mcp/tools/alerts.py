import json
from psycopg_pool import AsyncConnectionPool
from soc_mcp.schemas import AlertRecord, AlertStatus, Severity, WriteMeta

ALLOWED_TRANSITIONS: dict[AlertStatus, set[AlertStatus]] = {
    AlertStatus.open: {AlertStatus.triaging, AlertStatus.contained, AlertStatus.false_positive},
    AlertStatus.triaging: {AlertStatus.contained, AlertStatus.resolved, AlertStatus.false_positive},
    AlertStatus.contained: {AlertStatus.resolved, AlertStatus.triaging},
    AlertStatus.resolved: {AlertStatus.triaging},
    AlertStatus.false_positive: {AlertStatus.open},
}


async def list_alerts_impl(
    pool: AsyncConnectionPool,
    severity: Severity,
    limit: int = 25,
) -> list[AlertRecord]:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, device_id, severity, status, title, created_at, updated_at
                FROM alerts
                WHERE severity = %s
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (severity.value, limit),
            )
            rows = await cur.fetchall()
            return [
                AlertRecord(
                    id=r[0],
                    device_id=r[1],
                    severity=r[2],
                    status=r[3],
                    title=r[4],
                    created_at=r[5].isoformat(),
                    updated_at=r[6].isoformat(),
                )
                for r in rows
            ]


async def update_alert_status_impl(
    pool: AsyncConnectionPool,
    alert_id: str,
    new_status: AlertStatus,
    meta: WriteMeta,
) -> AlertRecord:
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT id, device_id, severity, status, title, created_at, updated_at
                    FROM alerts
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (alert_id,),
                )
                row = await cur.fetchone()
                if row is None:
                    raise ValueError(f"Alert not found: {alert_id}")

                current_status = AlertStatus(row[3])
                if new_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
                    raise ValueError(
                        f"Invalid alert status transition: {current_status.value} -> {new_status.value}"
                    )

                await cur.execute(
                    """
                    UPDATE alerts
                    SET status = %s, updated_at = NOW()
                    WHERE id = %s
                    RETURNING id, device_id, severity, status, title, created_at, updated_at
                    """,
                    (new_status.value, alert_id),
                )
                updated = await cur.fetchone()

                details = json.dumps(
                    {
                        "alert_id": alert_id,
                        "from_status": current_status.value,
                        "to_status": new_status.value,
                    }
                )
                await cur.execute(
                    """
                    INSERT INTO audit_logs (incident_id, actor, action, reason, details)
                    VALUES (%s, %s, %s, %s, %s::jsonb)
                    """,
                    (meta.incident_id, meta.actor, "update_alert_status", meta.reason, details),
                )

                return AlertRecord(
                    id=updated[0],
                    device_id=updated[1],
                    severity=updated[2],
                    status=updated[3],
                    title=updated[4],
                    created_at=updated[5].isoformat(),
                    updated_at=updated[6].isoformat(),
                )