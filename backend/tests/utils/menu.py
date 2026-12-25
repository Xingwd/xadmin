from sqlmodel import Session

from app.crud import menu as crud
from app.models import Menu, MenuCreate
from tests.utils.utils import random_lower_string


def create_random_menu(
    db: Session,
    *,
    visibility_permission_id: str | None = None,
) -> Menu:
    menu_in = MenuCreate(
        code=random_lower_string(),
        title=random_lower_string(),
        visibility_permission_id=visibility_permission_id,
    )
    return crud.create_menu(session=db, menu_in=menu_in)
