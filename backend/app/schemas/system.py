"""System health, diagnostics, and database status response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class DatabaseHealthSchema(BaseModel):
    ok: bool
    journal_mode: str
    foreign_keys: bool
    sqlite_version: str
    schema_revision: str | None = None
    tables_count: int = 0


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    uptime_seconds: float
    database: DatabaseHealthSchema


class CapabilitiesSchema(BaseModel):
    pdf_engine: bool
    local_ai_cpu: bool
    fts5_search: bool


class SystemInfoResponse(BaseModel):
    product: str
    api_version: str
    version: str
    environment: str
    setup_completed: bool = False
    capabilities: CapabilitiesSchema


class DatabaseStatusResponse(BaseModel):
    ok: bool
    journal_mode: str
    foreign_keys: bool
    sqlite_version: str
    schema_revision: str | None
    tables_count: int
    database_size_bytes: int
