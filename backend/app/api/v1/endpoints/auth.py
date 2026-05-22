"""
NEXORA — Authentication API Endpoints
JWT + Refresh Token + MFA + SSO
Created by: Iwa Permana | Trustora Digital
"""
from fastapi import APIRouter, HTTPException, Depends, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime, timedelta
import uuid
import hashlib
import secrets

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


# ─── Request/Response Models ──────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    organization_name: Optional[str] = None
    invite_token: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    mfa_code: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 1800   # 30 minutes
    user: dict


class SSOCallbackRequest(BaseModel):
    code: str
    state: str
    provider: str


# ─── Token utilities ──────────────────────────────────────────

def create_access_token(user_id: str, org_id: str, roles: list) -> str:
    from jose import jwt
    from app.core.config import settings

    payload = {
        "sub":     user_id,
        "org_id":  org_id,
        "roles":   roles,
        "type":    "access",
        "iat":     datetime.utcnow(),
        "exp":     datetime.utcnow() + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES),
        "jti":     str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    from jose import jwt
    from app.core.config import settings

    payload = {
        "sub":  user_id,
        "type": "refresh",
        "iat":  datetime.utcnow(),
        "exp":  datetime.utcnow() + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
        "jti":  str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    from jose import jwt, JWTError
    from app.core.config import settings
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {e}",
            headers={"WWW-Authenticate": "Bearer"},
        )


def hash_password(password: str) -> str:
    import bcrypt
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    import bcrypt
    return bcrypt.checkpw(plain.encode(), hashed.encode())


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")

    payload = decode_token(credentials.credentials)

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type")

    return {
        "user_id": payload["sub"],
        "org_id":  payload.get("org_id"),
        "roles":   payload.get("roles", []),
    }


# ─── Endpoints ────────────────────────────────────────────────

@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(request: RegisterRequest, req: Request):
    """Register a new user and organization."""

    # Validate password strength
    if len(request.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    # Check if email already exists (simplified — would query DB)
    # In production: query users table

    # Create organization if name provided
    org_id = str(uuid.uuid4())
    org_name = request.organization_name or f"{request.name}'s Organization"

    # Create user
    user_id = str(uuid.uuid4())
    password_hash = hash_password(request.password)

    # In production: INSERT into database
    user = {
        "id":    user_id,
        "email": request.email,
        "name":  request.name,
        "roles": ["org_admin"],
        "org_id": org_id,
    }

    # Generate tokens
    access_token  = create_access_token(user_id, org_id, ["org_admin"])
    refresh_token = create_refresh_token(user_id)

    # Log audit event
    # await audit_logger.log(user_id, "register", "user", user_id, "success", ip_address=req.client.host)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=user,
    )


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, req: Request):
    """Authenticate user and return JWT tokens."""

    # In production: query DB for user by email
    # Simulated user lookup:
    mock_users = {
        "admin@nexora.local": {
            "id":       "00000000-0000-0000-0000-000000000001",
            "email":    "admin@nexora.local",
            "name":     "NEXORA Admin",
            "roles":    ["super_admin"],
            "org_id":   "00000000-0000-0000-0000-000000000001",
            "password_hash": hash_password("ChangeMe123!"),
            "mfa_enabled": False,
        }
    }

    user = mock_users.get(request.email)

    if not user or not verify_password(request.password, user["password_hash"]):
        # Log failed attempt
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # MFA check
    if user.get("mfa_enabled"):
        if not request.mfa_code:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MFA code required",
            )
        # Verify TOTP code
        if not _verify_totp(user.get("mfa_secret", ""), request.mfa_code):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid MFA code",
            )

    access_token  = create_access_token(user["id"], user["org_id"], user["roles"])
    refresh_token = create_refresh_token(user["id"])

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user={
            "id":    user["id"],
            "email": user["email"],
            "name":  user["name"],
            "roles": user["roles"],
        },
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(request: RefreshRequest):
    """Rotate refresh token and return new access token."""
    payload = decode_token(request.refresh_token)

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user_id = payload["sub"]

    # In production: verify refresh token not revoked (check Redis blacklist)
    # In production: fetch user from DB to get current roles/org

    new_access  = create_access_token(user_id, "org_id_from_db", ["developer"])
    new_refresh = create_refresh_token(user_id)

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user={"id": user_id},
    )


@router.post("/logout")
async def logout(
    request: RefreshRequest,
    current_user: dict = Depends(get_current_user),
):
    """Revoke refresh token (add to blacklist)."""
    # In production: add refresh token JTI to Redis blacklist with TTL
    return {"status": "logged_out", "message": "Token revoked successfully"}


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    """Get current authenticated user info."""
    return {
        "user_id": current_user["user_id"],
        "org_id":  current_user["org_id"],
        "roles":   current_user["roles"],
    }


@router.post("/mfa/enable")
async def enable_mfa(current_user: dict = Depends(get_current_user)):
    """Enable MFA for the current user."""
    import pyotp
    secret = pyotp.random_base32()
    totp   = pyotp.TOTP(secret)
    user_id = current_user["user_id"]

    provisioning_uri = totp.provisioning_uri(
        name=user_id,
        issuer_name="NEXORA"
    )

    return {
        "status": "pending_verification",
        "secret": secret,
        "qr_uri": provisioning_uri,
        "message": "Scan QR code with your authenticator app, then verify with /mfa/verify",
    }


@router.post("/mfa/verify")
async def verify_mfa(
    payload: dict,
    current_user: dict = Depends(get_current_user),
):
    """Verify and activate MFA."""
    code   = payload.get("code", "")
    secret = payload.get("secret", "")

    if not _verify_totp(secret, code):
        raise HTTPException(status_code=400, detail="Invalid MFA code")

    # In production: save secret to DB, set mfa_enabled=True
    return {"status": "mfa_enabled", "message": "MFA is now active on your account"}


@router.post("/sso/callback")
async def sso_callback(request: SSOCallbackRequest, req: Request):
    """Handle SSO provider callback."""
    from enterprise.rbac.engine import SSOProvider
    from app.core.config import settings

    if not settings.SSO_PROVIDER:
        raise HTTPException(status_code=400, detail="SSO not configured")

    # Verify state token (CSRF protection)
    # In production: verify state matches stored Redis value

    sso = SSOProvider({
        "provider":     settings.SSO_PROVIDER,
        "client_id":    settings.SSO_CLIENT_ID,
        "client_secret": settings.SSO_CLIENT_SECRET,
        "domain":       settings.SSO_DOMAIN,
        "redirect_uri": f"{settings.APP_URL}/auth/sso/callback",
    })

    tokens   = await sso.exchange_code(request.code)
    userinfo = await sso.get_user_info(tokens.get("access_token", ""))

    # Map SSO user to NEXORA user
    email    = userinfo.get("email", "")
    name     = userinfo.get("name", userinfo.get("displayName", ""))
    sso_sub  = userinfo.get("sub", userinfo.get("id", ""))

    if not email:
        raise HTTPException(status_code=400, detail="Could not get email from SSO provider")

    # In production: find or create user in DB
    user_id = str(uuid.uuid4())
    org_id  = str(uuid.uuid4())

    access_token  = create_access_token(user_id, org_id, ["developer"])
    refresh_token = create_refresh_token(user_id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user={"id": user_id, "email": email, "name": name, "sso": True},
    )


@router.post("/change-password")
async def change_password(
    request: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
):
    """Change user password."""
    # In production: fetch user from DB, verify current password, update hash
    if len(request.new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters")

    new_hash = hash_password(request.new_password)
    # Update in DB

    return {"status": "success", "message": "Password changed successfully"}


@router.post("/forgot-password")
async def forgot_password(payload: dict):
    """Send password reset email."""
    email = payload.get("email", "")
    if not email:
        raise HTTPException(status_code=400, detail="Email required")

    reset_token = secrets.token_urlsafe(32)
    # In production: store token in Redis with TTL, send email

    return {
        "status": "sent",
        "message": "Password reset email sent if account exists",
    }


@router.post("/reset-password")
async def reset_password(payload: dict):
    """Reset password using token from email."""
    token    = payload.get("token", "")
    password = payload.get("password", "")

    if not token or not password:
        raise HTTPException(status_code=400, detail="Token and password required")

    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    # In production: verify token from Redis, update user password
    return {"status": "success", "message": "Password reset successfully"}


# ─── Helpers ──────────────────────────────────────────────────

def _verify_totp(secret: str, code: str) -> bool:
    try:
        import pyotp
        totp = pyotp.TOTP(secret)
        return totp.verify(code, valid_window=1)
    except Exception:
        return False
