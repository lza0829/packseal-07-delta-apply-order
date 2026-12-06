"""无叠序证再跳红：无声明者无证可持；有声明者跳序同样红；邻包票串不进本包。"""
from __future__ import annotations

from conftest import 声明, 读夹具


def test_无叠序证再跳红(client):
    夹具 = 读夹具("delta_ord_ok")
    声明(client, 夹具)

    # 无声明的包：叠序簿无行、无凭证可持，拒绝落层
    无证 = client.post("/api/塞增量层", json={
        "包号": "包陌生", "叠阈号": 1, "版本": "9.9.9",
    }).json()
    assert 无证["ok"] is False
    assert 无证["错码"] == "无叠序声明"
    assert client.get("/api/列表/叠层册").json() == []

    # 有声明但跳序：仍按跳序叠层钉红，不允许借“无证”绕闸
    跳 = client.post("/api/塞增量层", json=夹具["跳序试"]).json()
    assert 跳["ok"] is False
    assert 跳["错码"] == "跳序叠层"

    # 邻包叠序票串不进本包：另声明一包并落一层，两包证号各自从 叠阈-0001 起，互不相借
    client.post("/api/叠序声明", json={"声明": [{"包号": "包己", "声明阈": 2}]})
    a = client.post("/api/塞增量层", json={"包号": "包丁", "叠阈号": 1, "版本": "2.0.1"}).json()
    b = client.post("/api/塞增量层", json={"包号": "包己", "叠阈号": 1, "版本": "4.0.1"}).json()
    assert a["ok"] is True and b["ok"] is True
    assert a["叠序证"] == "叠阈-0001"
    assert b["叠序证"] == "叠阈-0001"  # 各自计数，同号不同包，不串票

    票 = client.get("/api/列表/叠层册").json()
    丁票 = [t for t in 票 if t["包号"] == "包丁"]
    己票 = [t for t in 票 if t["包号"] == "包己"]
    assert 丁票 and 己票
    assert all(t["叠序证"].startswith("叠阈-") for t in 票)
    # 邻包已落第一层，不抬升本包序位
    assert client.post("/api/塞增量层", json={
        "包号": "包己", "叠阈号": 2, "版本": "4.0.2",
    }).json()["ok"] is True
    导 = client.get("/api/导出已落序").json()
    序 = {x["包号"]: x["已落序"] for x in 导["叠序簿"]}
    assert 序 == {"包丁": 1, "包己": 2}
