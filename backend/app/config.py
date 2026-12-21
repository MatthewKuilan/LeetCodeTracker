import os

app_environment = os.environ.get("APP_ENV", "development").lower()
if app_environment not in {"development", "production"}:
    raise RuntimeError("APP_ENV must be 'development' or 'production'.")

cookie_samesite = os.environ.get("COOKIE_SAMESITE", "lax").lower()
if cookie_samesite not in {"lax", "strict", "none"}:
    raise RuntimeError("COOKIE_SAMESITE must be 'lax', 'strict', or 'none'.")
cookie_secure = app_environment == "production" or cookie_samesite == "none"
frontend_origins = [
    origin.strip().rstrip("/")
    for origin in os.environ.get("FRONTEND_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

jwt_secret_key = os.environ.get("JWT_SECRET_KEY")
if not jwt_secret_key or len(jwt_secret_key.encode("utf-8")) < 32:
    raise RuntimeError("JWT_SECRET_KEY must contain at least 32 bytes of random secret data.")
