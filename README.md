# Skill Library (Distilled Public Release)

A self-contained collection of reusable Agent skills distilled from a personal skill library, plus governance tooling.

- Project-bound assets were distilled into generic, reusable skills: concrete project names, personal identities, contact details, host paths, IP addresses, network endpoints, credentials, private caches, and large third-party media/fonts were removed.
- Skills are organized as `skills/<vendor>/<skill-name>/`, each with a standard `SKILL.md`.
- Governance rules: see `agentskill.md`; maintenance scripts: see `tools/`.

## Structure

```text
agentskill.md        Library specification
skills/              Distilled generic skills + sanitized third-party mirrors
tools/               Scan, migrate, and verification scripts
index/INVENTORY.md   Skill index
```

## Verification

Run `python tools/migrate.py --check` from the library root.
