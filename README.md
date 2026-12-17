# Openbao

[Pages](https://knuckles-team.github.io/openbao-mcp/) | [Canopy](https://knuckles-team.github.io/architecture/#repo=openbao-mcp) | [Organization](https://knuckles-team.github.io/)

[![PyPI](https://img.shields.io/pypi/v/openbao-mcp)](https://pypi.org/project/openbao-mcp/) [![License](https://img.shields.io/pypi/l/openbao-mcp)](LICENSE) [![CI](https://github.com/Knuckles-Team/openbao-mcp/actions/workflows/connector.yml/badge.svg)](https://github.com/Knuckles-Team/openbao-mcp/actions/workflows/connector.yml)

Read and write secrets in OpenBao, manage tokens, mounts and SSH credentials, and check the health and seal state of the server.

## What you can ask

- Read the secret at app/database in my kv mount.
- Is the OpenBao server sealed, and who is the cluster leader?
- Which secrets engines are mounted, and which tokens expire soon?

## Use it through Arbora

```bash
arbora plugin install --harness <harness>
```

`<harness>` is one of `claude-code`, `opencode`, `codex`, `grok`. Then ask your harness to find the tools: `find(intent="Openbao tools")`. Arbora serves this connector as the fleet server `openbao-mcp`.

If `find` does not list the tools, the connector is not enabled in your Arbora yet. Ask the operator of your Arbora to enable `openbao-mcp`, or start it yourself as below.

Without Arbora, install the package and start the server yourself:

```bash
pip install openbao-mcp
OPENBAO_URL=https://openbao.example.com:8200 OPENBAO_TOKEN=your-openbao-token openbao-mcp --transport stdio
```

## Example

Returns the health status of the OpenBao server; nothing is changed.

```python
act(
    op="fleet.call",
    params={
        "server": "openbao-mcp",
        "tool": "openbao_get_health",
        "arguments": {},
    },
)
```

## Tools by purpose

44 tools; 19 only read and change nothing. The last column names every tool that changes or removes data.

| Purpose | What you can do | Tools that change or remove data |
|---|---|---|
| Secrets | List, read, write and delete key-value secrets by mount and path. | `openbao_delete_secret`, `openbao_write_secret` |
| KV version 2 secrets | Read, replace, patch and soft-delete versioned secrets and read their metadata. | `openbao_kv2_delete`, `openbao_kv2_patch`, `openbao_kv2_put` |
| KV version 1 secrets | Read, write and permanently delete unversioned secrets. | `openbao_kv1_delete`, `openbao_kv1_put` |
| Any API path | Read, list, write, delete and unwrap at any OpenBao API path. | `openbao_logical_delete`, `openbao_logical_unwrap`, `openbao_logical_write`, `openbao_logical_write_bytes` |
| Login and tokens | Log in, complete multi-factor login, and create, look up, renew and revoke tokens. | `openbao_auth_login`, `openbao_auth_mfa_login`, `openbao_auth_mfa_validate`, `openbao_auth_token_create`, `openbao_auth_token_renew`, `openbao_auth_token_revoke` |
| SSH | Issue SSH credentials, sign public keys and verify one-time passwords. | `openbao_ssh_credential`, `openbao_ssh_sign_key` |
| Server state | Check health, leader, high availability, raft state, initialisation and seal status; initialise, seal, unseal and join a cluster. | `openbao_sys_init`, `openbao_sys_raft_join`, `openbao_sys_seal`, `openbao_sys_unseal` |
| Mounts | List mounted secrets engines, enable a mount and read the server's API description. | `openbao_enable_mount` |
| Knowledge graph | Load the metadata of the secrets engines (never the secrets) into the knowledge graph. | `openbao_ingest_mounts` |

## Settings

| Setting | Required | What it does |
|---|---|---|
| `OPENBAO_URL` | yes | The address of your OpenBao server. |
| `OPENBAO_TOKEN` | yes | The token the connector acts with. |
| `OPENBAO_NAMESPACE` | no | The namespace to work in. |
| `OPENBAO_MCP_USERNAME` | no | User name for sign-in instead of a token. |
| `OPENBAO_MCP_PASSWORD` | no | Password for that user. |

Transport, port, TLS profile and telemetry settings that every connector shares come from the SDK (`SCION_*` and `MCP_*`; see the scion-sdk documentation). Secrets are never written to logs.

## Development

```bash
scripts/bootstrap.sh
uv run pytest
```

Architecture and the full environment-variable reference are in [`docs/`](docs/).

## License

MIT. See [LICENSE](LICENSE).
