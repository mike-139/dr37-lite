# Security of DR-37 Lite

English | [Deutsch](sicherheit.de.md)

Status: 0.3.9. This page describes what was checked and what was not. It is not a certification and not proof of
conformity. The BSI (German Federal Office for Information Security) certifies products only in its own procedures,
and DR-37 Lite does not go through any.

## 1. Vulnerabilities in dependencies (CVE)

- Only one dependency is shipped: `beautifulsoup4` (with `soupsieve`). Everything else is provided by Home Assistant.
- `requirements.txt` contains these packages with hashes. CI checks them on every push and weekly with `pip-audit`.
  A finding makes the run fail.
- `requirements-test.txt` is only the test environment (Home Assistant 2026.10 on Python 3.14, with hashes). It is
  checked as well, but a finding there is a note, not a failure: these packages are not shipped. Home Assistant pins
  Pillow to a version with known vulnerabilities; `requirements-test-ersatz.txt` forces a newer version in the test
  runs. Reports about `orjson` remain open because no fixed version exists yet (as of 2026-12-11). In operation,
  Home Assistant runs with its own packages, so keep it up to date.
- Dependabot reports updates for pip and GitHub Actions weekly.

## 2. Cryptography (BSI TR-02102-2, TLS)

TR-02102-2 (edition 2026-01) prefers TLS 1.3 and allows TLS 1.2 only for a limited time. Implementation:

| Point | Implementation | Check |
|---|---|---|
| Encrypted only | Only `https://`, also on redirects (each one is checked again) | `tests/test_netzschutz.py` |
| Minimum version | TLS 1.2, TLS 1.3 is offered and preferred | `tests/test_tls.py` |
| Certificate | Certificate and host name are always verified, no way to switch it off in the code | `tests/test_tls.py` |
| Cipher suites | Default list of Home Assistant, not changed by DR-37 Lite | not checked separately |

Limits: The cipher suites are determined by Home Assistant with the Python/OpenSSL version of your system. Whether
every negotiated suite meets TR-02102-2 depends on that and on the server on the other side. This is not proven
here. Lite does not implement any post-quantum requirement itself.

## 3. Checklist for secure software development (topics of module CON.8)

I could not retrieve the official requirements list of CON.8. The points below are therefore my own checklist on the
usual topics of the module, without requirement numbers. No fulfillment of the module is claimed.

| Topic | Status |
|---|---|
| Version control with traceable history | Yes (Git, GitHub) |
| Automated tests on every push | Yes (tests, hassfest, HACS validation) |
| Dependencies pinned and checked | Yes (hashes, pip-audit, Dependabot) |
| Input validation | Yes (address format, name resolution, public targets only) |
| Protection against access to the own network (SSRF) | Yes (private, local and link-local targets blocked, also after redirects) |
| Limits on size, time, redirects | Yes (page 5 MB, image 3 MB, 30 s, 5 redirects) |
| Product image | Same checks as the page (public https targets only, every redirect individually), only image types without scripts (no SVG) |
| History | Only reads the history of its own price sensor from the recorder, no write access, no outgoing connection |
| Diagnostics download | Address, product name, image address and notification services redacted |
| No credentials stored | Yes (Lite signs in nowhere) |
| Error handling without data leaks | Yes (messages contain no page content) |
| Review by a second person | No (single developer) |
| Threat analysis | Only this section, no formal analysis |
| Static code analysis (SAST) | No |
| Signed releases | No |

## Reporting vulnerabilities

See `SECURITY.md`.
