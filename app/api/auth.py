"""/auth/* endpoints (Spec §10.1, §19.6)."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AUTH_LIMIT, auth_ip_key, get_current_user, get_db, limiter
from app.api.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.core.errors import EmailTakenError, InvalidCredentialsError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.db.repositories import UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=str(user.id),
        name=user.name,
        email=user.email,
        created_at=user.created_at.isoformat() if user.created_at else None,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=TokenOut)
@limiter.limit(AUTH_LIMIT, key_func=auth_ip_key)
async def register(
    request: Request, response: Response, body: RegisterIn, db: AsyncSession = Depends(get_db)
) -> TokenOut:
    if await UserRepository.get_by_email(db, body.email) is not None:
        raise EmailTakenError()
    try:
        user = await UserRepository.create(db, body.name, body.email, hash_password(body.password))
    except IntegrityError as exc:
        raise EmailTakenError() from exc
    return TokenOut(
        user=_user_out(user), access_token=create_access_token(str(user.id), user.email)
    )


@router.post("/login", response_model=TokenOut)
@limiter.limit(AUTH_LIMIT, key_func=auth_ip_key)
async def login(
    request: Request, response: Response, body: LoginIn, db: AsyncSession = Depends(get_db)
) -> TokenOut:
    user = await UserRepository.get_by_email(db, body.email)
    if user is None or not verify_password(body.password, user.password_hash):
        raise InvalidCredentialsError()
    await UserRepository.update_last_login(db, user.id)
    return TokenOut(
        user=_user_out(user), access_token=create_access_token(str(user.id), user.email)
    )


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> UserOut:
    return _user_out(user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> Response:
    await UserRepository.delete(db, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
