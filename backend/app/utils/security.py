import secrets

from fastapi import Request, HTTPException
from pwdlib import PasswordHash
from slowapi import Limiter
from slowapi.util import get_remote_address


password_hasher = PasswordHash.recommended()

DUMMY_HASH = password_hasher.hash(
    secrets.token_urlsafe(32)
)

limiter = Limiter(
    key_func=get_remote_address
)


def hash_password(password: str):
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str):
    return password_hasher.verify(
        password,
        hashed_password
    )


def get_csrf_token(request: Request):

    if "csrf_token" not in request.session:
        request.session["csrf_token"] = (
            secrets.token_urlsafe(32)
        )

    return request.session["csrf_token"]


def verify_csrf(request: Request, token: str):

    expected = request.session.get("csrf_token")

    if not expected or not secrets.compare_digest(
        token.encode(),
        expected.encode()
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid security token"
        )