from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.models import Customer, User
from app.schemas.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserSummary,
)
from app.services.audit import log_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_summary(user: User, db: Session) -> UserSummary:
    customer_id = None
    if user.role == "customer":
        cust = db.query(Customer).filter(Customer.user_id == user.id).first()
        customer_id = cust.id if cust else None
    return UserSummary(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        customer_id=customer_id,
        last_login_at=user.last_login_at,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    username = payload.username.strip().lower()
    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact the administrator.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        actor=user,
        action="login",
        entity_type="user",
        entity_id=user.id,
        description=f"User '{user.username}' ({user.role}) signed in.",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    access = create_access_token(str(user.id), user.role)
    refresh = create_refresh_token(str(user.id), user.role)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user=_to_user_summary(user, db),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    data = decode_token(payload.refresh_token)
    if not data or data.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.")
    user = db.query(User).filter(User.id == int(data["sub"])).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or not found.")
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.role),
        refresh_token=create_refresh_token(str(user.id), user.role),
        user=_to_user_summary(user, db),
    )


@router.get("/me", response_model=UserSummary)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _to_user_summary(current_user, db)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    current_user.must_change_password = False
    log_audit(
        db,
        actor=current_user,
        action="change_password",
        entity_type="user",
        entity_id=current_user.id,
        description=f"User '{current_user.username}' updated their password.",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password updated successfully."}


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log_audit(
        db,
        actor=current_user,
        action="logout",
        entity_type="user",
        entity_id=current_user.id,
        description=f"User '{current_user.username}' signed out.",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Logged out successfully."}
