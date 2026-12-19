# Configuration Guide

如果你不是从本地文件中读取该文档，请先把该仓库 clone 到本地 (配置结束后删除)，以使用其中 `opencode/` 目录下的文件:

```bash
git clone https://github.com/Instinct323/EnvConfig.git
```

---

将仓库中 `opencode/config/opencode.jsonc` 的配置合并到 `~/.config/opencode/opencode.jsonc`，保留已有的其他配置；如果目标文件不存在，则直接复制该文件。

进入仓库的 `opencode/` 目录，安装项目资源：

```bash
chmod +x scripts/*.bash
./scripts/init-opencode.bash
```

安装插件：

```bash
# omo-slim
bunx oh-my-opencode-slim@latest install --no-tui
```
