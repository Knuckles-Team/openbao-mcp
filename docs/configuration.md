# Configuration, trust, and privacy

This page is the operator contract for `openbao-mcp`. Package-specific endpoint,
authentication, tool-toggle, and model settings remain documented in the
repository README and the installed command's `--help` output. Runtime values
must be injected by the launcher; they do not belong in source, packaged skill
content, traces, or generated reports.

## Capability configuration

The current capability surface is defined by three versioned artifacts:

- the action-routed MCP tools described in the README and `docs/usage.md`;
- the compact canonical skill plus any specialist `WORKFLOW.md` procedures;
- `connector_manifest.yml` and its ontology, mappings, shapes, fixtures,
  migrations, tool-schema fingerprints, and certification metadata.

Treat those artifacts as a unit during release and deployment. Do not enable a
skill whose certification or tool-schema fingerprint does not match the
installed package. Use the compact/intent-oriented tool surface for delegated
agents; expose verbose per-operation tools only for compatibility or debugging.

## Connection settings

| Setting | Required | Meaning |
|---|---|---|
| `OPENBAO_URL` | yes | Address of the OpenBao server. `OPENBAO_MCP_BASE_URL` is read when it is empty. |
| `OPENBAO_TOKEN` | yes, unless signing in with a user name | Token the connector acts with. |
| `OPENBAO_NAMESPACE` | no | Namespace sent with every request. Empty means the root namespace. |
| `OPENBAO_MCP_USERNAME` / `OPENBAO_MCP_PASSWORD` | no | User name and password sign-in instead of a token. |

There is no localhost fallback: when neither `OPENBAO_URL` nor
`OPENBAO_MCP_BASE_URL` is set, the connector refuses to build a client.

## Tool visibility

The operator can restrict which tools the server exposes, which keeps the
model's context small. The server policy comes from the command line
(`--tools` / `--toolsets`, `--disabled-tools` / `--disabled-toolsets`) or from the
environment:

- `MCP_ENABLED_TOOLS` and `MCP_DISABLED_TOOLS`: comma-separated tool names.
- `MCP_ENABLED_TAGS` and `MCP_DISABLED_TAGS`: comma-separated tags.

Over an HTTP transport a client may narrow, but never widen, that policy with
query parameters (`?tools=a,b`, `?disabled_tools=`, `?tags=`, `?disabled_tags=`)
or the headers `x-mcp-enabled-tools`, `x-mcp-disabled-tools`,
`x-mcp-enabled-tags` and `x-mcp-disabled-tags`. Allow-lists intersect and
deny-lists combine. A malformed filter, or a free-text `q=` filter, exposes
nothing rather than everything.

Separately, the `SECRETSTOOL`, `SYSTOOL`, `AUTHTOOL` and `SSHTOOL` settings
(default `True`) turn whole tool groups on or off.

## Runtime values and secrets

- Supply service endpoints, tenant identifiers, credentials, and model keys
  through environment variables or a mounted secret provider.
- Use non-personal agent aliases and opaque tenant/correlation identifiers.
- Keep developer directories, workstation names, and deployment hostnames out
  of checked-in configuration.
- Bind network transports to an explicitly chosen interface and require the
  deployment's MCP authentication policy before accepting remote traffic.
- Enable optional agent, embedding, evolution, or observability features only
  when their dependencies and backends are configured and healthy.

The checked-in examples use `localhost` for loopback-only development and
`example.invalid` for replaceable network endpoints. Neither value is a
production default.

## TLS trust

Certificate verification is required. For a private certificate authority,
mount a PEM bundle containing the required intermediate and root certificates,
then configure the client environment with `SSL_CERT_FILE` and, for
Requests-compatible clients, `REQUESTS_CA_BUNDLE`. When `uvx` must use the
native platform trust store while resolving packages, set `UV_NATIVE_TLS=true`.

Do not disable verification to work around an incomplete server chain. Keep CA
bundle locations environment-configured and stable for the runtime; never embed
a workstation path or certificate material in MCP configuration.

## Privacy and data governance

The default observability posture is metadata-only. Do not persist prompts,
message bodies, tool inputs/results, document content, raw traces, credentials,
local paths, hostnames, or personal identity unless an approved data contract
explicitly requires it. Keep Langfuse or OTLP content capture disabled unless a
reviewed retention and access policy authorizes it.

When connector ingestion is enabled, each change must carry tenant, ACL,
classification, retention, provenance, and checkpoint/delta metadata. Reject or
quarantine records that cannot satisfy that contract; never silently widen a
tenant scope. Logs and reports should contain counts, status, and opaque
references only.

## Deployment verification

1. Validate the capability bundle and skill metadata against the installed tool
   schemas.
2. Confirm required secrets are present without printing their values.
3. Check the complete TLS chain with certificate verification enabled.
4. Exercise health/readiness and one least-privilege read operation.
5. Confirm traces arrive under the expected opaque tenant/run identifiers and
   contain no captured content.
6. Record only sanitized pass/fail evidence and version identifiers.
