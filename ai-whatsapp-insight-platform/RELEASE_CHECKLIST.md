# Release Checklist

Use this checklist before publishing or updating the repository on GitHub.

## Repository Hygiene

- [x] Ignore Python bytecode caches and test/runtime cache directories.
- [x] Ignore frontend build artifacts. `npm run build` regenerates `frontend/dist/` and `frontend/*.tsbuildinfo`; both are ignored.
- [x] Keep current runnable project directories intact.
- [x] Ignore local virtual environments, dependency folders, uploads, databases, generated reports, and `.env`.
- [x] Add `.env.example` with placeholders only.

## Documentation

- [x] Add or refresh `README.md`.
- [x] Add `LICENSE`.
- [x] Add `.env.example`.
- [x] Add `CHANGELOG.md`.
- [x] Add `RELEASE_CHECKLIST.md`.

## Security Review

- [x] Search source files for common secret names and token patterns.
- [x] Remove real `.env` from the repository working tree.
- [x] Confirm uploaded data and local database folders are ignored.

## Verification

- [ ] `cd frontend && npm install`. Blocked by Windows `EPERM` on `frontend/package-lock.json`; elevated retry was not approved by the local permission reviewer.
- [x] `cd frontend && npm run build`
- [x] Backend health/API endpoint responds locally.

## Manual GitHub Review

- [ ] Review `git status --short` before commit.
- [ ] Confirm no private WhatsApp exports, generated reports, local databases, or provider keys are staged.
- [ ] Confirm the selected license is acceptable for the project.
