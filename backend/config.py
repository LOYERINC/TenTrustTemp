from typing import List, Literal
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Mono
    MONO_SECRET_KEY: str = Field(default="", repr=False)
    MONO_BASE_URL: str = "https://api.withmono.com"
    MONO_WEBHOOK_SECRET: str = Field(default="", repr=False)

    # Prembly
    PREMBLY_SECRET_KEY: str = Field(default="", repr=False)
    PREMBLY_APP_ID: str = ""
    PREMBLY_WEBHOOK_SECRET: str = Field(default="", repr=False)
    PREMBLY_BASE_URL: str = "https://api.prembly.com"
    PREMBLY_CHECKS_ENABLED: bool = False
    MONO_CREDIT_CHECKS_ENABLED: bool = False
    MONO_IDENTITY_CHECKS_ENABLED: bool = False
    # The legacy variable is Test-only. Production uses a separate Live secret.
    CREDITCHEK_SECRET_KEY: str = Field(default="", repr=False)
    CREDITCHEK_LIVE_SECRET_KEY: str = Field(default="", repr=False)
    CREDITCHEK_BASE_URL: str = "https://api.creditchek.africa/v1"
    CREDITCHEK_CREDIT_ENABLED: bool = False
    CREDITCHEK_TEST_MODE: bool = True
    CREDITCHEK_TEST_WIDGET_ID: str = ""
    CREDITCHEK_LIVE_WIDGET_ID: str = ""
    CREDITCHEK_WEBHOOK_ENABLED: bool = False
    CREDITCHEK_APP_WEBHOOK_SECRET: str = Field(default="", repr=False)
    CREDITCHEK_INCOME_SECRET_KEY: str = Field(default="", repr=False)
    CREDITCHEK_INCOME_WEBHOOK_SECRET: str = Field(default="", repr=False)
    CREDITCHEK_INCOME_ACCOUNT_BINDING_KEY: str = Field(default="", repr=False)
    CREDITCHEK_INCOME_EVIDENCE_KEY: str = Field(default="", repr=False)

    SCREENING_V2_CONSENT_VERSION: str = "2026-10-28-packages-v2"
    SCREENING_V2_ENABLED: bool = False
    SCREENING_IDENTITY_MODE: Literal["mono", "manual", "prembly"] = "mono"

    # App
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    ENVIRONMENT: str = "development"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:3000"
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = Field(default="", repr=False)
    SUPABASE_SERVICE_ROLE_KEY: str = Field(default="", repr=False)
    TENANT_LINK_SIGNING_KEY: str = Field(default="", repr=False)
    PAYSTACK_SECRET_KEY: str = Field(default="", repr=False)
    PAYMENT_PROVIDER: str = "paystack"
    FLW_SECRET_KEY: str = Field(default="", repr=False)
    FLW_WEBHOOK_SECRET: str = Field(default="", repr=False)
    PAYMENT_CALLBACK_URL: str = "http://localhost:3000/dashboard?tab=verify-tenant"
    PUBLIC_APP_URL: str = "http://localhost:3000"
    SCREENING_CONSENT_VERSION: str = "2026-10-02"
    IDENTITY_VERIFICATION_PRICE_NGN: int = 3000
    IDENTITY_CONSENT_VERSION: str = "2026-10-25"
    SCREENING_PRICES_CONFIRMED: bool = False
    ENCRYPTION_KEY: str = Field(default="", repr=False)
    HASH_PEPPER: str = Field(default="", repr=False)
    LIVENESS_PROVIDER: str = "manual_review"
    DATA_RETENTION_DAYS: int = 30
    VERIFICATION_POLICY_VERSION: str = "2026-10-25"
    VERIFICATION_STORAGE_BUCKET: str = "verification-evidence"
    VERIFICATION_JOB_SECRET: str = Field(default="", repr=False)
    AFFORDABILITY_PASS_RATIO: str = "0.40"
    AFFORDABILITY_REVIEW_RATIO: str = "0.50"

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def creditchek_api_key(self) -> str:
        return (
            self.CREDITCHEK_LIVE_SECRET_KEY
            if self.ENVIRONMENT == "production"
            else self.CREDITCHEK_SECRET_KEY
        )

    @property
    def creditchek_widget_id(self) -> str:
        return (
            self.CREDITCHEK_LIVE_WIDGET_ID
            if self.ENVIRONMENT == "production"
            else self.CREDITCHEK_TEST_WIDGET_ID
        )

    @property
    def creditchek_widget_ready(self) -> bool:
        if not self.creditchek_api_key or not self.creditchek_widget_id:
            return False
        if self.CREDITCHEK_BASE_URL.rstrip("/") != "https://api.creditchek.africa/v1":
            return False
        return not self.CREDITCHEK_TEST_MODE if self.ENVIRONMENT == "production" else self.CREDITCHEK_TEST_MODE

    @property
    def creditchek_ready(self) -> bool:
        if not self.CREDITCHEK_CREDIT_ENABLED or not self.creditchek_api_key:
            return False
        if self.ENVIRONMENT == "production":
            return (
                not self.CREDITCHEK_TEST_MODE
                and self.CREDITCHEK_BASE_URL.rstrip("/")
                == "https://api.creditchek.africa/v1"
            )
        return self.CREDITCHEK_TEST_MODE

    @model_validator(mode="after")
    def validate_creditchek_mode(self):
        if self.CREDITCHEK_CREDIT_ENABLED and not self.creditchek_ready:
            raise ValueError(
                "CreditChek credit requires the matching Test/Live secret and mode; "
                "production also requires the official HTTPS API URL."
            )
        if self.CREDITCHEK_WEBHOOK_ENABLED and (
            not (self.creditchek_api_key or self.CREDITCHEK_APP_WEBHOOK_SECRET)
            or self.CREDITCHEK_BASE_URL.rstrip("/") != "https://api.creditchek.africa/v1"
            or (self.ENVIRONMENT == "production") == self.CREDITCHEK_TEST_MODE
        ):
            raise ValueError("CreditChek webhook requires the matching Test/Live key and mode.")
        if self.CREDITCHEK_APP_WEBHOOK_SECRET and (
            not self.CREDITCHEK_APP_WEBHOOK_SECRET.startswith("whsec_")
            or len(self.CREDITCHEK_APP_WEBHOOK_SECRET) != 38
            or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
                   for c in self.CREDITCHEK_APP_WEBHOOK_SECRET[6:])
        ):
            raise ValueError("Invalid CreditChek app webhook secret format.")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


# Reload triggered for MONO_IDENTITY_CHECKS_ENABLED update
settings = Settings()
