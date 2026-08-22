# ==========================================================================
# LIMITER — shared slowapi Limiter instance.
# Lives outside main.py so route modules can import it without creating a
# circular import (main.py -> router -> routes -> main.py).
# ==========================================================================
from __future__ import annotations
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
