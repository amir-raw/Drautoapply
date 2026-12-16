"""
WebSocket Route — Live Log Streaming
=====================================
Streams AutomationLog entries in real-time to the frontend as the agent runs.
Clients connect to /ws/logs/{application_id} and receive JSON log objects.
"""

import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models import AutomationLog
import json

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/logs/{application_id}")
async def ws_log_stream(websocket: WebSocket, application_id: int, db: Session = Depends(get_db)):
    """
    WebSocket endpoint for real-time automation log streaming.
    Sends existing logs on connect, then polls for new entries every 0.5s.
    """
    await websocket.accept()

    last_log_id = 0

    def _serialize_log(log: AutomationLog) -> str:
        return json.dumps({
            "id": log.id,
            "step": log.step_name,
            "status": log.status,
            "message": log.log_message,
            "created_at": log.created_at.isoformat() if log.created_at else None,
            "recovery_level": log.recovery_level_used,
        })

    # Send existing logs immediately on connect
    existing = db.query(AutomationLog).filter(
        AutomationLog.application_id == application_id
    ).order_by(AutomationLog.id).all()

    for log in existing:
        await websocket.send_text(_serialize_log(log))
        last_log_id = log.id

    try:
        while True:
            # End read snapshot so newly committed logs from other sessions are visible
            db.expire_all()
            db.rollback()
            new_logs = db.query(AutomationLog).filter(
                AutomationLog.application_id == application_id,
                AutomationLog.id > last_log_id
            ).order_by(AutomationLog.id).all()

            for log in new_logs:
                await websocket.send_text(_serialize_log(log))
                last_log_id = log.id

            await asyncio.sleep(0.5)

    except (WebSocketDisconnect, Exception):
        pass
