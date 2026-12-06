"""砍半叠序重启禁止假齐：半写留残票，落层被挡；回空后按序重落方绿。"""
from __future__ import annotations

from conftest import 声明, 读夹具


def test_叠序砍半回空(client):
    夹具 = 读夹具("delta_ord_torn")
    声明(client, 夹具)
    半 = 夹具["半写"]

    # 故障注入：叠序证只写一半——叠层册留残票，叠序簿不进序
    w = client.post("/api/叠序证半写", json={
        "包号": 半["包号"], "叠阈号": 半["叠阈号"], "版本": 半["版本"],
    }).json()
    assert w["ok"] is True
    assert w["态"] == "残票"
    assert w["叠序证"] == 半["叠序证"]

    # 重启视角：导出可见残票，已落序仍是 0，绝不假齐
    导 = client.get("/api/导出已落序").json()
    assert 导["残票数"] == 1
    簿 = {b["包号"]: b for b in 导["叠序簿"]}
    assert 簿["包戊"]["已落序"] == 0
    概 = client.get("/api/情概况").json()
    assert 概["叠序残票"] == 1
    assert 概["叠层活"] == 0

    # 半写只动叠层册：装册本、暂存匣、回滚楔、解包阶、求解簿都不得有该包痕迹
    assert [r for r in client.get("/api/列表/装册本").json() if r["包号"] == "包戊"] == []
    assert [x for x in client.get("/api/列表/暂存匣").json() if x["包号"] == "包戊"] == []
    assert [w for w in client.get("/api/列表/回滚楔").json() if w["结果"] == "叠层落"] == []
    assert [s for s in client.get("/api/列表/解包阶").json() if s["态"] == "叠听"] == []
    assert [q for q in client.get("/api/列表/求解簿").json() if q["态"] == "叠听"] == []

    # 装核对点出拧花：残票在台，对拍位为拧、叠序证有无为无（残票不算持证）
    核 = client.get("/api/装核对").json()
    拍 = {x["包号"]: x for x in 核["叠序对拍"]}
    assert 拍["包戊"]["残票"] == 1
    assert 拍["包戊"]["对拍位"] == "拧"
    assert 拍["包戊"]["叠序证有无"] == "无"

    # 残票未收口前，任何落层（哪怕正好是第一层）一律拒，错码叠序残票
    挡 = client.post("/api/塞增量层", json=夹具["重落序列"][0]).json()
    assert 挡["ok"] is False
    assert 挡["错码"] == "叠序残票"
    # 残票不进装册本
    assert client.get("/api/列表/装册本").json() == []

    # 回空：清残票、已落序归零，禁止假齐后重新按序落
    回 = client.post("/api/叠序回空", json={"包号": "包戊"}).json()
    assert 回["ok"] is True
    assert 回["清残票"] == 1
    assert client.get("/api/导出已落序").json()["残票数"] == 0

    for i, 步 in enumerate(夹具["重落序列"], start=1):
        r = client.post("/api/塞增量层", json=步).json()
        assert r["ok"] is True
        assert r["叠阈号"] == i
        assert r["已落序"] == i

    终 = client.get("/api/导出已落序").json()
    assert 终["残票数"] == 0
    assert {b["包号"]: b["已落序"] for b in 终["叠序簿"]} == {"包戊": 2}
    assert len([t for t in 终["叠层册"] if t["态"] == "活"]) == 2

    # 回空重落后对拍回合：已落序、活证、装册本三者咬合，暂存匣同改两行
    核 = client.get("/api/装核对").json()
    拍 = {x["包号"]: x for x in 核["叠序对拍"]}
    assert 拍["包戊"]["对拍位"] == "合"
    assert 拍["包戊"]["叠序证有无"] == "有"
    assert 拍["包戊"]["已落序"] == 2
    assert len([x for x in client.get("/api/列表/暂存匣").json() if x["包号"] == "包戊"]) == 2
