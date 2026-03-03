from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    anthropic_api_key: str = ""
    openai_api_key: str = ""

    agent_model: str = "claude-sonnet-4-20250514"
    judge_model: str = "claude-sonnet-4-20250514"

    max_steps: int = 250
    task_timeout: int = 1200
    max_concurrency: int = 3
    headless: bool = True

    project_root: Path = Path(__file__).resolve().parent.parent
    outputs_dir: Path = project_root / "outputs"
    screenshots_dir: Path = outputs_dir / "screenshots"
    reports_dir: Path = outputs_dir / "reports"
    sites_dir: Path = outputs_dir / "sites"

    def ensure_dirs(self) -> None:
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.sites_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
