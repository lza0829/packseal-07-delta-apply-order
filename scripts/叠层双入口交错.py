"""叠层双入口交错：真双线程同时从两个入口抢同一包的叠层票。

验：真双线程叠层交错必须失败闭——
- 任何回执都不得是裸异常，败方只收结构化错码（跳序叠层/叠阈重复/叠序忙重试）；
- 最终已落序必须是连续前缀 1..k，绝不出现二号层先于一号层的空洞。
跑法：backend/.venv/bin/python scripts/叠层双入口交错.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(_BACKEND))


def _起独立库():
    根 = tempfile.mkdtemp(prefix="packseal_thr_")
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
    return db, seed


def main() -> int:
    db, seed = _起独立库()
    from app import service

    包 = "包竞"
    service.叠序声明([{"包号": 包, "声明阈": 4}])

    允许错码 = {"跳序叠层", "叠阈重复", "叠序忙重试"}
    回执: list[dict] = []
    锁 = threading.Lock()

    def 入口(层序: list[int], 签: str):
        # 每个线程独立连接，模拟两个真入口，不共享连接
        for 层 in 层序:
            r = service.塞增量层(包, 层, f"t-{签}-{层}")
            with 锁:
                回执.append({"签": 签, "叠阈号": 层, **r})

    t1 = threading.Thread(target=入口, args=([1, 2, 3, 4], "A"))
    t2 = threading.Thread(target=入口, args=([2, 1, 4, 3], "B"))
    t1.start(); t2.start()
    t1.join(); t2.join()

    坏 = [r for r in 回执 if r["ok"] is False and r.get("错码") not in 允许错码]
    assert not 坏, f"出现非结构化败票：{坏}"

    导 = service.导出已落序()
    已落 = {b["包号"]: b["已落序"] for b in 导["叠序簿"]}[包]
    活票 = sorted(t["叠阈号"] for t in 导["叠层册"] if t["包号"] == 包 and t["态"] == "活")

    # 失败闭核心不变量：活层必须恰好是 1..已落 的连续前缀，无空洞、无逆序
    assert 活票 == list(range(1, 已落 + 1)), f"叠层出现空洞/逆序：{活票}"
    assert 导["残票数"] == 0, "交错后不得留残票"

    print(f"[叠层双入口交错] 共 {len(回执)} 票，活层 {活票}，已落序 {已落}，残票 0")
    print("[叠层双入口交错] 败票错码分布：",
          {c: sum(1 for r in 回执 if r.get("错码") == c) for c in 允许错码})
    print("[叠层双入口交错] 失败闭成立：无空洞、无逆序、无裸异常")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
