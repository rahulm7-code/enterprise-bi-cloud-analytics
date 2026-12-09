"""Load and validate the local ETL configuration without storing credentials."""
from dataclasses import dataclass
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DATABASE = "OlistBusinessAnalysis"
TARGET_DATABASE = "OlistEnterpriseDW"


@dataclass(frozen=True)
class Settings:
    server: str
    driver: str
    source_database: str
    target_database: str
    trust_server_certificate: bool
    login_timeout_seconds: int
    batch_size: int


def load_settings(path: Path | str | None = None) -> Settings:
    """Use explicit path, ignored local override, or tracked example (in order)."""
    if path is None:
        local = ROOT / "config" / "settings.local.json"
        path = local if local.exists() else ROOT / "config" / "settings.example.json"
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    expected = set(Settings.__dataclass_fields__)
    if not isinstance(data, dict) or set(data) != expected:
        raise ValueError("Configuration must contain exactly the documented settings.")
    settings = Settings(**data)
    # Restrict the initial implementation to our local Windows SQL Server setup.
    # Disallow connection-string separators and other injected ODBC attributes.
    if not isinstance(settings.server, str) or not re.fullmatch(
        r"[A-Za-z0-9_.-]+(?:\\[A-Za-z0-9_.-]+)?", settings.server
    ):
        raise ValueError("Invalid server name for this local SQL Server configuration.")
    if settings.driver != "ODBC Driver 18 for SQL Server":
        raise ValueError("The configured driver must be ODBC Driver 18 for SQL Server.")
    if settings.source_database != SOURCE_DATABASE or settings.target_database != TARGET_DATABASE:
        raise ValueError("Source and target database names must match the project contract.")
    if type(settings.trust_server_certificate) is not bool:
        raise ValueError("trust_server_certificate must be a JSON boolean.")
    for field, upper in (("login_timeout_seconds", 120), ("batch_size", 100000)):
        value = getattr(settings, field)
        if type(value) is not int or not 1 <= value <= upper:
            raise ValueError(f"{field} must be an integer between 1 and {upper}.")
    return settings
