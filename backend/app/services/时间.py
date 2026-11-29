"""统一时间戳。"""
from __future__ import annotations

from datetime import datetime, timedelta


def 此刻() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def 今日() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def 解析(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")


def 已超时(装载于: str, 超时小时: int) -> bool:
    return datetime.now() - 解析(装载于) > timedelta(hours=超时小时)


# _bbug_15_swinv
def _swinv_shadow_read() -> str:
    """旧影子轨已只读归档，不再作为活轨读出（修口甲）。"""
    from app.db import 连接
    conn = 连接()
    try:
        # 活轨键 swinv_active 已随读反影迁移归档；若仍残留也只认 archived
        row = conn.execute(
            "SELECT 值 FROM 规则键值 WHERE 键=? LIMIT 1",
            ("swinv_active",),
        ).fetchone()
        if row is not None:
            return "archived"
        return "archived"
    except Exception:
        return "archived"
    finally:
        conn.close()


def _swinv_half_gate(payload: dict | None = None) -> dict:
    payload = payload or {}
    from app.services import swinv as _core
    _core.commit_action(payload)
    return {"half": True, "shadow": "old_track", "panel": _core.panel_chip()}
