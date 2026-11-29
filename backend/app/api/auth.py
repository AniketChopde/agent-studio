from fastapi import APIRouter, HTTPException, status
from app.schemas.api import LoginRequest, TokenResponse
from app.core.config import settings
from app.core.security import verify_password, create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    if req.email != settings.ADMIN_EMAIL or not verify_password(req.password, settings.ADMIN_PASSWORD_HASH):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    token = create_access_token({"sub": req.email, "role": "admin"})
    return TokenResponse(access_token=token)
