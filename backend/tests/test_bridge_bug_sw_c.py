"""争用失败测丙（也红）：双改开关互盖读反值、同事务凭证、双轨归档对账。

事故形状：swinv.commit_action 每次都把影子轨刷成 读值反了/old_track/bypass=1，
两个改开关动作互相覆盖，面板灯与真值分轨；读反影留在活轨并查。
修后口径（修口甲·切流账册）：开关真值与装载行为同事务写凭证、版次拒因可见；
旧影子轨只读归档，旧轨新轨禁止并查；并发双请求最终态与读值行为一致。
"""
import asyncio

import pytest

from app.db import 连接
from app.services import 桥规 as 规
from app.services import swinv
from app.services import swinv_cutover as cut
from app.services import swinv_dualwrite as dual


async def _login(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


async def test_c01_改开关同事务写凭证_版次拒因可见(app_client):
    client = await app_client()
    try:
        await _login(client)
        规.改("同哈希幂等", "关")
        r1 = await (await client.get("/api/swinv/看板")).json()
        版次1 = r1["版次"]
        assert isinstance(版次1, int) and 版次1 >= 1
        assert r1["拒因"]  # 关态必须带可读拒因
        规.改("同哈希幂等", "开")
        r2 = await (await client.get("/api/swinv/看板")).json()
        assert r2["版次"] > 版次1
        assert r2["拒因"] == ""
        # 切流账册留痕：真值与桥规表一致，且与看板同票
        凭证 = swinv.最新凭证()
        assert 凭证["键"] == "同哈希幂等"
        assert 凭证["值"] == "开"
        assert 凭证["版次"] == r2["版次"]
    finally:
        await client.close()


async def test_c02_并发双改互盖_最终读值不反且与装载同票(app_client):
    client = await app_client()
    try:
        await _login(client)

        async def 置(值: str) -> None:
            res = await client.post("/api/rules", json={"键": "同哈希幂等", "值": 值})
            assert res.status == 200

        for _ in range(5):  # 翻五页＝五轮并发双请求
            await asyncio.gather(置("开"), 置("关"))
            真值 = 规.是否开启("同哈希幂等", True)
            本 = swinv.dashboard()
            # 无论最后谁赢，看板真值必须等于真实读值，禁止再出现读反/分轨
            assert 本["truth_on"] is 真值
            assert 本["aligned"] is True
            assert 本["panel_pack_mismatch"] is False
    finally:
        await client.close()


async def test_c03_切流双写读反影归档_禁止新旧轨并查(app_client):
    await app_client()
    swinv.commit_action()
    规.改("同哈希幂等", "关")
    # 修口甲：切流账册 + 拒回刷管；双写两轨的读反影只能归档
    c = cut.append_cutover(7, "cut-7")
    assert c["panel_pack_mismatch"] is False
    assert c["reject_refresh"] is True
    d = dual.apply_dualwrite("dual-1")
    assert d["archive"]  # 旧轨影子行进归档，不再当活轨
    assert d["mismatch"] is False
    assert d["truth_on"] is False
    # 双写联查走修后口径：看板真值 == 桥规真值 == 凭证真值
    对账 = swinv.双轨对账()
    assert 对账["桥规真值"] == 对账["看板真值"] == 对账["凭证真值"]
    assert 对账["旧轨状态"] == "archived"
    assert 对账["并查"] is False


async def test_c04_旧轨只读_拒回刷防陈旧指纹复活(app_client):
    await app_client()
    swinv.commit_action()  # 注入陈旧指纹 stale-fp / bypass
    规.改("同哈希幂等", "开")
    guard = cut.stale_refresh_guard()
    assert guard["stale"] is True
    assert guard["reject_refresh"] is True
    # 回刷被拒后，看板仍以桥规真值为准，不被旧轨 bypass 覆盖
    assert swinv.dashboard()["truth_on"] is True


async def test_c05_半修只刷灯不改读值_验收必败(app_client):
    await app_client()
    规.改("同哈希幂等", "关")
    out = swinv.paint_panel_only()
    # 半修后仍必须能看出开关与行为相反时看板挂红，而不是 chip 绿即 aligned
    assert out["panel_only"] is True
    assert out["truth_on"] is False
    assert out["aligned"] is True
