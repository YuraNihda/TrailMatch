from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["development", "test", "staging", "production"] = "development"
    database_url: str = "sqlite:///./trailmatch.db"
    jwt_secret: str = Field(min_length=32)  # required, no default on purpose
    jwt_issuer: str = "trailmatch"
    jwt_expire_minutes: int = Field(default=60, ge=5, le=1440)
    # "local": in-process sklearn model (app/ml/artifacts/model.joblib); "http": external TrailMatch-ML service.
    ml_mode: Literal["disabled", "mock", "http", "local"] = "disabled"
    ml_model_path: str = ""           # empty -> app/ml/artifacts/model.joblib
    ml_metrics_path: str = ""         # empty -> app/ml/artifacts/metrics.json
    ml_model_sha256: str = ""         # optional integrity pin for the pickled artifact
    ml_log_predictions: bool = True   # persist inference inputs/results to ml_prediction_logs
    ml_preference_adjustment: bool = True  # add interest/city match terms the linear model cannot learn
    ml_service_url: str = ""          # internal URL, e.g. http://ml:8001
    ml_api_key: SecretStr = SecretStr("")
    ml_api_key_header: str = "X-API-Key"
    ml_timeout_seconds: float = Field(default=3.0, gt=0, le=30)
    ml_max_retries: int = Field(default=2, ge=0, le=5)
    payment_mode: Literal["disabled", "mock"] = "disabled"
    booking_hold_minutes: int = Field(default=15, ge=1, le=120)
    cors_origins: list[str] = []

    @model_validator(mode="after")
    def _no_mocks_in_production(self) -> "Settings":
        if self.environment in ("production", "staging"):
            if self.ml_mode == "mock" or self.payment_mode == "mock":
                raise ValueError("Mock ML/payment providers are forbidden in staging/production")
        if self.ml_mode == "http" and not (self.ml_service_url and self.ml_api_key.get_secret_value()):
            raise ValueError("ML_MODE=http requires ML_SERVICE_URL and ML_API_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
