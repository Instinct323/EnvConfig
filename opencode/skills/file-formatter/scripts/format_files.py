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


def positive(value: str) -> int:
    number = int(value)
    if number <= 0: raise argparse.ArgumentTypeError("must be a positive integer")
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
        tokens, has_comments, position = [], False, 0
        while position < len(text):
            token = TOKEN.match(text, position)
            if not token: raise ValueError(f"Invalid JSON syntax at character {position + 1}")
            if token.lastgroup == "comment":
                if not jsonc: raise ValueError("JSON does not support comments; use .jsonc")
                has_comments = True
            tokens.append(token)
            position = token.end()
        # Only comment-bearing inputs need a validation copy; each comment becomes one space.
        json.loads("".join(" " if token.lastgroup == "comment" else token.group() for token in tokens) if has_comments else text)

        # Preserve comment-bearing JSONC layouts rather than risk moving line comments.
        if has_comments:
            return "".join(number_text(token.group(), self.args.precision) if token.lastgroup == "number" else token.group() for token in tokens)

        stack = [{"opening": "", "entries": [[]]}]
        for token in tokens:
            if token.lastgroup == "space": continue
            value = token.group()
            if value in ("[", "{"):
                stack.append({"opening": value, "entries": [[]]})
                continue
            if value == ",":
                stack[-1]["entries"].append([])
                continue
            if value in ("]", "}"):
                frame = stack.pop()
                if frame["entries"] == [[]]: frame["entries"] = []
                flat_entries = []
                for entry in frame["entries"]:
                    parts = [part["flat"] if isinstance(part, dict) else ": " if part == ":" else part for part in entry]
                    flat_entries.append("".join(parts))
                frame["flat"] = frame["opening"] + ", ".join(flat_entries) + value
                value = frame
            elif token.lastgroup == "number":
                value = number_text(value, self.args.precision)
            stack[-1]["entries"][-1].append(value)
        return self.render(stack[0]["entries"][0][0], 0, "", "") + ("\n" if text.endswith("\n") else "")

    def render(self, value, level: int, prefix: str, suffix: str) -> str:
        indentation = "  " * level
        flat = value["flat"] if isinstance(value, dict) else value
        line = prefix + flat + suffix
        if len(line) <= self.args.line_width: return line
        container = isinstance(value, dict) and bool(value["entries"])
        if prefix != indentation and (not container or len(prefix + value["opening"]) > self.args.line_width):
            return prefix.rstrip() + "\n" + self.render(value, level + 1, indentation + "  ", suffix)
        if not container: return line
        lines = [prefix + value["opening"]]
        for index, entry in enumerate(value["entries"]):
            key = entry[0] + ": " if value["opening"] == "{" else ""
            comma = "," if index + 1 < len(value["entries"]) else ""
            lines.append(self.render(entry[-1], level + 1, indentation + "  " + key, comma))
        lines.append(indentation + ("}" if value["opening"] == "{" else "]") + suffix)
        return "\n".join(lines)


class YamlFormatter:

    def __init__(self, args: argparse.Namespace):
        self.args = args

    def format(self, text: str) -> str:
        if yaml is None: raise ValueError("YAML requires PyYAML; install PyYAML or run with uv run --with pyyaml python")
        documents = list(yaml.safe_load_all(text))
        key_ids, key_visited = set(), set()

        def collect_keys(value):
            if not isinstance(value, (dict, list)) or id(value) in key_visited: return
            key_visited.add(id(value))
            if isinstance(value, dict): key_ids.update(id(key) for key in value if isinstance(key, float))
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

        Dumper.add_representer(float, represent_float)
        nodes = [
            Dumper(None, sort_keys=False, default_flow_style=False).represent_data(document)
            for document in documents
        ]
        candidates, node_visited = [], set()

        def visit(node):
            if isinstance(node, yaml.ScalarNode) or id(node) in node_visited: return
            node_visited.add(id(node))
            children = [child for pair in node.value for child in pair] if isinstance(node, yaml.MappingNode) else node.value
            for child in children: visit(child)
            if isinstance(node, yaml.SequenceNode) and node.value: candidates.append(node)

        for node in nodes: visit(node)

        def emit() -> str:
            return yaml.serialize_all(nodes, Dumper=Dumper, allow_unicode=True, width=sys.maxsize)

        output = emit()
        unavoidable = {line for line in output.splitlines() if len(line) > self.args.line_width}
        for node in candidates:
            if any(isinstance(child, (yaml.MappingNode, yaml.SequenceNode)) and child.value and not child.flow_style for child in node.value):
                continue
            node.flow_style = True
            candidate = emit()
            if all(len(line) <= self.args.line_width or line in unavoidable for line in candidate.splitlines()):
                output = candidate
            else:
                node.flow_style = False
        return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Format JSON/JSONC/YAML files from files, directories, and glob patterns")
    parser.add_argument("paths", nargs="+", help="one or more files, directories, or quoted glob patterns; directories are recursive")
    parser.add_argument("--precision", type=nonnegative, required=True, help="maximum decimal places; round half to even")
    parser.add_argument("--line-width", type=positive, required=True, help="maximum Unicode characters per line, including indentation")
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
