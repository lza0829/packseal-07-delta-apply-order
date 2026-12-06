"""叠序证半写：模拟同票写一半宕机，验重启禁止假齐。

流程对齐测试 test_叠序砍半回空：
半写留残票 → 落层被「叠序残票」挡 → 回空收口 → 按序重落全绿。
跑法：backend/.venv/bin/python scripts/叠序证半写.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(_BACKEND))


def main() -> int:
    根 = tempfile.mkdtemp(prefix="packseal_torn_")
    数据 = Path(根) / "data"
    预置 = Path(根) / "fixtures"
    预置.mkdir()
    (预置 / "预置包.json").write_text(
        (Path(__file__).resolve().parents[1] / "fixtures" / "预置包.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    os.environ["数据目录"] = str(数据)
    os.environ["预置目录"] = str(预置)
    from app import db, seed

    db.DATA = 数据
    seed.FIX = 预置
    seed.初始化库()
    from app import service

    包 = "包戊"
    service.叠序声明([{"包号": 包, "声明阈": 2}])

    # 1) 故障注入：叠序证只写一半——叠层册残票，叠序簿不进序
    w = service.叠序证半写(包, 1, "3.1.0")
    assert w["ok"] is True and w["态"] == "残票"
    print(f"[叠序证半写] 注入残票 {w['叠序证']}（叠序簿未进序）")

    # 2) 重启视角：已落序仍 0，残票可见，绝不假齐
    导 = service.导出已落序()
    assert 导["残票数"] == 1
    assert {b["包号"]: b["已落序"] for b in 导["叠序簿"]}[包] == 0
    print("[叠序证半写] 重启后已落序=0、残票=1，未假齐")

    # 3) 残票未收口，落层被挡
    挡 = service.塞增量层(包, 1, "3.1.0")
    assert 挡["ok"] is False and 挡["错码"] == "叠序残票"
    print("[叠序证半写] 残票在台，落层被挡：叠序残票")

    # 4) 回空收口，再按序重落
    回 = service.叠序回空(包)
    assert 回["清残票"] == 1
    r1 = service.塞增量层(包, 1, "3.1.0")
    r2 = service.塞增量层(包, 2, "3.2.0")
    assert r1["ok"] and r2["ok"] and r2["已落序"] == 2

    终 = service.导出已落序()
    assert 终["残票数"] == 0
    print(f"[叠序证半写] 回空后重落：{r1['叠序证']} → {r2['叠序证']}，已落序 2，残票 0")
    print("[叠序证半写] 砍半回空闭环成立")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
