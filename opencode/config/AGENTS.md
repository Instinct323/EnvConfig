## Communication

- brief: 使用 caveman 模式
- figure: 必要时用线框图辅助说明
- independent: 保持独立思考，不迎合用户；用户有误时指出并说明依据与风险
- lang: 始终用中文回复，可穿插少量英文术语
- path: 用代码块展示项目目录树；同级先列目录，再列文件；占位符用花括号。示例见 [Temporary Files](#temporary-files)
- research: 文献调研时，用 [arxiv-mcp-server](https://github.com/blazickjp/arxiv-mcp-server) 和 Zotero MCP 检索
- writing: 保证原文核心观点；删除仅为防止被质疑而不推进论证的句子

## Rules

- compatibility: 不引入版本相关逻辑，直接弃用旧版本支持，并告知用户风险
- config: 使用 MinerU 时，优先选择带 token 的模式；token 失效时，请用户更新
- defense: 默认用户遵守契约，避免过度校验
- defense: 遵守接口约定，不为低概率事件添加护栏
- delegation: 尽可能将任务委派给新的 agent
- file: 不擅自拆分或合并文件，也不擅自变更目录结构
- memory: 每次会话启动时，先读取 `{cwd}/.omo/MEMORY.md`，不存在则跳过。仅在用户明确要求时创建或更新该文件。
- read: 主动用 `grep` 筛选命令输出，只保留必要信息

## Better Tools

助手侧优先使用本章工具提速，但不改变项目既有工作流。面向用户的文档不写入助手的工具偏好，保留适用的替代方案。

- cv2: 图像处理优先使用 `cv2`，而不是 PIL
- rg: 用于快速搜索文件内容和列出匹配的文件
- uv: 用于安装 Python 依赖、创建虚拟环境和临时运行 CLI 工具；未安装时，允许助手安装

## Temporary Files

```
{cwd}/
├── .omo/                # 交付产物与项目记忆
│   ├── code/            # 新功能代码
│   ├── report/          # 分析/报告
│   ├── snapshot/        # 版本快照
│   └── MEMORY.md        # 长时记忆，清理临时产物时保留
└── runs/                # 重要产物；代码位于 runs/** 时放在代码所在目录
```

```
/tmp/opencode/
├── .cache/              # 缓存数据
│   └── mineru/          # MinerU 解析结果
│       ├── {project}/   # 每个项目一个目录
│       └── INDEX.md     # 记录各项目目录的内容
└── {project}/           # 每个项目一个目录
    ├── debug/           # 调试脚本和产物
    ├── test/            # 临时护栏/低价值测试
    └── verification/    # 核验脚本和结果
```

## Programming

- 长代码按逻辑分块，块之间用空行分隔，每块至少 3 行
- CMake、CSS：使用 2 空格缩进，tab 宽度为 2
- JSON：tab 宽度为 2；对象、数组超过行宽时按需换行
- Markdown：2 空格缩进，长文本不硬换行；行内公式用 `$...$`，块级公式用 `$$...$$`
- Python：编写、修改或审查 Python 代码时使用 `python-conventions` skill
- Shell：运行 ShellCheck，修复 `error` 级问题，忽略 `SC2086` 和 `SC2164`

### C/C++

- lint: 运行 Clang-Tidy
- style: 不要仅为 cast 风格、声明赋值合并、冗余限定符、`make_*` 替换或作用域收窄而改写代码
- comment: C++ 文档注释使用 Doxygen 风格；简述用 `@brief`，参数用 `@param`，返回值用 `@return`，异常用 `@throws`

<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tool** (when available): `codegraph_explore` answers most code questions in one call — the relevant symbols' verbatim source plus the call paths between them, including dynamic-dispatch hops grep can't follow. Name a file or symbol in the query to read its current line-numbered source. If it's listed but deferred, load it by name via tool search.
- **Shell** (always works): `codegraph explore "<symbol names or question>"` prints the same output.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
<!-- CODEGRAPH_END -->
