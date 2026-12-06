"""共用夹具：每测一个独立临时库，跑完即弃；并预置 delta 夹具装载助手。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIX_ROOT = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    数据目录 = tmp_path / "data"
    预置目录 = tmp_path / "fixtures"
    预置目录.mkdir()
    # 底座夹具原样搬入独立目录，避免与被测下载数据同袋
    (预置目录 / "预置包.json").write_text(
        (FIX_ROOT / "预置包.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    monkeypatch.setenv("数据目录", str(数据目录))
    monkeypatch.setenv("预置目录", str(预置目录))
    # 模块级常量在 import 时已定，直接改 db/seed 的绑定保证每测独立库
    from app import db, seed

    monkeypatch.setattr(db, "DATA", 数据目录)
    monkeypatch.setattr(seed, "FIX", 预置目录)
    from app.main import app

    with TestClient(app) as c:
        c.post("/api/清场归零")
        yield c


def 读夹具(名: str) -> dict:
    return json.loads((FIX_ROOT / 名 / "夹具.json").read_text(encoding="utf-8"))


def 声明(client, 夹具: dict) -> None:
    r = client.post("/api/叠序声明", json={"声明": 夹具["声明"]})
    assert r.json()["ok"] is True
