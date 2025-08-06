"""
Authentication service for the Video Subtitle Generator API
"""

import os
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv

# Configuration
SECRET_KEY = "ec121c7ca6f526163a6d02f34efb2ed9"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

# Get credentials from environment
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "madness")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "SukumarRaj@22")

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

class AuthService:
    def __init__(self):
        self.admin_username = ADMIN_USERNAME
        self.admin_password = ADMIN_PASSWORD

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)

    def authenticate_user(self, username: str, password: str) -> bool:
        """Authenticate user credentials."""
        if username != self.admin_username:
            return False
        return password == self.admin_password

    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None):
        """Create JWT access token."""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt

    def verify_token(self, credentials: HTTPAuthorizationCredentials) -> dict:
        """Verify JWT token and return payload."""
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

        try:
            payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
            username: str = payload.get("sub")
            if username is None:
                raise credentials_exception
            return {"username": username}
        except JWTError:
            raise credentials_exception

    def get_current_user(self, credentials: HTTPAuthorizationCredentials) -> dict:
        """Get current authenticated user."""
        return self.verify_token(credentials)

# Global auth service instance
auth_service = AuthService()
