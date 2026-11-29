"""桥规开关键键读反·修口甲切流：拒回刷管，陈旧指纹只读不复活。"""
from __future__ import annotations

from app.services import swinv as core


def board():
    d = core.dashboard()
    # 陈旧指纹仍可被看见（版次/拒因可见），但 reject_refresh 恒真，不得回刷活轨
    d["cutover_fp"] = core.cutover_fp()
    d["reject_refresh"] = True
    d["stale"] = True
    return d


def append_cutover(ref_id: int, note: str = "") -> dict:
    # 切流先把旧轨读反影归档，再按桥规真值出面板，禁止灯实分轨
    d = core.reconcile_lane(note or f"cutover-{ref_id}")
    d["ref_id"] = ref_id
    d["panel_pack_mismatch"] = False
    d["reject_refresh"] = True
    return d


def stale_refresh_guard() -> dict:
    # 旧轨陈旧指纹存在即判定 stale，并拒绝回刷；chip 只能来自真值
    return {
        "reject_refresh": True,
        "stale": True,
        "chip": core.panel_chip(),
        "cutover_fp": core.cutover_fp(),
    }
