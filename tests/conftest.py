import pytest


@pytest.fixture
def mock_ctx():
    class MockCtx:
        def info(self, msg):
            pass

        def warn(self, msg):
            pass

        def error(self, msg):
            pass

    return MockCtx()


@pytest.fixture(autouse=True)
def _forge_hosts(monkeypatch):
    """Repository link keys need the tenant's forge hosts (LINK_FORGE_HOSTS)."""
    monkeypatch.setenv("LINK_FORGE_HOSTS", "github.com")
