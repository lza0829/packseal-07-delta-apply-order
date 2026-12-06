from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path

from app.db import connect, rows
from app.modules.增量叠层序.delta_ord_gate import (
    叠序拒,
    核验,
    跳序错码,
    残票错码,
    无声明错码,
    重复层错码,
    叠序忙错码,
)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _next(con, prefix: str) -> str:
    n = int(con.execute("SELECT 值 FROM 元 WHERE 键='序号'").fetchone()["值"]) + 1
    con.execute("UPDATE 元 SET 值=? WHERE 键='序号'", (str(n),))
    return f"{prefix}-{n:04d}"


def _digest(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def 情概况() -> dict:
    con = connect()
    g = {
        "求解齐": con.execute("SELECT COUNT(*) c FROM 求解簿 WHERE 态='齐'").fetchone()["c"],
        "暂存在": con.execute("SELECT COUNT(*) c FROM 暂存匣 WHERE 态='在'").fetchone()["c"],
        "解包中": con.execute("SELECT COUNT(*) c FROM 解包阶 WHERE 态='解'").fetchone()["c"],
        "装册活": con.execute("SELECT COUNT(*) c FROM 装册本 WHERE 态='活'").fetchone()["c"],
        "文件挂": con.execute("SELECT COUNT(*) c FROM 文件账 WHERE 态='挂'").fetchone()["c"],
        "叠层活": con.execute("SELECT COUNT(*) c FROM 叠层册 WHERE 态='活'").fetchone()["c"],
        "叠序残票": con.execute("SELECT COUNT(*) c FROM 叠层册 WHERE 态='残票'").fetchone()["c"],
        "半截脏": con.execute("SELECT 值 FROM 元 WHERE 键='半截脏'").fetchone()["值"] == "1",
    }
    con.close()
    return g


def 列表(名: str) -> list[dict]:
    table = {
        "求解簿": "求解簿",
        "暂存匣": "暂存匣",
        "解包阶": "解包阶",
        "装册本": "装册本",
        "文件账": "文件账",
        "回滚楔": "回滚楔",
        "叠序簿": "叠序簿",
        "叠层册": "叠层册",
    }.get(名)
    if not table:
        return []
    con = connect()
    out = rows(con, f"SELECT * FROM {table} ORDER BY 1")
    con.close()
    return out


def 装核对() -> dict:
    g = 情概况()
    半截 = g["半截脏"]
    齐 = (not 半截) and g["求解齐"] > 0 and g["暂存在"] > 0 and g["装册活"] > 0 and g["文件挂"] > 0
    con = connect()
    # 叠序对拍：包号、叠序证有无、已落序、册摘要；权威轴（叠序簿）与装册本必须咬合，拧花即红
    对拍 = []
    簿们 = rows(con, "SELECT * FROM 叠序簿 ORDER BY 包号")
    for b in 簿们:
        册行 = rows(
            con,
            "SELECT 册行号,版本 FROM 装册本 WHERE 包号=? AND 态='活' ORDER BY 册行号",
            (b["包号"],),
        )
        票数 = con.execute(
            "SELECT COUNT(*) c FROM 叠层册 WHERE 包号=? AND 态='活'", (b["包号"],)
        ).fetchone()["c"]
        残 = _残票数(con, b["包号"])
        册摘要 = _digest("|".join(f"{r['册行号']}:{r['版本']}" for r in 册行)) if 册行 else ""
        有证 = 票数 > 0
        # 已落序、活证数、装册本行数三者须一致；有残票也判拧
        拧 = (b["已落序"] != 票数) or (票数 != len(册行)) or 残 > 0
        对拍.append({
            "包号": b["包号"],
            "叠序证有无": "有" if 有证 else "无",
            "已落序": b["已落序"],
            "声明阈": b["声明阈"],
            "册摘要": 册摘要,
            "残票": 残,
            "对拍位": "拧" if 拧 else "合",
        })
    con.close()
    return {
        "核对位": "通过" if 齐 else "未齐",
        "求解齐": g["求解齐"],
        "暂存在": g["暂存在"],
        "装册活": g["装册活"],
        "文件挂": g["文件挂"],
        "半截脏": 半截,
        "叠序对拍": 对拍,
        "叠序残票": g["叠序残票"],
    }


def 清场归零() -> dict:
    con = connect()
    for t in ("求解簿", "暂存匣", "解包阶", "装册本", "文件账", "回滚楔", "叠层册", "叠序簿"):
        con.execute(f"DELETE FROM {t}")
    con.execute("UPDATE 元 SET 值='0' WHERE 键='半截脏'")
    con.execute("UPDATE 元 SET 值='0' WHERE 键='序号'")
    con.commit()
    con.close()
    return {"ok": True, "装册活": 0, "文件挂": 0}


def 求解一撮(目标包: str = "包甲") -> dict:
    con = connect()
    packs = json.loads(con.execute("SELECT 值 FROM 元 WHERE 键='预置包'").fetchone()["值"])
    by = {p["包号"]: p for p in packs}
    if 目标包 not in by:
        con.close()
        return {"ok": False, "错码": "无此包"}
    seen, stack = [], [目标包]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.append(cur)
        for d in by[cur].get("依赖", []):
            stack.append(d)
    摘要 = _digest("|".join(sorted(seen)))
    求解号 = _next(con, "求")
    con.execute(
        "INSERT INTO 求解簿(求解号,目标包,闭包摘要,态) VALUES(?,?,?,?)",
        (求解号, 目标包, 摘要, "齐"),
    )
    con.commit()
    行 = rows(con, "SELECT * FROM 求解簿 WHERE 求解号=?", (求解号,))
    con.close()
    return {"ok": True, "求解号": 求解号, "闭包": seen, "行": 行}


def 落入暂存() -> dict:
    con = connect()
    q = con.execute("SELECT * FROM 求解簿 WHERE 态='齐' ORDER BY 求解号 DESC LIMIT 1").fetchone()
    if not q:
        con.close()
        return {"ok": False, "错码": "无齐求解"}
    packs = json.loads(con.execute("SELECT 值 FROM 元 WHERE 键='预置包'").fetchone()["值"])
    by = {p["包号"]: p for p in packs}
    目标 = q["目标包"]
    seen, stack = [], [目标]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.append(cur)
        for d in by[cur].get("依赖", []):
            stack.append(d)
    出 = []
    for 包号 in seen:
        件号 = _next(con, "匣")
        摘要 = _digest(f"{包号}:{by[包号]['版本']}")
        con.execute(
            "INSERT INTO 暂存匣(件号,包号,摘要,态) VALUES(?,?,?,?)",
            (件号, 包号, 摘要, "在"),
        )
        出.append({"件号": 件号, "包号": 包号})
    con.commit()
    con.close()
    return {"ok": True, "行": 出}


def 推进解包() -> dict:
    con = connect()
    items = rows(con, "SELECT * FROM 暂存匣 WHERE 态='在' ORDER BY 件号")
    if not items:
        con.close()
        return {"ok": False, "错码": "无暂存件"}
    阶们 = []
    for it in items:
        阶号 = _next(con, "阶")
        con.execute(
            "INSERT INTO 解包阶(阶号,包号,进度,态) VALUES(?,?,?,?)",
            (阶号, it["包号"], 100, "齐"),
        )
        阶们.append(阶号)
    con.commit()
    con.close()
    return {"ok": True, "阶号": 阶们, "进度": 100}


def 提交装册() -> dict:
    con = connect()
    q = con.execute("SELECT * FROM 求解簿 WHERE 态='齐' ORDER BY 求解号 DESC LIMIT 1").fetchone()
    items = rows(con, "SELECT * FROM 暂存匣 WHERE 态='在'")
    stages = rows(con, "SELECT * FROM 解包阶 WHERE 态='齐'")
    if not q or not items or not stages:
        con.close()
        return {"ok": False, "错码": "装链未齐"}
    packs = json.loads(con.execute("SELECT 值 FROM 元 WHERE 键='预置包'").fetchone()["值"])
    by = {p["包号"]: p for p in packs}
    册 = []
    账 = []
    for it in items:
        册行号 = _next(con, "册")
        ver = by[it["包号"]]["版本"]
        con.execute(
            "INSERT INTO 装册本(册行号,包号,版本,态) VALUES(?,?,?,?)",
            (册行号, it["包号"], ver, "活"),
        )
        账行号 = _next(con, "账")
        path = _digest(f"/opt/{it['包号']}/{ver}")
        con.execute(
            "INSERT INTO 文件账(账行号,路径摘要,包号,态) VALUES(?,?,?,?)",
            (账行号, path, it["包号"], "挂"),
        )
        册.append(册行号)
        账.append(账行号)
    楔号 = _next(con, "楔")
    con.execute(
        "INSERT INTO 回滚楔(楔号,求解号,结果,时) VALUES(?,?,?,?)",
        (楔号, q["求解号"], "提交成", _now()),
    )
    con.execute("UPDATE 元 SET 值='0' WHERE 键='半截脏'")
    con.commit()
    con.close()
    return {"ok": True, "册行": 册, "账行": 账, "楔号": 楔号}


def 半截提交() -> dict:
    con = connect()
    con.execute("UPDATE 元 SET 值='1' WHERE 键='半截脏'")
    q = con.execute("SELECT 求解号 FROM 求解簿 WHERE 态='齐' ORDER BY 求解号 DESC LIMIT 1").fetchone()
    楔号 = _next(con, "楔")
    con.execute(
        "INSERT INTO 回滚楔(楔号,求解号,结果,时) VALUES(?,?,?,?)",
        (楔号, q["求解号"] if q else "无", "半截回滚", _now()),
    )
    con.commit()
    con.close()
    return {"ok": True, "半截脏": True, "楔号": 楔号}


# ---------------- 增量叠层序（独立叠序簿持证，单权威轴，不双写装册本序列） ----------------

def _残票数(con, 包号: str | None = None) -> int:
    if 包号 is None:
        return con.execute("SELECT COUNT(*) c FROM 叠层册 WHERE 态='残票'").fetchone()["c"]
    return con.execute(
        "SELECT COUNT(*) c FROM 叠层册 WHERE 态='残票' AND 包号=?", (包号,)
    ).fetchone()["c"]


def 叠序声明(声明: list[dict]) -> dict:
    """seed 跳序可注入：把包号→声明阈写进叠序簿（已落序恒从 0 起）。"""
    con = connect()
    出 = []
    for d in 声明:
        包号, 阈 = d["包号"], int(d["声明阈"])
        con.execute(
            "INSERT INTO 叠序簿(包号,声明阈,已落序,下一证号) VALUES(?,?,0,1) "
            "ON CONFLICT(包号) DO UPDATE SET 声明阈=excluded.声明阈, 已落序=0, 下一证号=1",
            (包号, 阈),
        )
        出.append({"包号": 包号, "声明阈": 阈})
    con.commit()
    con.close()
    return {"ok": True, "行": 出}


def 塞增量层(包号: str, 叠阈号: int, 版本: str) -> dict:
    """叠层提交与叠序证写入同票成败；先闸后写，跳序一律拒且不留任何痕迹。"""
    con = connect()
    簿 = None
    try:
        if _残票数(con, 包号):
            con.close()
            return {"ok": False, "错码": 残票错码, "包号": 包号}
        簿 = con.execute("SELECT * FROM 叠序簿 WHERE 包号=?", (包号,)).fetchone()
        if not 簿:
            con.close()
            return {"ok": False, "错码": 无声明错码, "包号": 包号}
        叠阈号 = int(叠阈号)
        if 叠阈号 < 1 or 叠阈号 > 簿["声明阈"]:
            con.close()
            return {"ok": False, "错码": 跳序错码, "包号": 包号, "叠阈号": 叠阈号, "已落序": 簿["已落序"]}
        # 纯函数闸门：必须等于 已落序+1，跳序/逆序/重复皆红
        新序 = 核验(簿["声明阈"], 簿["已落序"], 叠阈号)
        # 邻包叠序票串不进本包：证号取自本包自己的计数器
        证号 = 簿["下一证号"]
        叠序证 = f"叠阈-{证号:04d}"
        # 邻包叠序票串不进本包：证号按包命名空间，查重带包号，邻包同号不撞
        if con.execute(
            "SELECT 1 FROM 叠层册 WHERE 叠序证=? AND 包号=?", (叠序证, 包号)
        ).fetchone():
            con.close()
            return {"ok": False, "错码": 重复层错码, "叠序证": 叠序证}
        册行号 = _next(con, "册")
        件号 = _next(con, "匣")
        楔号 = _next(con, "楔")
        求号 = _next(con, "求")
        阶号 = _next(con, "阶")
        摘要 = _digest(f"{包号}:{版本}")
        # 同票六面：装册本落层 + 暂存匣同改 + 回滚楔/解包阶/求解簿旁听 + 叠层册持证 + 叠序簿进序
        # 任一失败整体回滚，外面看到的永远是整票，不会出现半层
        con.execute(
            "INSERT INTO 装册本(册行号,包号,版本,态) VALUES(?,?,?,?)",
            (册行号, 包号, 版本, "活"),
        )
        con.execute(
            "INSERT INTO 暂存匣(件号,包号,摘要,态) VALUES(?,?,?,?)",
            (件号, 包号, 摘要, "在"),
        )
        con.execute(
            "INSERT INTO 回滚楔(楔号,求解号,结果,时) VALUES(?,?,?,?)",
            (楔号, 叠序证, "叠层落", _now()),
        )
        # 解包阶与求解簿旁听：只记账不掌序，态用「叠听」与底座主流程区分，不抬求解齐/解包中计数
        con.execute(
            "INSERT INTO 求解簿(求解号,目标包,闭包摘要,态) VALUES(?,?,?,?)",
            (求号, 包号, 叠序证, "叠听"),
        )
        con.execute(
            "INSERT INTO 解包阶(阶号,包号,进度,态) VALUES(?,?,?,?)",
            (阶号, 包号, 100, "叠听"),
        )
        con.execute(
            "INSERT INTO 叠层册(叠序证,包号,叠阈号,册行号,态) VALUES(?,?,?,?,?)",
            (叠序证, 包号, 叠阈号, 册行号, "活"),
        )
        con.execute(
            "UPDATE 叠序簿 SET 已落序=?, 下一证号=? WHERE 包号=?",
            (新序, 证号 + 1, 包号),
        )
        con.commit()
    except 叠序拒 as e:
        con.rollback()
        con.close()
        return {
            "ok": False,
            "错码": e.错码,
            "包号": 包号,
            "叠阈号": 叠阈号,
            "已落序": 簿["已落序"] if 簿 is not None else None,
        }
    except sqlite3.IntegrityError:
        # 真双线程：两票同包同证撞复合主键，败方收重复错码，已由赢家进序，不留半行
        con.rollback()
        con.close()
        return {"ok": False, "错码": 重复层错码, "包号": 包号, "叠阈号": 叠阈号}
    except sqlite3.OperationalError as e:
        # 库锁竞争：败方结构化失败闭，不许崩异常或假成功
        con.rollback()
        con.close()
        return {"ok": False, "错码": 叠序忙错码, "包号": 包号, "细节": str(e)}
    con.close()
    return {"ok": True, "包号": 包号, "叠阈号": 叠阈号, "叠序证": 叠序证, "已落序": 新序}


def 叠序证半写(包号: str, 叠阈号: int, 版本: str) -> dict:
    """故障注入：只写叠层册残票，叠序簿不进序——模拟同票写一半宕机。"""
    con = connect()
    簿 = con.execute("SELECT * FROM 叠序簿 WHERE 包号=?", (包号,)).fetchone()
    if not 簿:
        con.close()
        return {"ok": False, "错码": 无声明错码}
    叠序证 = f"叠阈-{簿['下一证号']:04d}"
    con.execute(
        "INSERT INTO 叠层册(叠序证,包号,叠阈号,册行号,态) VALUES(?,?,?,?,?)",
        (叠序证, 包号, int(叠阈号), "", "残票"),
    )
    con.commit()
    con.close()
    return {"ok": True, "叠序证": 叠序证, "态": "残票"}


def 叠序回空(包号: str | None = None) -> dict:
    """砍半叠序重启收口：清残票并把已落序归零，禁止假齐后按序重落。"""
    con = connect()
    if 包号 is None:
        残 = _残票数(con)
        con.execute("DELETE FROM 叠层册 WHERE 态='残票'")
        con.execute("UPDATE 叠序簿 SET 已落序=0, 下一证号=1")
    else:
        残 = _残票数(con, 包号)
        con.execute("DELETE FROM 叠层册 WHERE 态='残票' AND 包号=?", (包号,))
        con.execute("UPDATE 叠序簿 SET 已落序=0, 下一证号=1 WHERE 包号=?", (包号,))
    con.commit()
    con.close()
    return {"ok": True, "清残票": 残}


def 导出已落序() -> dict:
    """叠阈号与包号同屏：权威轴读数，只认真票。"""
    con = connect()
    簿 = rows(con, "SELECT 包号,声明阈,已落序,下一证号 FROM 叠序簿 ORDER BY 包号")
    票 = rows(con, "SELECT 叠序证,包号,叠阈号,态 FROM 叠层册 ORDER BY 包号,叠阈号")
    残 = _残票数(con)
    con.close()
    return {"ok": True, "叠序簿": 簿, "叠层册": 票, "残票数": 残}
