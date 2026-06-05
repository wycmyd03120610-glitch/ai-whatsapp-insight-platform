# Release Checklist

Use this checklist before publishing the repository to GitHub.

## Repository Hygiene

- [ ] Remove Python bytecode caches and test/runtime cache directories. Text-safe cleanup completed; binary `.pyc` deletion is blocked by local delete permission review.
- [ ] Remove frontend build artifacts from the working tree. `npm run build` regenerated `frontend/dist/` and `frontend/*.tsbuildinfo`; both are ignored.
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
- [ ] Backend imports successfully. Current backend `.venv` points at a missing WindowsApps Python base for new processes.
- [x] Backend health/API endpoint responds locally.

## Manual GitHub Review

- [ ] Review `git status --short` before the first commit.
- [ ] Confirm no private WhatsApp exports, generated reports, local databases, or provider keys are staged.
- [ ] Confirm the selected license is acceptable for the project.
