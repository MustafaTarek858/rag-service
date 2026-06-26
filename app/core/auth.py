"""
API-key auth as a FastAPI dependency.

Any route that lists `Depends(require_api_key)` will require a correct
`x-api-key` header. /health deliberately does NOT use it, so health checks
work without a key.
"""

import secrets

from fastapi import Header, HTTPException, status

from app.core.config import settings


def require_api_key(x_api_key: str = Header(default="")) -> None:
    # constant-time compare to avoid leaking the key via timing
    if not secrets.compare_digest(x_api_key, settings.service_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
        )
