"""Test-wide setup: pin DATABASE_URL to a throwaway SQLite file BEFORE any
app module (and therefore the engine) is imported, so tests never touch dev
data. `setdefault` means an individual test module can still override it.
"""
import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mktemp(suffix='.db')}")
