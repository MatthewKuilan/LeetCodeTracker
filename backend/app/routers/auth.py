from datetime import timedelta

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import cookie_samesite, cookie_secure
from app.database import get_db
from app.models import User
from app.observability import logger
from app.schemas.auth import LoginResponse, UserCreate, UserLogin, UserResponse
from app.services.auth import create_token, dummy_password_hash, get_current_user, hash_password

router = APIRouter()


@router.post("/api/signup", response_model=UserResponse, status_code=201)
def create_user(
    user: UserCreate,
    db: Session = Depends(get_db),
):

    new_user = User(
        email=user.email,
        password_hash=hash_password(user.password),
    )

    db.add(new_user)
    try:
        db.commit()
        db.refresh(new_user)
        return new_user
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="A user with this email already exists"
        )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("database_error", extra={"error_type": type(exc).__name__})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database error occured"
        )


@router.post("/api/login", response_model=LoginResponse)
def login_user(
    user: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    existing_user = db.scalar(select(User).where(User.email == user.email))

    if not existing_user:
        bcrypt.checkpw(user.password.encode("utf-8"), dummy_password_hash)
        logger.warning("authentication_failed")
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if not bcrypt.checkpw(
        user.password.encode("utf-8"), existing_user.password_hash.encode("utf-8")
    ):
        logger.warning("authentication_failed")
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    token_expires = timedelta(minutes=30)
    token = create_token(data={"sub": str(existing_user.id)}, expires_delta=token_expires)

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=cookie_secure,
        samesite=cookie_samesite,
        max_age=1800,
        path="/",
    )

    return {"message": "Login successful"}


@router.get("/api/me", response_model=UserResponse)
def verify_session(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/api/logout", status_code=200)
def logout_user(response: Response):
    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=cookie_secure,
        samesite=cookie_samesite,
    )
    return {"message": "Logged out"}
