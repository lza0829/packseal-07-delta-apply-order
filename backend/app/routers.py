from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import service

api = APIRouter(prefix="/api")


class 求解体(BaseModel):
    目标包: str = Field(default="包甲")


class 声明项(BaseModel):
    包号: str
    声明阈: int


class 声明体(BaseModel):
    声明: list[声明项]


class 叠层体(BaseModel):
    包号: str
    叠阈号: int
    版本: str = Field(default="1.0.0")


class 回空体(BaseModel):
    包号: str | None = None


@api.get("/情概况")
def 情概况():
    return service.情概况()


@api.get("/列表/{name}")
def 列表(name: str):
    return service.列表(name)


@api.get("/装核对")
def 装核对():
    return service.装核对()


@api.post("/清场归零")
def 清场归零():
    return service.清场归零()


@api.post("/求解一撮")
def 求解一撮(body: 求解体):
    return service.求解一撮(body.目标包)


@api.post("/落入暂存")
def 落入暂存():
    return service.落入暂存()


@api.post("/推进解包")
def 推进解包():
    return service.推进解包()


@api.post("/提交装册")
def 提交装册():
    return service.提交装册()


@api.post("/半截提交")
def 半截提交():
    return service.半截提交()


# ---------------- 增量叠层序 ----------------

@api.post("/叠序声明")
def 叠序声明(body: 声明体):
    return service.叠序声明([d.model_dump() for d in body.声明])


@api.post("/塞增量层")
def 塞增量层(body: 叠层体):
    return service.塞增量层(body.包号, body.叠阈号, body.版本)


@api.post("/叠序证半写")
def 叠序证半写(body: 叠层体):
    return service.叠序证半写(body.包号, body.叠阈号, body.版本)


@api.post("/叠序回空")
def 叠序回空(body: 回空体):
    return service.叠序回空(body.包号)


@api.get("/导出已落序")
def 导出已落序():
    return service.导出已落序()
