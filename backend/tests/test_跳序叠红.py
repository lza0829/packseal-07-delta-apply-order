"""跳序落册一律错：增量二号包比一号先落，叠序证栏必须空，错码钉死跳序叠层。"""
from __future__ import annotations

from conftest import 声明, 读夹具


def test_跳序叠红(client):
    夹具 = 读夹具("delta_ord_ok")
    声明(client, 夹具)
    试 = 夹具["跳序试"]

    # 二号层先到：拒
    r = client.post("/api/塞增量层", json=试).json()
    assert r["ok"] is False
    assert r["错码"] == "跳序叠层"
    assert r["包号"] == "包丁"
    assert r["叠阈号"] == 2
    assert r["已落序"] == 0

    # 跳序不留痕：叠序证栏空、装册本无行、已落序不动；暂存匣、回滚楔、解包阶、求解簿全不旁听
    assert client.get("/api/列表/叠层册").json() == []
    assert client.get("/api/列表/装册本").json() == []
    assert [x for x in client.get("/api/列表/暂存匣").json() if x["包号"] == "包丁"] == []
    assert [w for w in client.get("/api/列表/回滚楔").json() if w["结果"] == "叠层落"] == []
    assert [s for s in client.get("/api/列表/解包阶").json() if s["态"] == "叠听"] == []
    assert [q for q in client.get("/api/列表/求解簿").json() if q["态"] == "叠听"] == []
    簿 = client.get("/api/列表/叠序簿").json()
    assert 簿[0]["已落序"] == 0
    assert 簿[0]["下一证号"] == 1

    # 逆序/重复同码：先绿一层，再跳三层，仍红且不毒化后续
    assert client.post("/api/塞增量层", json=夹具["落层序列"][0]).json()["ok"] is True
    跳 = client.post("/api/塞增量层", json=夹具["落层序列"][2]).json()
    assert 跳["ok"] is False
    assert 跳["错码"] == "跳序叠层"
    assert 跳["已落序"] == 1

    # 跳序败方错码钉死，且失败闭：正序下一层照样绿
    续 = client.post("/api/塞增量层", json=夹具["落层序列"][1]).json()
    assert 续["ok"] is True
    assert 续["叠阈号"] == 2
    assert 续["叠序证"] == "叠阈-0002"
