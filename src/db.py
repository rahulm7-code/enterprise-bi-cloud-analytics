"""Shared SQL Server connection setup and explicit transaction boundaries."""
from contextlib import contextmanager
from typing import Literal

from .config import Settings, SOURCE_DATABASE, TARGET_DATABASE

Role = Literal["source", "target"]

SESSION_SQL = """
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
SET XACT_ABORT ON;
SET NOCOUNT ON;
"""


def build_connection_string(settings: Settings, role: Role) -> str:
    if role not in ("source", "target"):
        raise ValueError("Role must be source or target.")
    if (settings.source_database, settings.target_database) != (SOURCE_DATABASE, TARGET_DATABASE):
        raise ValueError("Incorrect source or target database configuration.")
    database = settings.source_database if role == "source" else settings.target_database
    # ODBC braces protect attribute values; configuration also validates inputs.
    def quoted(value: str) -> str:
        return "{" + value.replace("}", "}}") + "}"
    trust = "yes" if settings.trust_server_certificate else "no"
    return (
        f"DRIVER={quoted(settings.driver)};SERVER={quoted(settings.server)};"
        f"DATABASE={quoted(database)};Trusted_Connection=yes;"
        f"Encrypt=yes;TrustServerCertificate={trust};"
    )


@contextmanager
def database_connection(settings: Settings, role: Role, *, connect=None):
    """Open a guarded connection; caller explicitly commits target writes.

    Source is used only for SELECTs by this application. Windows authentication
    does not itself restrict the login to read-only access. No implicit commit
    occurs on context exit; closing rolls back uncommitted target work.
    """
    connection_string = build_connection_string(settings, role)
    if connect is None:
        import pyodbc
        connect = pyodbc.connect
    expected = settings.source_database if role == "source" else settings.target_database
    # Initialize session settings before opening any business transaction.
    conn = connect(connection_string, autocommit=True, timeout=settings.login_timeout_seconds)
    try:
        cursor = conn.cursor()
        try:
            actual = cursor.execute("SELECT DB_NAME();").fetchone()[0]
            if actual != expected:
                raise RuntimeError(f"Incorrect database context for {role}: {actual!r}.")
            cursor.execute(SESSION_SQL)
        finally:
            cursor.close()
        if role == "target":
            conn.autocommit = False
        yield conn
    finally:
        conn.close()
