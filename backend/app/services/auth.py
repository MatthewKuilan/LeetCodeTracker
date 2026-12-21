import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

import bcrypt
import jwt
from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import jwt_secret_key
from app.database import get_db
from app.models import User

dummy_password_hash = bcrypt.hashpw(os.urandom(32), bcrypt.gensalt())


def create_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()

    if expires_delta is not None:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)

    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(to_encode, jwt_secret_key, algorithm="HS256")
    return encoded_jwt


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def validate_bcrypt_password_length(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be no longer than 72 UTF-8 bytes.")
    return password


# The JWT subject is a string; this helper validates it and returns the database ID.
def get_user_from_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, jwt_secret_key, algorithms=["HS256"])
        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject.isdecimal():
            return None
        return int(subject)
    except (jwt.PyJWTError, ValueError):
        return None


def get_current_user(
    access_token: Annotated[str | None, Cookie()] = None, db: Session = Depends(get_db)
) -> User:

    if access_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
        )
    user_id = get_user_from_token(access_token)

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    current_user = db.scalar(select(User).where(User.id == user_id))

    if current_user is None:
        raise HTTPException(status_code=401, detail="User ID not found")

    return current_user
