from sqlmodel import Session, create_engine, select

from app.core.config import settings
from app.models.user import User, UserCreate

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)


def init_db(session: Session) -> None:
    """Create the bootstrap superuser and sync the system permission catalog.

    This function is intentionally idempotent: it can run on every startup.
    """
    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        from app.crud.user import create_user

        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            is_superuser=True,
        )
        create_user(session=session, user_create=user_in)

    from app.crud.permission import sync_system_permissions

    sync_system_permissions(session=session)
