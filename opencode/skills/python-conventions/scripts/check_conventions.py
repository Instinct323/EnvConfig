import argparse
import ast
import tokenize
from pathlib import Path

FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
DOCSTRING_NODES = (ast.Module, ast.ClassDef) + FUNCTION_NODES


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


def _is_none(node):
    """ 判断节点是否为字面量 None。 """
    return isinstance(node, ast.Constant) and node.value is None


def _has_none_union(node):
    """ 判断注解是否包含显式的 PEP 604 None 联合。 """
    if not isinstance(node, ast.BinOp) or not isinstance(node.op, ast.BitOr):
        return False
    return (
        _is_none(node.left) or _is_none(node.right)
        or _has_none_union(node.left) or _has_none_union(node.right)
    )


def rule_main(node, source):
    if isinstance(node, FUNCTION_NODES) and node.name == "main":
        yield node.lineno, '不定义 main 函数，将入口逻辑内联至 if __name__ == "__main__" 下'


def rule_keyword_only(node, source):
    if not isinstance(node, FUNCTION_NODES): return
    for arg in node.args.kwonlyargs:
        yield arg.lineno, "不使用仅关键字参数"


def rule_none_return(node, source):
    if isinstance(node, FUNCTION_NODES) and _is_none(node.returns):
        yield node.returns.lineno, "省略 -> None"


def rule_none_default(node, source):
    if isinstance(node, ast.AnnAssign):
        if _is_none(node.value) and _has_none_union(node.annotation):
            yield node.lineno, "赋值 None 时移除注解中的 | None"
        return

    if not isinstance(node, FUNCTION_NODES): return
    positional = node.args.posonlyargs + node.args.args
    defaults = node.args.defaults
    defaulted_args = positional[len(positional) - len(defaults):]
    pairs = list(zip(defaulted_args, defaults))
    pairs += list(zip(node.args.kwonlyargs, node.args.kw_defaults))
    for arg, default in pairs:
        if _is_none(default) and _has_none_union(arg.annotation):
            yield arg.lineno, "默认 None 时移除注解中的 | None"


def rule_docstring(node, source):
    if not isinstance(node, DOCSTRING_NODES): return
    value = ast.get_docstring(node, clean=False)
    if not value: return
    expression = node.body[0]
    if expression.lineno != expression.end_lineno: return
    text = ast.get_source_segment(source, expression)
    if not (
        text.startswith('""" ') and text.endswith(' """')
        and value.startswith(" ") and value.endswith(" ")
    ):
        yield expression.lineno, '单行 docstring 使用 """ 简述。 """'


def rule_type_checking(node, source):
    if not isinstance(node, ast.If): return
    test = node.test
    direct = isinstance(test, ast.Name) and test.id == "TYPE_CHECKING"
    qualified = (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
        and isinstance(test.value, ast.Name) and test.value.id == "typing"
    )
    if direct or qualified:
        yield node.lineno, "不使用 if TYPE_CHECKING 分支"


def rule_module_docstring(node, source):
    if not isinstance(node, ast.Module) or ast.get_docstring(node, clean=False) is None: return
    for statement in node.body:
        if not isinstance(statement, ast.If): continue
        test = statement.test
        if not isinstance(test, ast.Compare) or len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq): continue
        left, right = test.left, test.comparators[0]
        if (
            isinstance(left, ast.Name) and left.id == "__name__"
            and isinstance(right, ast.Constant) and right.value == "__main__"
        ):
            return
    yield node.body[0].lineno, '仅含顶层 if __name__ == "__main__" 入口的文件允许模块 docstring'


RULES = {
    "PC001": rule_main,
    "PC002": rule_keyword_only,
    "PC003": rule_none_return,
    "PC004": rule_none_default,
    "PC005": rule_docstring,
    "PC006": rule_type_checking,
    "PC007": rule_module_docstring,
}


def check_source(source, filename):
    """ 返回源码中可确定的问题，元素为行号、规则编号和说明。 """
    tree = ast.parse(source, filename=str(filename))
    issues = []
    for node in ast.walk(tree):
        for rule, check in RULES.items():
            issues.extend((line, rule, message) for line, message in check(node, source))
    return sorted(issues)


def check_paths(paths):
    """ 检查文件、递归目录或 glob；返回诊断数，读取及语法错误也计入。 """
    explicit = {Path(path) for path in paths if Path(path).is_file()}
    files = [path for path in resolve_paths(paths) if path.suffix == ".py" or path in explicit]
    if not files:
        print("PC000 未匹配到可检查的 Python 文件")
        return 1

    count = 0
    for path in files:
        try:
            with tokenize.open(path) as stream:
                issues = check_source(stream.read(), path)
        except (OSError, UnicodeError, SyntaxError) as error:
            issues = [(getattr(error, "lineno", None) or 1, "PC000", str(error))]
        for line, rule, message in issues:
            print(f"{path}:{line}: {rule} {message}")
        count += len(issues)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", help="文件、递归检查的目录或带引号的 glob，可指定多个")
    arguments = parser.parse_args()
    raise SystemExit(1 if check_paths(arguments.paths) else 0)
