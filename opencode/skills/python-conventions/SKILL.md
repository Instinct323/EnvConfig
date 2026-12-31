---
name: python-conventions
description: 编写、修改或审查 Python 代码时使用，检查用户编程约定和 Ruff；无仓库配置时使用附带配置，按用户要求初始化 Ruff。
---

# Python 约定检查

遵循适用的 `AGENTS.md` 和项目配置；不为风格改变行为。

## 检查清单

- [ ] brief: 入口逻辑直接写在 `if __name__ == "__main__"` 下
- [ ] brief: 修复未解析的引用（unresolved reference），`optimizer` 除外
- [ ] brief: 不定义新的异常类型，而是使用内置的、第三方库的
- [ ] brief: 可选依赖的类型注解使用字符串前向引用；不单为消除静态检查错误引入 `Protocol`，也不在运行时改写 `__annotations__`
- [ ] brief: 独立的简短 `if` 若仅含一条简单语句，保持 `if condition: statement` 单行形式；含 `elif` 或 `else` 的条件分支全部使用多行形式
- [ ] comment: 多行 docstring 使用 Sphinx 风格；说明参数用 `:param name:`，说明返回值用 `:return:`
- [ ] package: 保留 stub package 提示，忽略 `pandas`、`scipy`
- [ ] package: 仅在用户明确要求时使用 `try-except` 导入依赖；导入失败时，跳过或赋值为 `None`
- [ ] test: 新增 Python 测试放在 `test/`，优先使用 pytest；已有项目遵循其测试框架
- [ ] style: 长代码按逻辑分块，块之间用空行分隔，每块至少 3 行
- [ ] style: 将 `object`、`type` 字符化时提供 `__str__`、`__repr__` 或 `__format__`
- [ ] style: `dataclass` 不使用 `eq=False`、`repr=False` 等参数；运行时创建的实例属性无需预先声明

## 脚本检查

1. 检查 Python 约定：

```bash
python <skill-dir>/scripts/check_conventions.py src 'tools/**/*.py' script.py
```

支持多个文件、目录和 glob；glob 需加引号，目录递归检查仅限 `.py` 文件。不读取 ignore 配置，建议指定源码目录。脚本不覆盖所有规则，需结合人工检查和 Ruff。

2. 在目标 Git 仓库根运行 Ruff。检查整个仓库的 `ruff.toml`、`.ruff.toml` 和 `pyproject.toml` 中的 Ruff 配置（包括子项目，不含本技能附件）；有配置时遵循项目配置，无配置时使用本技能附件：

```bash
ruff check <paths>
ruff check --config <skill-dir>/assets/ruff.toml <paths>
```

仅在用户要求初始化 Ruff 且仓库无相关配置时，将附件复制到仓库根；不覆盖已有配置。

规则及脚本覆盖范围：

- `PC001`：不定义 `main` 函数。
- `PC002`：禁止仅关键字参数；不检查 lambda。
- `PC003`：省略 `-> None`。
- `PC004`：参数默认值、变量或属性（含模块、类、局部、实例属性及 dataclass 字段的 `AnnAssign`）显式赋值为字面量 `None` 时，使用 `<target>: <type> = None` 代替 `<target>: <type> | None = None`。检查 `|` 联合链中的显式 `None`，每个参数或赋值仅报告一次；不检查无默认值、无赋值或非 `None` 值，不解析字符串注解、别名、`Optional` 或 `field(default=None)`。
- `PC005`：单行 docstring 写成 `""" 简述。 """`；仅检查非空 docstring。
- `PC006`：不使用 `if TYPE_CHECKING` 分支；检查 `TYPE_CHECKING` 和 `typing.TYPE_CHECKING`，别名或名称遮蔽需人工确认。
- `PC007`：仅含顶层 `if __name__ == "__main__"` 入口的文件允许模块 docstring；检查标准等值判断，单双引号均可。函数、类 docstring 不受此规则限制，仍按 `PC005` 检查格式。

## 结果

仅审查时不修改文件；报告问题位置、规则和建议，以及失败或未核验的检查。
