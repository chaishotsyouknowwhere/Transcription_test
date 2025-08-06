# backend/services/shared/auth/middleware.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt
import os

JWT_SECRET_KEY = "ec121c7ca6f526163a6d02f34efb2ed9"
ALGORITHM       = "HS256"

security = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Re-usable dependency that validates the Bearer token and
    returns the payload (or raises 401).
    """
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[ALGORITHM])
        payload['token'] = token  # Add this line!
        return payload              # or return a User model, up to you
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing token",
        )

