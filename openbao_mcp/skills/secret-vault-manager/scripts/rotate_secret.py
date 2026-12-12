#!/usr/bin/env python3
"""Autonomous secret-rotation CLI: discover -> plan -> (confirmed) execute -> verify -> rollback.

Wraps ``rotation_lib.py`` (pure discovery/planning) with the live side effects:
kubectl for cluster discovery + rollout, and OpenBao KV v2 for the read-merge-write.
Talks to OpenBao by shelling into the ``openbao-mcp`` pod, which already carries an
``agent-apps-rw``-policy token as its own env (`OPENBAO_URL`/`OPENBAO_TOKEN`) — this
avoids ever putting a vault token into this script's own environment or command line.

SAFETY CONTRACT (see the skill's references/rotation-operational-facts.md):
  - `plan` NEVER writes anything. It is the default and requires no confirmation.
  - `execute` performs real changes and REQUIRES --confirm.
  - Provider-issued credentials (`rotation_lib.CREDENTIAL_TYPES`) are never invented
    locally. Most still require a human-minted `--new-value-file`; the ones in
    `AUTO_MINTABLE` (currently just `OPENBAO_TOKEN`) are minted in-house through a
    narrowly-scoped OpenBao capability (`mint_provider_value` / `mint_openbao_token`,
    see operational fact 8) instead of refusing.
  - An auto-minted OpenBao token carries a bounded TTL: the default is
    `MINT_TTL_DEFAULT` (1h); the operator override `--mint-ttl` is accepted only
    up to `MINT_TTL_MAX` (24h). An override above the maximum refuses the mint
    before any cluster call.
  - A secret VALUE is never passed as a CLI argument (it would leak into `ps`/shell
    history/kubectl audit logs) and never printed/logged — only lengths, hashes, and
    KV version numbers are.
  - Every OpenBao write is read-full -> merge one key -> ONE write call. Never a
    per-key sequential write (KV v2 replaces the whole version on write).
  - `execute` auto-rolls-back to the prior KV version on a failed verification step.

Usage:
    # Safe default — read-only discovery + plan, no side effects:
    python rotate_secret.py plan --credential-key GRAPH_SERVICE_AUTH_SECRET

    # Offline / testable — same plan step, but from JSON snapshots instead of a live cluster:
    python rotate_secret.py plan --credential-key MATTERMOST_TOKEN \\
        --external-secrets-json es.json --secrets-json secrets.json --workloads-json wl.json

    # Real rotation (human-confirmed, requires kubectl + cluster access):
    python rotate_secret.py execute --credential-key GRAPH_SERVICE_AUTH_SECRET --confirm

    # Standalone rollback to the prior KV version:
    python rotate_secret.py rollback --credential-key GRAPH_SERVICE_AUTH_SECRET --confirm
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rotation_lib as rl

DEFAULT_MOUNT = "apps"
OPENBAO_EXEC_POD = (
    "apps",
    "deploy/openbao-mcp",
)  # (namespace, kubectl target) — see AGENTS.md secret layout


# ---------------------------------------------------------------------------
# Live kubectl discovery collection (feeds rotation_lib's pure functions)
# ---------------------------------------------------------------------------


def _kubectl_json(*args: str) -> dict:
    result = subprocess.run(
        ["kubectl", *args, "-o", "json"], capture_output=True, text=True, check=True
    )
    return json.loads(result.stdout)


def collect_live_snapshot() -> tuple[
    list[dict], dict[tuple[str, str], set[str]], list[dict]
]:
    """Fetch ExternalSecrets, Secret KEY NAMES (never values), and workloads cluster-wide.

    Returns the exact three inputs ``rotation_lib.discover_credential`` needs.
    """
    es = _kubectl_json("get", "externalsecrets", "-A")["items"]

    secrets_raw = _kubectl_json("get", "secrets", "-A")["items"]
    secret_key_names: dict[tuple[str, str], set[str]] = {}
    for s in secrets_raw:
        ns = s["metadata"]["namespace"]
        name = s["metadata"]["name"]
        secret_key_names[(ns, name)] = set((s.get("data") or {}).keys())
    del (
        secrets_raw
    )  # never hold decoded/base64 values longer than needed to read key names

    workloads: list[dict] = []
    for kind in ("deployments", "statefulsets", "daemonsets"):
        workloads.extend(_kubectl_json("get", kind, "-A")["items"])

    return es, secret_key_names, workloads


def load_snapshot_files(es_path: str, secrets_path: str, workloads_path: str):
    es = json.loads(Path(es_path).read_text())
    if isinstance(es, dict):
        es = es.get("items", es)
    secrets_raw = json.loads(Path(secrets_path).read_text())
    if isinstance(secrets_raw, dict):
        secrets_raw = secrets_raw.get("items", secrets_raw)
    secret_key_names = {
        (s["metadata"]["namespace"], s["metadata"]["name"]): set(
            (s.get("data") or {}).keys()
        )
        for s in secrets_raw
    }
    workloads = json.loads(Path(workloads_path).read_text())
    if isinstance(workloads, dict):
        workloads = workloads.get("items", workloads)
    return es, secret_key_names, workloads


# ---------------------------------------------------------------------------
# OpenBao KV v2 read-merge-write via the openbao-mcp pod (never our own env)
#
# The helper imports the connector's own governed client (openbao_mcp), so
# every OpenBao request goes through the SDK governed HTTP client and the
# connector's TLS/auth plumbing -- never a raw HTTP call of its own (R001).
# ---------------------------------------------------------------------------

_KV_HELPER = r"""
import json, os, sys
from openbao_mcp.api.api_client_full import Client

cmd = json.loads(sys.stdin.read())
action = cmd["action"]
mount = cmd.get("mount", "apps")
path = cmd["path"]

base_url = (os.environ.get("OPENBAO_URL") or "").strip()
if not base_url:
    print(json.dumps({"error": "OPENBAO_URL not set on this pod -- "
                                "refusing to fall back to a plaintext address"}))
    sys.exit(1)

client = Client(base_url, token=os.environ["OPENBAO_TOKEN"])

if action == "metadata":
    out = client.request("GET", f"/v1/{mount}/metadata/{path}")
    meta = out.get("data", {})
    print(json.dumps({"current_version": meta.get("current_version"),
                       "versions": sorted(meta.get("versions", {}).keys(), key=int)}))
elif action == "read_keys":
    out = client.request("GET", f"/v1/{mount}/data/{path}")
    data = out.get("data", {}).get("data", {}) or {}
    print(json.dumps({"keys": sorted(data.keys()), "version": out.get("data", {}).get("metadata", {}).get("version")}))
elif action == "merge_write":
    new_key = cmd["new_key"]
    new_value = cmd["new_value"]
    existing = client.request("GET", f"/v1/{mount}/data/{path}").get("data", {}).get("data", {}) or {}
    merged = dict(existing)
    merged[new_key] = new_value
    del existing, new_value
    out = client.request("POST", f"/v1/{mount}/data/{path}", data={"data": merged})
    del merged
    print(json.dumps({"new_version": out.get("data", {}).get("version")}))
elif action == "rollback":
    to_version = cmd["to_version"]
    old = client.request("GET", f"/v1/{mount}/data/{path}?version={to_version}").get("data", {}).get("data", {}) or {}
    out = client.request("POST", f"/v1/{mount}/data/{path}", data={"data": old})
    del old
    print(json.dumps({"restored_version": out.get("data", {}).get("version")}))
else:
    raise SystemExit(f"unknown action {action!r}")
"""


def _kv_call(payload: dict) -> dict:
    ns, target = OPENBAO_EXEC_POD
    result = subprocess.run(
        ["kubectl", "exec", "-i", "-n", ns, target, "--", "python3", "-c", _KV_HELPER],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout.strip().splitlines()[-1])


def kv_metadata(path: str) -> dict:
    return _kv_call({"action": "metadata", "path": path, "mount": DEFAULT_MOUNT})


def kv_read_keys(path: str) -> dict:
    return _kv_call({"action": "read_keys", "path": path, "mount": DEFAULT_MOUNT})


def kv_merge_write(path: str, new_key: str, new_value: str) -> dict:
    return _kv_call(
        {
            "action": "merge_write",
            "path": path,
            "mount": DEFAULT_MOUNT,
            "new_key": new_key,
            "new_value": new_value,
        }
    )


def kv_rollback(path: str, to_version: int) -> dict:
    return _kv_call(
        {
            "action": "rollback",
            "path": path,
            "mount": DEFAULT_MOUNT,
            "to_version": to_version,
        }
    )


# ---------------------------------------------------------------------------
# In-house provider minting: some provider-issued credentials CAN be minted
# by this tool itself rather than requiring a human to paste a value via
# --new-value-file. Currently that is exactly one provider: OpenBao's own
# token API, reachable from the openbao-mcp pod using its OPENBAO_ADMIN_TOKEN
# env var -- a narrowly-scoped token-minter capability (policy
# `agent-apps-token-minter`, restricted via `allowed_parameters` to only ever
# mint tokens carrying the `agent-apps-rw` policy; see
# references/rotation-operational-facts.md). Everything else (Mattermost
# bot tokens, Keycloak client secrets, ...) has NO entry in AUTO_MINTABLE and
# stays a hard refusal -- this tool must never guess how to mint a credential
# it doesn't have a verified, scoped path to mint. The minted token's TTL is
# bounded by the knobs below (CONN-OPENBAO-MCP-R001.1).
# ---------------------------------------------------------------------------

#: The minted-token TTL knobs (CONN-OPENBAO-MCP-R001.1): the default and the
#: operator-overridable maximum. An override above the maximum refuses.
MINT_TTL_DEFAULT = "1h"
MINT_TTL_MAX = "24h"

#: credential_key -> (policy to grant the minted OpenBao token, default TTL)
AUTO_MINTABLE: dict[str, tuple[str, str]] = {
    "OPENBAO_TOKEN": ("agent-apps-rw", MINT_TTL_DEFAULT),
}

_TTL_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600}
_TTL_RE = re.compile(r"(\d+)([smh])")


def _ttl_seconds(ttl: str) -> int:
    """Parse an OpenBao TTL knob value (digits + ``s``/``m``/``h``) to seconds."""
    match = _TTL_RE.fullmatch(ttl.strip())
    if not match:
        raise ValueError(
            f"invalid mint TTL {ttl!r}: expected digits followed by s, m or h (e.g. '1h')"
        )
    return int(match.group(1)) * _TTL_UNIT_SECONDS[match.group(2)]


def _bounded_mint_ttl(override: str | None) -> str:
    """The TTL to mint with: the operator override when given, else the default.

    Refuses a value that is not a positive duration or that is above
    ``MINT_TTL_MAX`` (CONN-OPENBAO-MCP-R001.1).
    """
    ttl = (override or "").strip() or MINT_TTL_DEFAULT
    seconds = _ttl_seconds(ttl)
    if not 0 < seconds <= _ttl_seconds(MINT_TTL_MAX):
        raise ValueError(
            f"refusing mint TTL {ttl!r}: the minted-token TTL must be above 0 "
            f"and at most {MINT_TTL_MAX}"
        )
    return ttl


_MINT_HELPER = r"""
import json, os, sys
from openbao_mcp.api.api_client_full import Client

cmd = json.loads(sys.stdin.read())
admin_token = (os.environ.get("OPENBAO_ADMIN_TOKEN") or "").strip()
if not admin_token:
    print(json.dumps({"error": "OPENBAO_ADMIN_TOKEN not set on this pod -- "
                                "see TASK 3 wiring in references/rotation-operational-facts.md"}))
    sys.exit(1)

base_url = (os.environ.get("OPENBAO_URL") or "").strip()
if not base_url:
    print(json.dumps({"error": "OPENBAO_URL not set on this pod -- "
                                "refusing to fall back to a plaintext address"}))
    sys.exit(1)

try:
    # NOTE: "policies" MUST be a plain string here, not a JSON list. OpenBao's
    # ACL "allowed_parameters" match for this list-typed field only matches a
    # comma-string request value against the policy's allowed-values list --
    # a JSON array value (`["agent-apps-rw"]`) is denied ("permission denied")
    # even though the calling token's policy legitimately permits it. Verified
    # live: identical request/token, only this field's JSON type changed
    # (array -> string) flips 403 -> 200. See D-OBP-1 / D-OBP-2.
    #
    # The request goes through the connector's governed client (R001), built
    # from the pod's own OPENBAO_URL and OPENBAO_ADMIN_TOKEN.
    client = Client(base_url, token=admin_token)
    resp = client.request("POST", "/v1/auth/token/create", data={
        "policies": cmd["policy"],
        "ttl": cmd["ttl"],
        "display_name": cmd.get("display_name", "rotate_secret-minted"),
    })
except Exception as e:
    print(json.dumps({"error": f"token/create failed: {type(e).__name__}: {e}"}))
    sys.exit(1)

auth = resp.get("auth") or {}
token = auth.get("client_token")
if not token:
    print(json.dumps({"error": "mint returned no client_token"}))
    sys.exit(1)
# Emitted ONCE on stdout for the calling process to hold in memory and feed
# straight into kv_merge_write -- callers must never print()/log() this.
print(json.dumps({"client_token": token, "accessor": auth.get("accessor")}))
"""


def mint_openbao_token(policy: str, ttl: str) -> tuple[str, str]:
    """Mint a new OpenBao token carrying ``policy`` via the openbao-mcp pod's
    own ``OPENBAO_ADMIN_TOKEN`` (never this script's own environment).

    Returns ``(client_token, accessor)``. Raises ``RuntimeError`` on failure.
    The token value must be treated exactly like any other secret value by
    the caller: fed directly into ``kv_merge_write``, never printed/logged.
    """
    ns, target = OPENBAO_EXEC_POD
    result = subprocess.run(
        [
            "kubectl",
            "exec",
            "-i",
            "-n",
            ns,
            target,
            "--",
            "python3",
            "-c",
            _MINT_HELPER,
        ],
        input=json.dumps({"policy": policy, "ttl": ttl}),
        capture_output=True,
        text=True,
        check=True,
    )
    out = json.loads(result.stdout.strip().splitlines()[-1])
    if "error" in out:
        raise RuntimeError(f"OpenBao token mint failed: {out['error']}")
    return out["client_token"], out["accessor"]


def mint_provider_value(
    credential_key: str, ttl_override: str | None = None
) -> tuple[str, str] | None:
    """Return ``(new_value, safe_description)`` if ``credential_key`` can be
    auto-minted in-house, else ``None`` -- meaning the caller must fall back
    to refusing (the credential has no verified in-house minting path and
    needs a human to run the provider's own mint flow + ``--new-value-file``).

    ``ttl_override`` is the operator ``--mint-ttl`` value; it is accepted only
    up to ``MINT_TTL_MAX`` (CONN-OPENBAO-MCP-R001.1), and a refused TTL raises
    ``ValueError`` before any mint call. ``safe_description`` never contains
    the minted value -- only policy/ttl/accessor, which are safe to print.
    """
    if credential_key not in AUTO_MINTABLE:
        return None
    policy, default_ttl = AUTO_MINTABLE[credential_key]
    ttl = _bounded_mint_ttl(ttl_override if ttl_override is not None else default_ttl)
    token, accessor = mint_openbao_token(policy, ttl)
    return (
        token,
        f"minted via OpenBao POST /v1/auth/token/create (policy={policy}, "
        f"ttl={ttl}, accessor={accessor})",
    )


# ---------------------------------------------------------------------------
# kubectl side effects: force-sync + restart + verify
# ---------------------------------------------------------------------------


def force_sync_external_secret(namespace: str, name: str) -> None:
    subprocess.run(
        [
            "kubectl",
            "annotate",
            "externalsecret",
            "-n",
            namespace,
            name,
            f"force-sync={_now()}",
            "--overwrite",
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def _now() -> str:
    import time

    return str(int(time.time()))


def restart_consumer(consumer: rl.Consumer, timeout: str = "120s") -> None:
    kind = consumer.kind.lower()
    subprocess.run(
        [
            "kubectl",
            "rollout",
            "restart",
            f"{kind}/{consumer.name}",
            "-n",
            consumer.namespace,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [
            "kubectl",
            "rollout",
            "status",
            f"{kind}/{consumer.name}",
            "-n",
            consumer.namespace,
            f"--timeout={timeout}",
        ],
        check=True,
        capture_output=True,
        text=True,
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _discovery_from_args(args) -> rl.DiscoveryResult:
    if args.external_secrets_json:
        es, keys, workloads = load_snapshot_files(
            args.external_secrets_json, args.secrets_json, args.workloads_json
        )
    else:
        es, keys, workloads = collect_live_snapshot()
    return rl.discover_credential(args.credential_key, es, keys, workloads)


def cmd_plan(args) -> int:
    discovery = _discovery_from_args(args)
    credential_type = rl.classify_credential(args.credential_key)
    plan = rl.build_plan(discovery, credential_type)
    print(plan.render())
    return 0 if discovery.found() else 1


def _resolve_new_value(args, credential_key: str, credential_type: rl.CredentialType):
    """The value to write, or ``None`` if execution must refuse (message already printed).

    Priority: an operator-supplied ``--new-value-file`` always wins; otherwise a
    provider-issued credential is auto-minted in-house if a verified path exists
    (``AUTO_MINTABLE``) or refused; anything else is generated locally.
    """
    if args.new_value_file:
        new_file = Path(args.new_value_file).resolve()
        # Validate the path is within the current working directory to prevent path traversal
        cwd = Path.cwd().resolve()
        if not str(new_file).startswith(str(cwd)):
            print("Error: new-value-file must be within the current working directory.", file=sys.stderr)
            sys.exit(1)
        return new_file.read_text().strip()

    if credential_type.kind != "provider-issued":
        return credential_type.generator()

    try:
        minted = mint_provider_value(credential_key, getattr(args, "mint_ttl", None))
    except ValueError as exc:
        print(f"Refusing to mint: {exc}", file=sys.stderr)
        return None
    if minted is None:
        print(
            f"'{credential_key}' is provider-issued ({credential_type.description}). "
            "This tool has no verified in-house minting path for it (see AUTO_MINTABLE "
            "in rotate_secret.py). Mint it via the provider first, save the result to a "
            "file, and pass --new-value-file <path>. Refusing to invent a value.",
            file=sys.stderr,
        )
        return None
    new_value, mint_desc = minted
    print(f"[mint] Auto-minted new value in-house: {mint_desc}")
    return new_value


def _write_new_value(
    discovery: rl.DiscoveryResult, credential_key: str, new_value: str
) -> dict[str, int]:
    """Steps [1/5]+[2/5]: snapshot the prior KV version at every path (for rollback),
    then read-merge-ONE-write the new value into each. Returns ``{path: prior_version}``.
    """
    prior_versions: dict[str, int] = {}
    print("[1/5] Reading current KV version at each source path (for rollback)...")
    for path in discovery.distinct_source_paths:
        meta = kv_metadata(path)
        prior_versions[path] = meta["current_version"]
        print(f"  apps/{path}: current_version={meta['current_version']}")

    print("[2/5] Read-merge-ONE-write: writing the new value into every source path...")
    for path in discovery.distinct_source_paths:
        result = kv_merge_write(path, credential_key, new_value)
        print(f"  apps/{path}: wrote new_version={result['new_version']}")
    return prior_versions


def _sync_channels(discovery: rl.DiscoveryResult) -> set[tuple[str, str]]:
    """Step [3/5]: force-sync every distinct ExternalSecret channel once."""
    print("[3/5] Force-syncing every ExternalSecret channel...")
    seen: set[tuple[str, str]] = set()
    for ch in discovery.channels:
        key = (ch.namespace, ch.external_secret)
        if key in seen:
            continue
        seen.add(key)
        force_sync_external_secret(ch.namespace, ch.external_secret)
        print(f"  {ch.namespace}/{ch.external_secret} force-synced")
    return seen


def _restart_consumers(consumers: list[rl.Consumer]) -> list[rl.Consumer]:
    """Step [4/5]: restart every consumer workload, collecting the ones that failed."""
    print("[4/5] Restarting consumer workloads...")
    failed_consumers = []
    for con in consumers:
        try:
            restart_consumer(con)
            print(f"  {con.id()} rolled out OK")
        except subprocess.CalledProcessError as exc:
            failed_consumers.append(con)
            print(
                f"  {con.id()} FAILED to roll out: {exc.stderr[:200]}", file=sys.stderr
            )
    return failed_consumers


def _verify_rotation(
    discovery: rl.DiscoveryResult,
    credential_type: rl.CredentialType,
    failed_consumers: list[rl.Consumer],
) -> bool:
    """Step [5/5]: report verification status. True only if every consumer rolled out."""
    print("[5/5] Verification...")
    verification_ok = not failed_consumers
    if not verification_ok:
        print(
            "  Verification FAILED — one or more consumers did not roll out cleanly.",
            file=sys.stderr,
        )
    else:
        print(
            f"  All {len(discovery.all_consumers)} consumer(s) report Ready "
            f"(verify strategy: {credential_type.verify}). Deeper functional verification "
            "(e.g. an authenticated request through the new credential) should be run "
            "before declaring success in a real environment."
        )
    return verification_ok


def _rollback_execution(
    discovery: rl.DiscoveryResult,
    prior_versions: dict[str, int],
    synced_channels: set[tuple[str, str]],
) -> None:
    """Undo a failed execute: restore prior KV versions, re-sync, and re-restart
    (best-effort — a second restart failure during rollback is not fatal)."""
    print(
        "\n[ROLLBACK] Restoring prior KV version(s) and re-syncing/restarting...",
        file=sys.stderr,
    )
    for path, version in prior_versions.items():
        kv_rollback(path, version)
        print(f"  apps/{path} restored to version {version}", file=sys.stderr)
    for ns, name in synced_channels:
        force_sync_external_secret(ns, name)
    for con in discovery.all_consumers:
        try:
            restart_consumer(con)
        except subprocess.CalledProcessError:
            pass
    print(
        "Rollback complete. Rotation FAILED — original credential is back in place.",
        file=sys.stderr,
    )


def cmd_execute(args) -> int:
    if not args.confirm:
        print(
            "Refusing to execute without --confirm. Run `plan` first, review the blast "
            "radius, then re-run with --confirm.",
            file=sys.stderr,
        )
        return 2

    discovery = _discovery_from_args(args)
    credential_type = rl.classify_credential(args.credential_key)
    plan = rl.build_plan(discovery, credential_type)
    print(plan.render())
    print()

    if not discovery.found():
        print("Nothing to execute — no discovered path/consumers.", file=sys.stderr)
        return 1

    new_value = _resolve_new_value(args, args.credential_key, credential_type)
    if new_value is None:
        return 3

    prior_versions = _write_new_value(discovery, args.credential_key, new_value)
    del new_value

    synced_channels = _sync_channels(discovery)
    failed_consumers = _restart_consumers(discovery.all_consumers)
    verification_ok = _verify_rotation(discovery, credential_type, failed_consumers)

    if not verification_ok:
        _rollback_execution(discovery, prior_versions, synced_channels)
        return 1

    if credential_type.kind == "provider-issued":
        print(
            "\nNOTE: revoke the OLD credential at its provider now that the new one "
            f"verified — {credential_type.mint_procedure}"
        )
    print("\nRotation complete.")
    return 0


def cmd_rollback(args) -> int:
    if not args.confirm:
        print("Refusing to roll back without --confirm.", file=sys.stderr)
        return 2
    discovery = _discovery_from_args(args)
    if not discovery.found():
        print("Nothing found for this credential — cannot roll back.", file=sys.stderr)
        return 1
    for path in discovery.distinct_source_paths:
        meta = kv_metadata(path)
        versions = [int(v) for v in meta["versions"]]
        versions.sort()
        if len(versions) < 2:
            print(
                f"apps/{path}: only {len(versions)} version(s) recorded — nothing to roll back to.",
                file=sys.stderr,
            )
            continue
        target_version = args.to_version or versions[-2]
        result = kv_rollback(path, target_version)
        print(
            f"apps/{path}: restored to version {target_version} (new_version={result['restored_version']})"
        )
    seen: set[tuple[str, str]] = set()
    for ch in discovery.channels:
        key = (ch.namespace, ch.external_secret)
        if key in seen:
            continue
        seen.add(key)
        force_sync_external_secret(ch.namespace, ch.external_secret)
    for con in discovery.all_consumers:
        restart_consumer(con)
    print("Rollback complete.")
    return 0


def _add_common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--credential-key",
        required=True,
        help="Env-var / KV field name, e.g. GRAPH_SERVICE_AUTH_SECRET",
    )
    p.add_argument(
        "--external-secrets-json",
        help="Offline snapshot instead of live kubectl (testing/dry-run)",
    )
    p.add_argument("--secrets-json", help="Paired with --external-secrets-json")
    p.add_argument("--workloads-json", help="Paired with --external-secrets-json")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser(
        "plan", help="Read-only discovery + blast-radius plan. Default and safe."
    )
    _add_common_args(p_plan)
    p_plan.set_defaults(func=cmd_plan)

    p_exec = sub.add_parser("execute", help="Perform the rotation. Requires --confirm.")
    _add_common_args(p_exec)
    p_exec.add_argument("--confirm", action="store_true")
    p_exec.add_argument(
        "--new-value-file", help="Path to a file containing a provider-minted value"
    )
    p_exec.add_argument(
        "--mint-ttl",
        default=None,
        help=(
            "TTL for an auto-minted credential, e.g. '1h' (default: 1h). "
            "Accepted only up to the 24h maximum; an override above it refuses."
        ),
    )
    p_exec.set_defaults(func=cmd_execute)

    p_roll = sub.add_parser(
        "rollback", help="Roll back to a prior KV version. Requires --confirm."
    )
    _add_common_args(p_roll)
    p_roll.add_argument("--confirm", action="store_true")
    p_roll.add_argument(
        "--to-version",
        type=int,
        default=None,
        help="Defaults to the second-to-last version",
    )
    p_roll.set_defaults(func=cmd_rollback)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
