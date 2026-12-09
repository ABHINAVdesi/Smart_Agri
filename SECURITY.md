# Security review

This is a hackathon-ready local application. The controls below reduce common risks, but they do not replace a deployment review, backups, or a trained and validated crop model.

## Findings and fixes

| Area | Severity | Finding | Fix / remaining boundary |
|---|---|---|---|
| Password storage | High | Plaintext or reversibly encrypted passwords would expose credentials after a database leak. | Passwords use Argon2 hashing; login responses are generic and signup/login are rate-limited per API process. |
| Sessions | High | Reusable bearer tokens in the database or browser-readable auth cookies can enable account takeover. | Random session tokens are stored as SHA-256 digests; cookies are HttpOnly, SameSite=Lax, expire, and are revoked on logout. Set `AUTH_COOKIE_SECURE=true` behind HTTPS. |
| Cross-site requests | High | Cross-origin state changes can abuse a signed-in browser. | Mutations require a CSRF token and an allowlisted request origin; credentialed CORS uses explicit origins. |
| Upload handling | High | Spoofed, oversized, animated, or path-manipulated files can cause code execution, resource exhaustion, or data exposure. | Enforce 5 MB, extension/content agreement, decoded format allowlist, pixel/frame limits, metadata-stripping re-encoding, random filenames, and private storage outside the web root. |
| Scan access | High | A guessed scan identifier could disclose another farmer's private photo. | Scan lookup, image retrieval, retry, and deletion are scoped to the signed-in user. Deletion removes both the database row and its image. |
| Injection and browser scripting | Medium | Unsafe SQL construction or HTML rendering can lead to injection. | SQLAlchemy parameterized ORM queries and React escaped text rendering are used. The Docker web server adds a restrictive CSP and browser security headers. |
| Secrets and transport | High | Committed credentials or cleartext production traffic can expose accounts and data. | Environment-based configuration and example-only secrets; deployment must use HTTPS, a strong secret DB password, and secure cookies. Never commit `.env` files. |
| Distributed load | Medium | In-memory rate limits and local image files do not coordinate across replicas. | Local setup uses one API process. For multiple replicas, move rate limits to Redis and image files to S3-compatible object storage; use PostgreSQL and a managed connection pool. |
| Demo prediction | High for decisions | Color heuristic scores may look authoritative despite not being model confidence. | Every demo result is labeled as illustrative and warns against treatment decisions. Replace it with a trained, validated model before agronomic use. |
| Model bundle | High | Deserializing an untrusted model archive can execute unsafe objects or exhaust resources. | The supplied `.keras` file is size/structure checked, loaded once at startup with `safe_mode=True`, `compile=False`, and no custom objects; input/output dimensions and class mappings are validated. The bundled model is user-supplied; only replace it with a trusted artifact. |
| Dependency advisories | High (fixed) | `pip-audit` initially reported 51 findings affecting Pillow 12.3.0 and setuptools 65.5.0. Pillow included critical image-decoder memory-safety/code-execution issues such as [CVE-2026-112398](https://github.com/python-pillow/Pillow/security/advisories/GHSA-5x8w-8jj5-q52h); Pillow 13.0.0 contains the security fixes. The setuptools version also predated the fix for [GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w). | Raised Pillow to 13.0.0+ and setuptools to 84.1.0+. `pip-audit` now reports no known Python vulnerabilities; `npm audit` reports zero frontend vulnerabilities across the 46-package lockfile. |

## Deployment checklist

- [ ] Serve only over HTTPS and set `AUTH_COOKIE_SECURE=true`.
- [ ] Use a managed PostgreSQL database, strong unique credentials, backups, and restricted network access.
- [ ] Configure exact frontend origins; do not use wildcard credentialed CORS.
- [ ] Store uploads on a persistent private volume or object store; restrict access and plan retention.
- [ ] Configure shared Redis rate limiting before adding API replicas.
- [ ] Keep environment files, database files, and uploads out of source control and public static directories.
- [x] Frontend dependency audit: `npm audit` reported 0 vulnerabilities across 46 dependencies.
- [x] Python dependency audit: `pip-audit` reports no known vulnerabilities after updating Pillow and setuptools.
- [ ] Validate the trained model and recommendations with crop specialists; keep the demo-mode warning until replaced.
- [ ] Add email verification and password reset before public launch.

Email verification and password reset are intentionally not enabled in this hackathon build, per the project requirements.
