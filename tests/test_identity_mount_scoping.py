"""Identity-scoped mount auto-load (CONCEPT:AU-OS.identity.identity-scoped-resource-autoload).

The caller's entitled OpenBao secret-engine mounts auto-load in the
entitlement-scoped mount read — the ``mount_table`` seam of the facade client
``openbao_mcp.api_client.Api`` (the served ``openbao_get_mounts`` tool calls
it), covering both the modern ``{"data": {...}}`` envelope and the legacy
top-level-keyed response. Tests the filtering logic with the entitlement
source mocked (the resolver itself is tested in scion-sdk); the helpers stay
their single home in ``openbao_mcp.api.api_client_sys``, which the facade
calls through the module so the monkeypatch target holds.
"""

from openbao_mcp.api import api_client_sys
from openbao_mcp.api_client import Api


def _client(monkeypatch, entitled):
    monkeypatch.setattr(
        api_client_sys,
        "_entitled",
        lambda namespace, names: [n for n in names if n in entitled],
    )
    api = object.__new__(Api)  # bypass ApiClientBase.__init__ (no network)
    return api


def test_mount_table_filters_data_envelope(monkeypatch):
    api = _client(monkeypatch, {"secret/"})
    monkeypatch.setattr(
        api,
        "request",
        lambda *a, **k: {
            "data": {
                "secret/": {"type": "kv"},
                "cubbyhole/": {"type": "cubbyhole"},
            },
            "request_id": "abc",
        },
    )
    result = api.mount_table()
    assert set(result["data"].keys()) == {"secret/"}
    assert result["request_id"] == "abc"


def test_mount_table_filters_legacy_top_level(monkeypatch):
    api = _client(monkeypatch, {"secret/"})
    monkeypatch.setattr(
        api,
        "request",
        lambda *a, **k: {
            "secret/": {"type": "kv"},
            "cubbyhole/": {"type": "cubbyhole"},
            "request_id": "abc",
        },
    )
    result = api.mount_table()
    assert "secret/" in result
    assert "cubbyhole/" not in result
    assert result["request_id"] == "abc"


def test_mount_table_no_denial_returns_unchanged(monkeypatch):
    api = _client(monkeypatch, {"secret/", "cubbyhole/"})
    raw = {"data": {"secret/": {"type": "kv"}, "cubbyhole/": {"type": "cubbyhole"}}}
    monkeypatch.setattr(api, "request", lambda *a, **k: raw)
    assert api.mount_table() == raw


def test_missing_resolver_degrades_to_full_list(monkeypatch):
    """A broken/absent import of the shared resolver fails open to the full list."""
    import builtins

    real_import = builtins.__import__

    def _blocked_import(name, *args, **kwargs):
        if name == "scion_sdk.entitlements":
            raise ImportError("simulated: resolver not available")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _blocked_import)
    assert api_client_sys._entitled("mount", ["a", "b"]) == ["a", "b"]
