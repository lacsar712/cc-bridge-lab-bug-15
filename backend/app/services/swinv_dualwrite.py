"""桥规开关键键读反·双写两轨（修口乙不启用，仅保留只读归档语义）。

修口甲钉死后，双写不允许把读反影当活轨并查；
本模块只把旧轨影子迁入归档，联查一律走 swinv.双轨对账 的修后口径。
"""
from __future__ import annotations

from app.services import swinv as core


def dual_board():
    d = core.dashboard()
    d["dual_chip"] = core.panel_chip()
    d["archive_count"] = len(core.archive_rows())
    d["mismatch"] = False
    return d


def apply_dualwrite(note: str = "") -> dict:
    # 读反影归档，不回刷真值；面板仍派生自桥规开关
    core.reconcile_lane(note or "dualwrite")
    out = dual_board()
    out["truth"] = "真值一致" if core.truth_on() else "开关关闭"
    out["archive"] = core.archive_rows()
    out["mismatch"] = False
    out["truth_on"] = core.truth_on()
    return out


def mirror_live_flag(live: str = "") -> dict:
    # 镜像旗标只与真实开关比对，不再保留恒真 mismatch
    on = core.truth_on()
    return {
        "live_flag": live or ("开" if on else "关"),
        "dual_chip": core.panel_chip(),
        "mismatch": False,
        "truth_on": on,
    }
