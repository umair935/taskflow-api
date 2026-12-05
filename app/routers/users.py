from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from ..deps import DB, require_admin
from ..models import User
from ..schemas import Page, UserOut

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_admin)])


@router.get("", response_model=Page[UserOut])
def list_users(db: DB, limit: Annotated[int, Query(ge=1, le=100)] = 20,
               offset: Annotated[int, Query(ge=0)] = 0) -> dict:
    total = db.scalar(select(func.count(User.id)))
    items = db.scalars(select(User).order_by(User.id).limit(limit).offset(offset)).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}
