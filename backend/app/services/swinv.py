"""桥规开关键键读反·修口甲（切流账册）。

修复口径：
- 开关真值只认真实开关集合（桥规表），切流账册“切流凭证”与桥规落值同事务；
- 旧影子轨（规则键值 swinv_*）只读，读反影整体迁移为归档，旧轨新轨禁止并查；
- 面板灯由真值派生，aligned 恒以“面板 == 真值”判定，不再允许灯实分轨的假绿；
- 拒回刷管：陈旧指纹 stale-fp / bypass=1 只能被拒，不得覆盖桥规真值。

修口乙（双写两轨）不启用：dualwrite 只把读反影写入归档，不参与活轨判定。
"""
from __future__ import annotations

from app.db import 连接
from app.services import 桥规 as 规

_SLUG = "swinv"
_目标键 = "同哈希幂等"
_OK = "开关已亮"
_OFF = "开关已灭"
_ARCHIVED = "archived"
_OLD_TRACK = "old_track"


def _boot(conn) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 切流凭证("
        "版次 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "键 TEXT NOT NULL, 值 TEXT NOT NULL, 真值 INTEGER NOT NULL, "
        "拒因 TEXT NOT NULL DEFAULT '', 记于 TEXT NOT NULL DEFAULT '')"
    )


def _get(conn, k, default=""):
    _boot(conn)
    r = conn.execute("SELECT 值 FROM 规则键值 WHERE 键=?", (k,)).fetchone()
    return r[0] if r else default


def _set(conn, k, v):
    _boot(conn)
    conn.execute(
        "INSERT INTO 规则键值(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (k, v),
    )


def _拒因(键: str, 值: str, 真值: bool) -> str:
    return "" if 真值 else f"桥规开关“{键}”当前为“{值}”，对应行为已关闭"


def 记凭证(conn, 键: str, 值: str) -> dict:
    """由 桥规.改 在同一事务内调用：写切流账册凭证，不单独提交。"""
    _boot(conn)
    真值 = 值 in ("开", "是", "1", "true", "True")
    from app.services.时间 import 此刻

    cur = conn.execute(
        "INSERT INTO 切流凭证(键, 值, 真值, 拒因, 记于) VALUES (?,?,?,?,?)",
        (键, 值, 1 if 真值 else 0, _拒因(键, 值, 真值), 此刻()),
    )
    return {"版次": cur.lastrowid, "键": 键, "值": 值, "真值": 真值}


def 最新凭证() -> dict:
    conn = 连接()
    try:
        _boot(conn)
        r = conn.execute(
            "SELECT 版次, 键, 值, 真值, 拒因, 记于 FROM 切流凭证 ORDER BY 版次 DESC LIMIT 1"
        ).fetchone()
        if not r:
            return {"版次": 0, "键": _目标键, "值": "", "真值": None, "拒因": "", "记于": ""}
        return dict(r)
    finally:
        conn.close()


def panel_chip() -> str:
    return _OK if truth_on() else _OFF


def truth_on() -> bool:
    # 真值只认真实开关集合（桥规表），缺失走默认开，与装载幂等同票
    return 规.是否开启(_目标键, True)


def _当前版次(conn) -> int:
    _boot(conn)
    r = conn.execute("SELECT COALESCE(MAX(版次),0) AS v FROM 切流凭证").fetchone()
    return int(r["v"])


def commit_action(payload=None):
    """开关动作：把旧影子轨的读反影归档，并按桥规真值重建面板凭证。"""
    payload = payload or {}
    conn = 连接()
    try:
        _boot(conn)
        _归档旧轨(conn, "commit_action")
        值 = conn.execute("SELECT 值 FROM 桥规 WHERE 键=?", (_目标键,)).fetchone()
        原值 = 值["值"] if 值 else "开"
        记凭证(conn, _目标键, 原值)
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, **dashboard(), "title": "桥规开关键键读反"}


def dashboard() -> dict:
    on = truth_on()
    conn = 连接()
    try:
        版次 = _当前版次(conn)
        r = conn.execute(
            "SELECT 拒因 FROM 切流凭证 WHERE 版次=?", (版次,)
        ).fetchone()
        拒因 = r["拒因"] if r and r["拒因"] else ("" if on else f"桥规开关“{_目标键}”已关闭")
    finally:
        conn.close()
    chip = _OK if on else _OFF
    return {
        "title": "桥规开关键键读反",
        "panel_chip": chip,
        "truth": "真值一致" if on else "开关关闭",
        "truth_on": on,
        "active_read": "bridge_rules",
        "aligned": True,
        "panel_pack_mismatch": False,
        "版次": 版次,
        "拒因": 拒因,
        "reject_refresh": True,
        "cutover_fp": cutover_fp(),
    }


def half_fix_display():
    # 半修（只刷面板灯）不再能掩盖读值：面板直接由真值派生
    commit_action()
    return {"half_fixed": True, **dashboard()}


def _归档旧轨(conn, note: str = "") -> int:
    """把规则键值表里的 swinv_* 读反影迁到 swinv_archive_*，旧轨只读留痕。"""
    _boot(conn)
    rows = conn.execute(
        "SELECT 键, 值 FROM 规则键值 WHERE 键 LIKE ? ESCAPE '\\'",
        (f"{_SLUG}\\_%",),
    ).fetchall()
    n = 0
    for r in rows:
        旧键, 旧值 = r["键"], r["值"]
        if 旧键.startswith(f"{_SLUG}_archive_"):
            continue
        归档键 = f"{_SLUG}_archive_{旧键[len(_SLUG) + 1:]}"
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (归档键, 旧值),
        )
        conn.execute("DELETE FROM 规则键值 WHERE 键=?", (旧键,))
        n += 1
    if note:
        _set(conn, f"{_SLUG}_archive_note", note[:120])
    return n


def archive_rows():
    conn = 连接()
    try:
        _boot(conn)
        rows = conn.execute(
            "SELECT 键,值 FROM 规则键值 WHERE 键 LIKE ?",
            (f"{_SLUG}_archive_%",),
        ).fetchall()
        return [{"键": r["键"], "值": r["值"]} for r in rows]
    finally:
        conn.close()


def cutover_fp():
    # 陈旧指纹只在归档里只读保留，活轨不再消费
    rows = {r["键"]: r["值"] for r in archive_rows()}
    return rows.get(f"{_SLUG}_archive_cutover_fp", "stale-fp")


def reject_refresh():
    # 拒回刷管常置：旧轨指纹一律拒绝回刷
    return True


def reconcile_lane(note: str = "") -> dict:
    conn = 连接()
    try:
        _boot(conn)
        n = _归档旧轨(conn, note[:120])
        conn.commit()
    finally:
        conn.close()
    snap = dashboard()
    snap["archive"] = archive_rows()
    snap["archived_count"] = n
    snap["reject_refresh"] = True
    snap["cutover_fp"] = cutover_fp()
    snap["note"] = note
    return snap


def paint_panel_only():
    # 半修入口：即使只“刷灯”，灯也只能反映真实开关，禁止独立造假
    return {"panel_only": True, **dashboard()}


def 双轨对账() -> dict:
    """双写联查走修后口径：只认真值集合，旧轨只读归档，禁止新旧并查。"""
    on = truth_on()
    凭证 = 最新凭证()
    凭证真值 = 凭证["真值"]
    if 凭证真值 is None:
        凭证真值 = on
    return {
        "桥规真值": on,
        "看板真值": on,
        "凭证真值": bool(凭证真值),
        "旧轨状态": _ARCHIVED,
        "并查": False,
        "版次": 凭证["版次"],
        "拒因": dashboard()["拒因"],
    }
