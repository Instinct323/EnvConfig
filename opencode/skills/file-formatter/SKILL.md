---
name: file-formatter
description: Format JSON, JSONC, and YAML files, rounding numbers and compacting nested containers to a requested line width across files, directories, or globs.
---

# File Formatter

Ask the user for decimal precision and maximum line width if not specified. Run from the skill directory:

```bash
uv run --with pyyaml python scripts/format_files.py data 'other/**/*.jsonc' --precision 6 --line-width 80
```

Accepts files, recursive directories, and quoted globs. Only YAML requires PyYAML. Preview by default; add `--in-place` to write. Never redirect output to an input file; batch writes have no rollback or backup.

## Options

- `--precision`: maximum decimal places; remove trailing zeros. Python `float` and `round` may differ from exact decimal rounding.
- `--line-width`: maximum Unicode characters per line, including indentation and punctuation. Compact containers inside out when they fit.
- `--round-keys`: also round YAML float keys and shared alias values; collisions can lose data.

## Limitations

- JSON/JSONC containers may be single-line. Overlong scalars may exceed the width. JSONC with comments keeps its original layout and may exceed the width; numbers are still rounded. Trailing commas and other JSON5 syntax are rejected; duplicate keys are not checked.
- **Before writing YAML, confirm the user accepts data and formatting changes.** PyYAML discards comments and formatting, applies implicit typing, and overwrites duplicate or equal keys. Nonempty mappings remain block-style; lists compact only when nested containers permit. Long scalars or keys may exceed the width. Do not overwrite if preservation is required.
