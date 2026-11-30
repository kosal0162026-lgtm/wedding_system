from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/wedding_platform"
    secret_key: str

    frontend_origins: str = "http://localhost:3000"
    public_base_url: str = "http://localhost:3000"

    cookie_secure: bool = False
    session_max_age_seconds: int = 43200

    login_max_attempts: int = 5
    login_window_seconds: int = 900

    cloudinary_cloud_name: str | None = None
    cloudinary_api_key: str | None = None
    cloudinary_api_secret: str | None = None
    cloudinary_upload_folder: str = "weddings"
    upload_root: str = "uploads"
    # Largest accepted photo, in MB. Set UPLOAD_MAX_MB in .env to change it.
    # Phone photos are often 8-15 MB. The admin form reads this value from the API.
    upload_max_mb: int = Field(default=20, ge=1, le=200)

    seed_admin_name: str = "Super Admin"
    seed_admin_email: str | None = None
    seed_admin_password: str | None = None

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        """Accept postgres:// and postgresql:// links, which hosts often give out.

        SQLAlchemy does not know the postgres:// name, and plain postgresql://
        would pick a driver (psycopg2) that this project does not install.
        """
        value = value.strip()
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value

    @field_validator("secret_key")
    @classmethod
    def _secret_long_enough(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError(
                "SECRET_KEY must be at least 32 characters. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return value

    @model_validator(mode="after")
    def _production_requires_secure_cookies(self) -> "Settings":
        if self.environment == "production" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true when ENVIRONMENT=production.")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def uploads_configured(self) -> bool:
        return bool(
            self.cloudinary_cloud_name and self.cloudinary_api_key and self.cloudinary_api_secret
        )

    @property
    def upload_max_bytes(self) -> int:
        return self.upload_max_mb * 1024 * 1024

    @property
    def upload_root_path(self) -> Path:
        root = Path(self.upload_root)
        return root if root.is_absolute() else Path(__file__).resolve().parents[2] / root


settings = Settings()
