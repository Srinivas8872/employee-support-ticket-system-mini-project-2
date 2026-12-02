import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

# Load variables from the local .env file
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Application configuration for the FS API."""

    app_title: str = "FS API"
    app_version: str = "0.1.0"
    app_description: str = "FastAPI application for the FS API project."
    host: str = "127.0.0.1"
    port: int = 8000

    # Environment mode: 'development', 'production', 'testing'
    environment: str = os.getenv("ENVIRONMENT", "development").lower()

    # CORS configuration: comma-separated list of allowed origins
    allowed_origins: list[str] = field(
        default_factory=lambda: [
            origin.strip()
            for origin in os.getenv(
                "ALLOWED_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            ).split(",")
            if origin.strip()
        ]
    )

    # JWT authentication settings
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expire_minutes: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )

    # Gemini AI settings
    google_generative_ai_api_key: str = os.getenv("GOOGLE_GENERATIVE_AI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


settings = Settings()

# Validation for secret key existence and production strength
if not settings.jwt_secret_key:
    raise RuntimeError(
        "JWT_SECRET_KEY is missing. Configure it in your .env file."
    )

# In production mode, enforce strict cryptographic secret strength
if settings.environment == "production":
    INSECURE_SECRETS = {
        "secret",
        "supersecret",
        "changeme",
        "your-secret-key",
        "jwt_secret_key",
        "test_secret_key",
        "default_secret_key",
    }
    if (
        len(settings.jwt_secret_key) < 32
        or settings.jwt_secret_key.lower() in INSECURE_SECRETS
    ):
        raise RuntimeError(
            "Insecure JWT_SECRET_KEY in production: must be at least 32 characters long "
            "and cannot be a common default or placeholder."
        )

    # In production mode, wildcards must not be used in allowed origins
    if "*" in settings.allowed_origins:
        raise RuntimeError(
            "CORS wildcard origins ('*') are strictly prohibited in production mode."
        )
