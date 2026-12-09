from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User, UserSession
from app.schemas import LoginInput, SignUpInput, UserOutput
from app.security import (
    CSRF_COOKIE,
    DUMMY_PASSWORD_HASH,
    SESSION_COOKIE,
    create_user_session,
    csrf_cookie_options,
    enforce_auth_rate_limit,
    hash_password,
    hash_session_token,
    new_csrf_token,
    require_csrf,
    session_cookie_options,
    verify_password,
)


router = APIRouter(prefix="/api/auth", tags=["authentication"])
settings = get_settings()


@router.get("/csrf")
def issue_csrf_cookie(response: Response) -> dict[str, str]:
    response.set_cookie(CSRF_COOKIE, new_csrf_token(), **csrf_cookie_options())
    return {"message": "Security token ready."}


@router.post("/signup", response_model=UserOutput, status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignUpInput,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    require_csrf(request)
    enforce_auth_rate_limit(request, "signup")
    user = User(
        username=payload.username.strip(),
        email=str(payload.email).strip().lower(),
        password_hash=hash_password(payload.password),
        is_email_verified=False,
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That username or email is already registered.",
        )

    response.set_cookie(SESSION_COOKIE, create_user_session(db, user.id), **session_cookie_options())
    return user


@router.post("/login", response_model=UserOutput)
def login(
    payload: LoginInput,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    require_csrf(request)
    enforce_auth_rate_limit(request, "login")
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    password_hash = user.password_hash if user else DUMMY_PASSWORD_HASH
    if not verify_password(password_hash, payload.password) or not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Username or password is incorrect.",
        )

    response.set_cookie(SESSION_COOKIE, create_user_session(db, user.id), **session_cookie_options())
    return user


@router.get("/me", response_model=UserOutput)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    require_csrf(request)
    raw_token = request.cookies.get(SESSION_COOKIE)
    if raw_token:
        session = (
            db.query(UserSession)
            .filter(UserSession.token_hash == hash_session_token(raw_token))
            .first()
        )
        if session:
            db.delete(session)
            db.commit()

    response.delete_cookie(
        SESSION_COOKIE,
        path="/api",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        CSRF_COOKIE,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=False,
        samesite="lax",
    )
    return {"message": "Signed out."}
