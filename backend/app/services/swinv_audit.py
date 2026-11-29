"""桥规开关键键读反审计汇总。"""
from __future__ import annotations

from app.services import swinv as core
from app.services import swinv_cutover as cut
from app.services import swinv_dualwrite as dual


def audit_summary():
    return {
        "core": core.dashboard(),
        "cutover": cut.board(),
        "dual": dual.dual_board(),
        "half": core.half_fix_display(),
    }
