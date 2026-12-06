"""按序正例须绿：delta_ord_ok，1→2→3 按声明顺序落层，叠序证同票可读。"""
from __future__ import annotations

from conftest import 声明, 读夹具


def test_按序叠绿(client):
    夹具 = 读夹具("delta_ord_ok")
    声明(client, 夹具)

    证们 = []
    for i, 步 in enumerate(夹具["落层序列"], start=1):
        r = client.post("/api/塞增量层", json=步).json()
        assert r["ok"] is True, 步
        assert r["叠阈号"] == i
        assert r["已落序"] == i
        # 前缀叠阈：证号带 叠阈 前缀，且与包号同屏回执
        assert r["叠序证"].startswith("叠阈-")
        证们.append(r["叠序证"])

    # 叠序证可读：叠层册逐票持证，叠阈号与包号同屏
    票 = client.get("/api/列表/叠层册").json()
    assert [(t["包号"], t["叠阈号"], t["态"]) for t in 票] == [
        ("包丁", 1, "活"),
        ("包丁", 2, "活"),
        ("包丁", 3, "活"),
    ]
    assert [t["叠序证"] for t in 票] == 证们

    # 权威轴读数：已落序爬到声明阈，无残票、不假齐
    导 = client.get("/api/导出已落序").json()
    assert 导["残票数"] == 0
    簿 = {b["包号"]: b for b in 导["叠序簿"]}
    assert 簿["包丁"]["声明阈"] == 3
    assert 簿["包丁"]["已落序"] == 3

    # 装册本同票落层，每行能经册行号对回叠层册
    册 = client.get("/api/列表/装册本").json()
    assert len(册) == 3
    册行 = {t["册行号"] for t in 票}
    assert {r["册行号"] for r in 册} == 册行

    # 装册本与暂存匣同改：每落一层，暂存匣也同票进一件，包号对齐
    匣 = client.get("/api/列表/暂存匣").json()
    丁匣 = [x for x in 匣 if x["包号"] == "包丁"]
    assert len(丁匣) == 3
    assert all(x["态"] == "在" and x["摘要"] for x in 丁匣)

    # 回滚楔旁听：每票一条，求解号栏持叠序证，结果为叠层落
    楔 = client.get("/api/列表/回滚楔").json()
    叠楔 = [w for w in 楔 if w["结果"] == "叠层落"]
    assert {w["求解号"] for w in 叠楔} == set(证们)
    assert len(叠楔) == 3

    # 解包阶与求解簿旁听：态为叠听，每票各一条，持本包叠序证，不抬求解齐计数
    阶 = [s for s in client.get("/api/列表/解包阶").json() if s["态"] == "叠听"]
    求 = [q for q in client.get("/api/列表/求解簿").json() if q["态"] == "叠听"]
    assert len(阶) == 3 and len(求) == 3
    assert {s["包号"] for s in 阶} == {"包丁"}
    assert {q["闭包摘要"] for q in 求} == set(证们)
    assert client.get("/api/情概况").json()["求解齐"] == 0

    # 装核对：包号、叠序证有无、已落序、册摘要同屏，权威轴与装册本咬合不拧
    核 = client.get("/api/装核对").json()
    拍 = {x["包号"]: x for x in 核["叠序对拍"]}
    assert 拍["包丁"]["叠序证有无"] == "有"
    assert 拍["包丁"]["已落序"] == 3
    assert 拍["包丁"]["册摘要"]
    assert 拍["包丁"]["对拍位"] == "合"
    assert 核["叠序残票"] == 0

    # 装情笺层灯：叠层活计数齐、无残票
    概 = client.get("/api/情概况").json()
    assert 概["叠层活"] == 3
    assert 概["叠序残票"] == 0
