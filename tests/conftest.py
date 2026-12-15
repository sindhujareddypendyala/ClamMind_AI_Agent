import pytest
from utils.limiter import limiter


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset in-memory SlowAPI counters between tests so fixtures remain isolated while rate limits still apply within each test."""
    limiter.reset()
    yield
