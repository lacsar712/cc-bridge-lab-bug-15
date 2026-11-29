"""失败测甲（先红）：桥规开关显示与同哈希幂等装载行为必须同票。

事故形状：桥规开关键键读反——键缺失走默认分支时默认值被整体取反，
桥规页显示的开关真值与锁定装载的幂等行为分轨，页仍可绿。
夹具事故：夹具键关幂等再双装；半修只改开关文案不改读值，本测试仍红。
"""
import pytest

from app.db import 连接
from app.services import 桥规 as 规
from app.services import 锁定 as 锁

_HASH = "0xswa00000000000000000000000000000000000001"
_BOOL_KEYS = ("同哈希幂等", "铸入须先证明", "超时自动入匣", "禁止混走廊铸入")


async def _login(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


def _删键(键: str) -> None:
    conn = 连接()
    try:
        conn.execute("DELETE FROM 桥规 WHERE 键=?", (键,))
        conn.commit()
    finally:
        conn.close()


def _手工双装() -> str:
    payload = {"走廊编号": "CR-ETH-BSC", "源交易哈希": _HASH, "金额": 12.0, "锁定高度": 310001}
    锁.手工装载(payload)
    try:
        锁.手工装载(dict(payload, 锁定高度=310002))
        return "放行"
    except ValueError:
        return "拦截"


@pytest.mark.parametrize("键", _BOOL_KEYS)
async def test_a01_键缺失默认值不得读反(app_client, 键):
    await app_client()
    _删键(键)
    assert 规.是否开启(键, True) is True
    assert 规.是否开启(键, False) is False


async def test_a02_键缺失事故_默认开仍须幂等拦截(app_client):
    await app_client()
    _删键("同哈希幂等")
    # 读值与装载行为同票：默认开 → 双装第二次必须被拦
    assert 规.是否开启("同哈希幂等", True) is True
    assert _手工双装() == "拦截"


async def test_a03_显式关_页面显示关且装载放行(app_client):
    client = await app_client()
    try:
        await _login(client)
        规.改("同哈希幂等", "关")
        assert 规.是否开启("同哈希幂等", True) is False
        assert _手工双装() == "放行"
        列表 = await (await client.get("/api/rules")).json()
        行 = next(r for r in 列表["列表"] if r["键"] == "同哈希幂等")
        assert 行["值"] == "关"
    finally:
        await client.close()


async def test_a04_显式开_页面显示开且装载拦截(app_client):
    client = await app_client()
    try:
        await _login(client)
        规.改("同哈希幂等", "开")
        assert 规.是否开启("同哈希幂等", True) is True
        assert _手工双装() == "拦截"
        列表 = await (await client.get("/api/rules")).json()
        行 = next(r for r in 列表["列表"] if r["键"] == "同哈希幂等")
        assert 行["值"] == "开"
    finally:
        await client.close()


async def test_a05_夹具事故_键关幂等再双装(app_client):
    client = await app_client()
    try:
        await _login(client)
        规.改("同哈希幂等", "关")
        body = {"走廊编号": "CR-ETH-BSC", "夹具名": "锁定样例_重复哈希.json"}
        r1 = await client.post("/api/locks/fixture", json=body)
        r2 = await client.post("/api/locks/fixture", json=body)
        assert r1.status == 200 and r2.status == 200
        j1, j2 = await r1.json(), await r2.json()
        # 关：读值为假，双装重复哈希照样写入（行为与显示同票）
        assert 规.是否开启("同哈希幂等", True) is False
        assert j1["成功"] >= 1
        assert j2["成功"] >= 1
    finally:
        await client.close()


async def test_a06_夹具事故_键缺失默认开双装须跳过(app_client):
    client = await app_client()
    try:
        await _login(client)
        _删键("同哈希幂等")
        body = {"走廊编号": "CR-ETH-BSC", "夹具名": "锁定样例_重复哈希.json"}
        r1 = await client.post("/api/locks/fixture", json=body)
        r2 = await client.post("/api/locks/fixture", json=body)
        assert r1.status == 200 and r2.status == 200
        j1, j2 = await r1.json(), await r2.json()
        # 默认开：读值为真，第二批重复哈希必须全部幂等跳过
        assert 规.是否开启("同哈希幂等", True) is True
        assert j1["成功"] >= 1
        assert j2["成功"] == 0
        assert all(x["原因"] == "已存在" for x in j2["跳过"])
    finally:
        await client.close()
