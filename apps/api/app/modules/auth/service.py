import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.utils import utcnow
from app.modules.auth.models import RefreshToken, User
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    RegisterRequest,
    TokenResponse,
    UserUpdate,
)


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    # ------------------------------------------------------------------ accounts
    def register(self, data: RegisterRequest) -> User:
        email = data.email.lower()
        if self.db.scalar(select(User.id).where(User.email == email)) is not None:
            raise ConflictError("Email is already registered", "EMAIL_TAKEN")

        user = User(
            email=email,
            password_hash=hash_password(data.password),
            full_name=data.full_name,
            timezone=data.timezone,
            daily_goal=data.daily_goal,
        )
        self.db.add(user)
        try:
            self.db.commit()
        except IntegrityError as exc:  # concurrent registration with the same email
            self.db.rollback()
            raise ConflictError("Email is already registered", "EMAIL_TAKEN") from exc
        return user

    def authenticate(self, email: str, password: str) -> User:
        user = self.db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            verify_password(password, DUMMY_PASSWORD_HASH)  # equalise timing
            raise UnauthorizedError("Invalid email or password", "INVALID_CREDENTIALS")
        if not verify_password(password, user.password_hash):
            raise UnauthorizedError("Invalid email or password", "INVALID_CREDENTIALS")
        if not user.is_active or user.deleted_at is not None:
            # Same message on purpose: do not reveal account state to someone without the password
            # beyond what is unavoidable.
            raise UnauthorizedError("Invalid email or password", "INVALID_CREDENTIALS")
        return user

    def update_user(self, user: User, data: UserUpdate) -> User:
        for field, value in data.model_dump(exclude_unset=True).items():
            if value is not None:
                setattr(user, field, value)
        self.db.add(user)
        self.db.commit()
        return user

    def change_password(self, user: User, data: ChangePasswordRequest) -> None:
        if not verify_password(data.current_password, user.password_hash):
            raise BadRequestError("Current password is incorrect", "WRONG_PASSWORD")
        user.password_hash = hash_password(data.new_password)
        self.db.add(user)
        # Force every session to log in again with the new password.
        self._revoke_all_for_user(user.id)
        self.db.commit()

    # ------------------------------------------------------------------ tokens
    def login(self, email: str, password: str) -> TokenResponse:
        user = self.authenticate(email, password)
        return self._issue_tokens(user, family_id=uuid.uuid4())

    def refresh(self, raw_refresh_token: str) -> TokenResponse:
        # FOR UPDATE serialises concurrent refreshes with the same token (no-op on SQLite).
        record = self.db.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == hash_token(raw_refresh_token))
            .with_for_update()
        )
        if record is None:
            raise UnauthorizedError("Invalid refresh token", "INVALID_REFRESH_TOKEN")

        now = utcnow()
        if record.revoked_at is not None:
            # A rotated token was replayed: assume theft and kill the whole session.
            self._revoke_family(record.family_id)
            self.db.commit()
            raise UnauthorizedError("Refresh token reuse detected", "REFRESH_TOKEN_REUSED")
        if record.expires_at <= now:
            raise UnauthorizedError("Refresh token expired", "REFRESH_TOKEN_EXPIRED")

        user = self.db.get(User, record.user_id)
        if user is None or not user.is_active or user.deleted_at is not None:
            raise UnauthorizedError("Account is not available", "ACCOUNT_UNAVAILABLE")

        record.revoked_at = now
        return self._issue_tokens(user, family_id=record.family_id)

    def logout(self, raw_refresh_token: str) -> None:
        """Idempotent: unknown or already-revoked tokens are ignored."""
        record = self.db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh_token))
        )
        if record is not None:
            self._revoke_family(record.family_id)
            self.db.commit()

    # ------------------------------------------------------------------ internals
    def _issue_tokens(self, user: User, family_id: uuid.UUID) -> TokenResponse:
        access_token, expires_in = create_access_token(user.id, user.role)
        raw_refresh = generate_refresh_token()
        self.db.add(
            RefreshToken(
                user_id=user.id,
                family_id=family_id,
                token_hash=hash_token(raw_refresh),
                expires_at=utcnow() + timedelta(days=self.settings.refresh_token_days),
            )
        )
        self.db.commit()
        return TokenResponse(
            access_token=access_token, refresh_token=raw_refresh, expires_in=expires_in
        )

    def _revoke_family(self, family_id: uuid.UUID) -> None:
        self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )

    def _revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )