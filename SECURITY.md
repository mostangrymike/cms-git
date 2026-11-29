# Security Policy

## Supported versions
`cms-git` is experimental/research software under active development. Only the latest code on the default branch is supported with fixes on a best-effort basis.

## Reporting a vulnerability
Please **do not** open a public issue for a suspected security vulnerability.

- Use **GitHub Private Vulnerability Reporting / Security Advisories** for this repository if enabled.
- If private reporting is not available, contact the maintainer privately via GitHub with a clear description, impact, and reproduction steps.

Include (where possible): affected component/file, target environment (z/VM/CMS/Hercules/bridge path), steps to reproduce, and any relevant logs **with secrets redacted** (tokens, `GHCRED` material, passwords, authorization headers).

## Credential handling

`GHCRED` stores tokens or passwords as plaintext CMS records on the selected
repository minidisk. Repository backups and minidisk copies therefore include
those credentials. CP link/access controls are the only implemented boundary.
CMS `ERASE` is not a secure wipe.

The client sends HTTP Basic authorization as plaintext to the configured TLS
bridge. The bridge terminates TLS and is inside the credential trust boundary.
Native guest TLS and encrypted `GHCRED` storage are not implemented. Base64,
XOR, hashing, or other ad-hoc encoding must not be treated as encryption.

Until a vetted credential service or encryption library is integrated:

- Use a dedicated, access-restricted credential minidisk when operational
  policy permits it, and exclude it from repository backups.
- Prefer bridge-side credential injection over copying tokens into every
  repository minidisk.
- Use least-privilege, short-lived tokens. Rotate them after suspected exposure.
- Never print authorization headers, `GHCRED`, tokens, or passwords in logs,
  issues, tests, screenshots, or commits.
- Remove exposed credentials from the service as well as the local filesystem.

## Transport update safety

Push force-with-lease compares the expected old object ID with a fresh remote
advertisement before bypassing fast-forward policy. Remote deletion requires
the advertised `delete-refs` capability and sends the advertised old ID with a
zero target. Tracking refs change only after exact ref acceptance.

Fetch prune removes only stale remote-tracking refs for a successfully fetched
remote. It never deletes local branches, tags, or objects.

## Scope notes
- `cms-git` interacts with remote Git services over HTTP(S), often through a
  local TLS bridge. Protect credential files and never commit them.
- Treat target validation claims carefully: host/CI guards are not the same as
  CMS target proof.
