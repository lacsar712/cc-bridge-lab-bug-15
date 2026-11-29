"""失败测乙（再红）：证明读轨不得把读反/关闭的开关粉饰成生效绿。

事故形状：证明.开关粉饰 无论开关真值都硬编码“生效灯=绿”；
时间._swinv_shadow_read 仍读旧轨（规则键值/swinv_active=old_track），
看板 chip 可绿而真值为“读值反了”，aligned=False。
修后口径：生效灯只认真实开关集合（桥规表），读反影归档，旧轨不再当活轨并查。
"""
import pytest

from app.db import 连接
from app.services import 桥规 as 规
from app.services import 证明
from app.services import swinv
from app.services.时间 import _swinv_shadow_read


def _删键(键: str) -> None:
    conn = 连接()
    try:
        conn.execute("DELETE FROM 桥规 WHERE 键=?", (键,))
        conn.commit()
    finally:
        conn.close()


async def test_b01_开关开_生效灯才绿(app_client):
    await app_client()
    规.改("同哈希幂等", "开")
    灯 = 证明.开关粉饰()
    assert 灯["幂等开"] is True
    assert 灯["生效灯"] == "绿"


async def test_b02_开关关_禁止粉饰绿且拒因可见(app_client):
    await app_client()
    规.改("同哈希幂等", "关")
    灯 = 证明.开关粉饰()
    assert 灯["幂等开"] is False
    assert 灯["生效灯"] != "绿"
    # 版次/拒因可见：必须给出可读拒因，指向被关的同哈希幂等开关
    assert 灯.get("拒因") and "同哈希幂等" in 灯["拒因"]


async def test_b03_键缺失默认开_不得假绿也不得误灭(app_client):
    await app_client()
    _删键("同哈希幂等")
    灯 = 证明.开关粉饰()
    # 默认开：读值修正后应为真，灯绿是真绿而非粉饰
    assert 灯["幂等开"] is True
    assert 灯["生效灯"] == "绿"


async def test_b04_读反影归档_旧轨不再充当活轨(app_client):
    await app_client()
    swinv.commit_action()
    # 旧影子轨（规则键值/swinv_active=old_track）只能归档，不能再作为活轨读出
    assert _swinv_shadow_read() == "archived"


async def test_b05_看板真值与桥规开关对齐_禁止灯实分轨(app_client):
    client = await app_client()
    try:
        规.改("同哈希幂等", "开")
        本 = swinv.dashboard()
        assert 本["aligned"] is True
        assert 本["panel_pack_mismatch"] is False
        assert 本["truth_on"] is True
        规.改("同哈希幂等", "关")
        关 = swinv.dashboard()
        assert 关["aligned"] is True
        assert 关["panel_pack_mismatch"] is False
        assert 关["truth_on"] is False
        # API 面板同样可见对齐结果
        res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
        assert res.status == 200
        面板 = await (await client.get("/api/swinv/看板")).json()
        assert 面板["aligned"] is True
        assert 面板["truth_on"] is False
    finally:
        await client.close()


async def test_b06_半修留读反开关_看板必须挂红不得粉饰(app_client):
    await app_client()
    # 只刷面板灯（半修）不改读值：修后看板不得再报 aligned=False 的假绿
    out = swinv.half_fix_display()
    assert out["half_fixed"] is True
    assert out["aligned"] is True
    规.改("同哈希幂等", "关")
    assert swinv.dashboard()["truth_on"] is False
