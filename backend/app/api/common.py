from fastapi import HTTPException
from sqlalchemy import inspect
from sqlmodel import SQLModel


def check_order_field(model: type[SQLModel], order_by: str | None) -> None:
    if order_by is None:
        return
    mapper = inspect(model)
    if mapper is None or order_by not in mapper.columns.keys():
        raise HTTPException(status_code=400, detail="Invalid order field")
