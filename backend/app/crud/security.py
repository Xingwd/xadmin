from sqlmodel import Session

from app.core.security import verify_password
from app.crud.user import DUMMY_HASH, get_user_by_identifier
from app.models import User


def authenticate(*, session: Session, username: str, password: str) -> User | None:
    """Authenticate by username or email."""
    db_user = get_user_by_identifier(session=session, identifier=username)
    if not db_user:
        # Prevent timing attacks by running password verification even when user doesn't exist
        verify_password(password, DUMMY_HASH)
        return None
    verified, updated_password_hash = verify_password(password, db_user.hashed_password)
    if not verified:
        return None
    if updated_password_hash:
        db_user.hashed_password = updated_password_hash
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
    return db_user
