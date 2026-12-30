---
name: file-formatter
description: Format JSON, JSONC, and YAML files, adjusting decimal precision and list layout across files, directories, or globs.
---

# File Formatter

Ask the user for decimal precision and maximum inline list length if not specified. Run from the skill directory:

```bash
uv run --with pyyaml python scripts/format_files.py data 'other/**/*.jsonc' --precision 6 --inline-list-length 4
```

Accepts multiple files, directories, or quoted globs; directories are recursive. Only YAML needs PyYAML; JSON/JSONC can run with Python alone. The default is preview; add `--in-place` to write. Never redirect output to an input file. Batch writes are not transactional and have no automatic backup.

## Options

- `--precision`: maximum decimal places, with trailing zeros removed. Uses `float` and `round`; binary rounding may differ from exact decimal rounding.
- `--inline-list-length`: maximum direct element count for inline lists. Comments or nested structures may affect layout.
- `--round-keys`: also round YAML float keys and shared alias values; collisions can cause data loss.

## Limitations

- **Before writing YAML, confirm the user accepts data and formatting changes.** PyYAML discards comments and original formatting, applies its own implicit typing, and overwrites duplicate or equal keys. Do not overwrite if preservation is required.
- JSONC preserves comments but rejects trailing commas. JSON/JSONC does not check for duplicate keys or support other JSON5 syntax.
