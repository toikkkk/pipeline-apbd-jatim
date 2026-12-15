"""Notifikasi kegagalan: log + JSONL + (opsional) webhook. Dipakai pipeline lokal dan Airflow."""

import json
import logging
import os
import urllib.request
from datetime import datetime, timezone

from src.config import LOG_DIR

log = logging.getLogger("pipeline.alert")


def notify_failure(task: str, error: BaseException | str, run_id: str = "-", extra: dict | None = None) -> dict:
    alert = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "level": "ERROR",
        "task": task,
        "run_id": run_id,
        "error_type": type(error).__name__ if isinstance(error, BaseException) else "Error",
        "message": str(error),
        **(extra or {}),
    }
    log.error("ALERT task=%s run=%s %s: %s", task, run_id, alert["error_type"], alert["message"])
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_DIR / "alerts.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(alert, ensure_ascii=False) + "\n")
    url = os.getenv("ALERT_WEBHOOK_URL")
    if url:  # Slack/Discord/n8n-compatible; kegagalan kirim tidak boleh menutupi error asli
        try:
            body = json.dumps({"text": f"[Pipeline APBD] {task} GAGAL: {alert['message']}"}).encode()
            urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=5)
        except Exception as exc:  # noqa: BLE001
            log.warning("webhook gagal terkirim: %s", exc)
    return alert


def airflow_failure_callback(context: dict) -> None:
    ti = context["task_instance"]
    notify_failure(
        ti.task_id,
        context.get("exception") or "unknown",
        run_id=str(context.get("run_id", "-")),
        extra={"dag_id": ti.dag_id, "try_number": ti.try_number},
    )
