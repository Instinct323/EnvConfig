import argparse
import json
import math
import re
import sys
from pathlib import Path

try:
    import yaml
    from yaml import YAMLError
except ImportError:
    yaml = None
    YAMLError = ImportError

NUMBER = r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
TOKEN = re.compile(
    r'(?P<string>"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*")'
    r"|(?P<comment>//[^\r\n]*|/\*.*?\*/)"
    rf"|(?P<number>{NUMBER})|(?P<literal>true|false|null)|(?P<punct>[{{}}\[\],:])|(?P<space>[ \t\r\n]+)",
    re.DOTALL,
)


def nonnegative(value: str) -> int:
    number = int(value)
    if number < 0: raise argparse.ArgumentTypeError("must be a nonnegative integer")
    return number


def resolve_paths(paths: "list[str]") -> "list[Path]":
    """ Resolve files, directories, and glob patterns into a deduplicated file list. """
    files = set()
    for pattern in paths:
        path = Path(pattern)
        root = Path(path.anchor) if path.is_absolute() else Path()
        matches = [path] if path.exists() else root.glob(str(path.relative_to(root)))
        for match in matches:
            if match.is_dir():
                files.update(p for p in match.rglob("*") if p.is_file())
            elif match.is_file():
                files.add(match)
    return sorted(files)


def number_text(value: str, precision: int) -> str:
    if "." not in value and "e" not in value.lower(): return "0" if value == "-0" else value
    number = float(value)
    if not math.isfinite(number): raise ValueError(f"Number exceeds finite float range: {value}")
    rounded = round(number, precision)
    text = f"{rounded:.{precision}f}"
    if "." in text: text = text.rstrip("0").rstrip(".")
    return "0" if rounded == 0 else text


class JsonFormatter:

    def __init__(self, args: argparse.Namespace):
        self.args = args

    def format(self, text: str, jsonc: bool = False) -> str:
        tokens, cleaned, position = [], [], 0
        while position < len(text):
            token = TOKEN.match(text, position)
            if not token: raise ValueError(f"Invalid JSON syntax at character {position + 1}")
            if token.lastgroup == "comment" and not jsonc: raise ValueError("JSON does not support comments; use .jsonc")
            tokens.append(token)
            # Replace comments with spaces only in the validation copy; preserve the source and token separators.
            cleaned.append(" " if token.lastgroup == "comment" else token.group())
            position = token.end()
        json.loads("".join(cleaned))

        # Push closed containers as complete fragments; propagate comment flags to preserve comment layout.
        stack = [{"opening": "", "parts": [], "comment": False}]
        for token in tokens:
            value = token.group()
            if value in ("[", "{"):
                stack.append({"opening": value, "parts": [], "comment": False})
                continue
            if value in ("]", "}"):
                frame = stack.pop()
                value = frame["opening"] + "".join(frame["parts"]) + value
                if frame["opening"] == "[" and not frame["comment"]:
                    value = self.array(frame["parts"], len(stack) - 1)
                stack[-1]["comment"] |= frame["comment"]
            elif token.lastgroup == "number":
                value = number_text(value, self.args.precision)
            elif token.lastgroup == "comment":
                stack[-1]["comment"] = True
            stack[-1]["parts"].append(value)
        return "".join(stack[0]["parts"])

    def array(self, parts: list, depth: int) -> str:
        entries = [[]]
        for part in parts:
            if part == ",":
                entries.append([])
            else:
                entries[-1].append(part)
        entries = ["".join(entry).strip() for entry in entries]
        if entries == [""]: return "[]"
        if len(entries) <= self.args.inline_list_length and all("\n" not in entry and "\r" not in entry for entry in entries):
            return "[" + ", ".join(entries) + "]"
        indentation = "  " * depth
        return "[\n" + indentation + "  " + (",\n" + indentation + "  ").join(entries) + "\n" + indentation + "]"


class YamlFormatter:
    
    def __init__(self, args: argparse.Namespace):
        self.args = args

    def format(self, text: str) -> str:
        if yaml is None: raise ValueError("YAML requires PyYAML; install PyYAML or run with uv run --with pyyaml python")
        documents = list(yaml.safe_load_all(text))
        key_ids, visited = set(), set()

        def collect_keys(value):
            if not isinstance(value, (dict, list)) or id(value) in visited: return
            visited.add(id(value))
            if isinstance(value, dict): key_ids.update(id(key) for key in value)
            for child in value.values() if isinstance(value, dict) else value: collect_keys(child)

        if not self.args.round_keys:
            for document in documents: collect_keys(document)

        class Dumper(yaml.SafeDumper):
            pass

        def represent_float(dumper, value):
            if id(value) in key_ids or not math.isfinite(value): return yaml.SafeDumper.represent_float(dumper, value)
            formatted = number_text(repr(value), self.args.precision)
            tag = "float" if "." in formatted else "int"
            return dumper.represent_scalar("tag:yaml.org,2002:" + tag, formatted)

        def represent_list(dumper, value):
            node = yaml.SafeDumper.represent_list(dumper, value)
            node.flow_style = len(value) <= self.args.inline_list_length
            return node

        Dumper.add_representer(float, represent_float)
        Dumper.add_representer(list, represent_list)
        return yaml.dump_all(documents, Dumper=Dumper, allow_unicode=True, sort_keys=False, default_flow_style=False, width=sys.maxsize)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Format JSON/JSONC/YAML files from files, directories, and glob patterns")
    parser.add_argument("paths", nargs="+", help="one or more files, directories, or quoted glob patterns; directories are recursive")
    parser.add_argument("--precision", type=nonnegative, required=True, help="maximum decimal places; round half to even")
    parser.add_argument("--inline-list-length", type=nonnegative, required=True, help="maximum elements per inline list, not characters")
    parser.add_argument("--in-place", action="store_true", help="overwrite files; default: print to standard output")
    parser.add_argument("--round-keys", action="store_true", help="also round YAML float keys; default: preserve keys and shared alias values")
    args = parser.parse_args()
    json_formatter, yaml_formatter = JsonFormatter(args), YamlFormatter(args)
    formatters = {
        ".json": json_formatter.format,
        ".jsonc": lambda text: json_formatter.format(text, jsonc=True),
        ".yaml": yaml_formatter.format,
        ".yml": yaml_formatter.format,
    }
    try:
        files = []
        for file in resolve_paths(args.paths):
            formatter = formatters.get(file.suffix.lower())
            if formatter: files.append((file, formatter))
        if not files: parser.exit(1, f"No supported files matched: {', '.join(args.paths)}\n")
        for file, formatter in files:
            result = formatter(file.read_text(encoding="utf-8"))
            if args.in_place:
                file.write_bytes(result.encode("utf-8"))
            else:
                if len(files) > 1: print(f"===== {file} =====")
                sys.stdout.write(result)
    except (OSError, ValueError, ArithmeticError, YAMLError) as error:
        parser.exit(1, f"Formatting failed: {error}\n")
