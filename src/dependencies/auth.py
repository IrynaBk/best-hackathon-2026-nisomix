import os
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

security = HTTPBasic()


def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    """
    Validates HTTP Basic Auth credentials against APP_USERNAME / APP_PASSWORD
    env vars. Uses constant-time comparison to prevent timing attacks.
    Returns the authenticated username.
    """
    expected_username = os.getenv("USERNAME", "username")
    expected_password = os.getenv("PASSWORD", "password")

    username_ok = secrets.compare_digest(
        credentials.username.encode(), expected_username.encode()
    )
    password_ok = secrets.compare_digest(
        credentials.password.encode(), expected_password.encode()
    )

    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
            headers={"WWW-Authenticate": "Basic"},
        )

    return credentials.username
