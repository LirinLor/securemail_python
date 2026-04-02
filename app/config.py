from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "securemail"
    db_user: str = "securemail"
    db_password: str = "securemail_dev"

    # JWT
    jwt_secret: str = "dev-secret-key-change-in-production-must-be-at-least-32-chars"
    jwt_expiration_seconds: int = 3600

    # Mail
    mail_smtp_host: str = "localhost"
    mail_smtp_port: int = 3025
    mail_imap_host: str = "localhost"
    mail_imap_port: int = 3143
    mail_username: str = "testuser@securemail.local"
    mail_password: str = "testpass"

    # Storage
    storage_path: str = "./storage"

    # Sync
    sync_interval_seconds: int = 300

    # App
    app_port: int = 8000

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
