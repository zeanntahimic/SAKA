"""Data Access Layer: the one place that connects to Supabase.

Repositories (one file per table, added later) use get_client() to read and save records.
Business code never connects to the database by itself.
"""

from functools import lru_cache

from supabase import Client, create_client

import config


@lru_cache
def get_client() -> Client:
    """The backend's Supabase connection. It uses the secret key, so it skips Row Level Security:
    the role checks in access.py must run before any business function uses it."""
    return create_client(config.SUPABASE_URL, config.SUPABASE_SECRET_KEY)
