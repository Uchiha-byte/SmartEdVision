"""
Supabase client singleton.

Loads connection details from environment variables and exposes a single
`get_client()` function that returns the shared Supabase client instance.
"""
import os
from functools import lru_cache

from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()


@lru_cache(maxsize=1)
def get_client() -> Client:
    """Return the singleton Supabase client.

    Reads SUPABASE_URL and SUPABASE_ANON_KEY from environment variables.
    Raises ValueError if either variable is missing.
    """
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")

    if not url:
        raise ValueError("SUPABASE_URL environment variable is not set.")
    if not key:
        raise ValueError("SUPABASE_ANON_KEY environment variable is not set.")

    return create_client(url, key)


def get_service_client() -> Client:
    """Return a Supabase client authenticated with the service role key.

    Used for admin operations that bypass RLS.
    Reads SUPABASE_URL and SUPABASE_SERVICE_KEY from environment variables.
    """
    url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_KEY")

    if not url:
        raise ValueError("SUPABASE_URL environment variable is not set.")
    if not service_key:
        raise ValueError("SUPABASE_SERVICE_KEY environment variable is not set.")

    return create_client(url, service_key)
