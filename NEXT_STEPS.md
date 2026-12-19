# AI Study Pal V2 ? Next Steps & Handover

**Active branch:** fix/core-correctness
**Phase 2 backup:** backup-before-testing-infrastructure at 313b57b
**Prior glass UI baseline:** ui-glass-redesign at b8a5f81

## Current state

Core correctness fixes and testing infrastructure are implemented locally. Read DEVELOPMENT_PROGRESS.md for measured test results and README.md for commands and architecture. Retain the glassmorphism design, existing routes, local-first functionality, user ownership checks, CSRF and persisted consent.

## Remaining work

1. Maintain the verified mobile Lighthouse scores and monitor the remaining dashboard LCP and network dependency chain. Continue using the repeatable Lighthouse script and isolated browser suite; preserve visual quality and animations.
2. Keep the PostgreSQL integration and E2E runs on fresh dedicated test databases. Verify any later migrations against existing synthetic records before considering the user's own data.
3. In a Docker-enabled environment, verify full container startup, migrations, readiness, shared rate-limit storage, backup and restoration.
4. Consider the previously audited academic accuracy and interface refinements only when requested. Maintain source-grounded offline behavior and honest scoring labels.
5. Review local changes with the user. Pushes, merges and deployments require explicit user instruction.

## Verification entry points

- Backend: python -m pytest -v
- PostgreSQL: set STUDY_PAL_TEST_POSTGRES_URL to a fresh dedicated test database before the backend suite.
- Frontend: npm run lint; npm run test; npm run build
- Browser: npm run test:e2e (optional fresh STUDY_PAL_E2E_POSTGRES_URL)
- Performance: npm run test:performance

See README.md for the isolation requirements, environment variables and local setup details.
