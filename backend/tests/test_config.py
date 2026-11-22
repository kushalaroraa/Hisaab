import os
import pytest
from app.core.config import Settings, DEFAULT_CORS_ORIGINS

def test_cors_origins_default(monkeypatch):
    """Verify default CORS origins when environment variable is not set."""
    monkeypatch.delenv("BACKEND_CORS_ORIGINS", raising=False)
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == DEFAULT_CORS_ORIGINS

def test_cors_origins_comma_separated(monkeypatch):
    """Verify comma-separated origins string parses cleanly (Render production format)."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "https://hisaab.vercel.app,http://localhost:5173")
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == ["https://hisaab.vercel.app", "http://localhost:5173"]

def test_cors_origins_comma_separated_with_spaces_and_quotes(monkeypatch):
    """Verify whitespace and quotes around comma-separated entries are trimmed."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "  'https://hisaab.vercel.app' , \"https://preview.vercel.app\"  ")
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == ["https://hisaab.vercel.app", "https://preview.vercel.app"]

def test_cors_origins_json_array(monkeypatch):
    """Verify valid JSON list format parses correctly."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", '["https://hisaab.vercel.app", "http://localhost:5173"]')
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == ["https://hisaab.vercel.app", "http://localhost:5173"]

def test_cors_origins_python_single_quotes(monkeypatch):
    """Verify Python-style list with single quotes does not cause JSONDecodeError."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "['https://hisaab.vercel.app', 'http://localhost:5173']")
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == ["https://hisaab.vercel.app", "http://localhost:5173"]

def test_cors_origins_single_url(monkeypatch):
    """Verify a single origin URL parses to a 1-element list."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "https://hisaab.vercel.app")
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == ["https://hisaab.vercel.app"]

def test_cors_origins_wildcard(monkeypatch):
    """Verify wildcard '*' parses to a list."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "*")
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == ["*"]

def test_cors_origins_empty_string_falls_back(monkeypatch):
    """Verify empty string falls back to default origins."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "")
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == DEFAULT_CORS_ORIGINS

def test_cors_origins_malformed_string_falls_back(monkeypatch):
    """Verify only-comma string falls back to default origins without error."""
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "  , ,, ,  ")
    s = Settings()
    assert s.BACKEND_CORS_ORIGINS == DEFAULT_CORS_ORIGINS

def test_database_url_normalization_postgres(monkeypatch):
    """Verify Render's postgres:// is normalized to postgresql+psycopg://."""
    monkeypatch.setenv("DATABASE_URL", "postgres://user:secret@dpg-host:5432/hisaab_db")
    s = Settings()
    assert s.DATABASE_URL == "postgresql+psycopg://user:secret@dpg-host:5432/hisaab_db"

def test_database_url_normalization_postgresql(monkeypatch):
    """Verify standard postgresql:// URL is normalized to postgresql+psycopg://."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:secret@dpg-host:5432/hisaab_db")
    s = Settings()
    assert s.DATABASE_URL == "postgresql+psycopg://user:secret@dpg-host:5432/hisaab_db"
