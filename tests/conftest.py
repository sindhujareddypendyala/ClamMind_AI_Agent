import os
import pytest

# Always run pytest against an isolated local SQLite test database (never mutate Neon production)
_TEST_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "database",
    "test_calmmind.db",
)
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"

from utils.limiter import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset in-memory SlowAPI counters between tests so fixtures remain isolated while rate limits still apply within each test."""
    limiter.reset()
    yield
