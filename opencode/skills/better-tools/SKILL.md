---
name: better-tools
description: Discover and set up specialized tools when needed. Covers World Labs Atlas for 3D scenes, novel views, camera-path videos and Gaussian splats; Remotion for programmatic video creation with React; Windows-MCP for Windows desktop automation; and MCP integrations for installed apps such as ArtCraft and Zotero or services such as arXiv and paper-search. Use for these tools or when configuring an OpenCode MCP integration.
---

# Better Tools

Set up requested integrations using their current documentation and OpenCode's current configuration.

| Tool | Purpose and setup |
| --- | --- |
| ArtCraft | Connect installed apps through MCP. |
| [arXiv MCP](https://github.com/blazickjp/arxiv-mcp-server) | Search, download and read papers, access LaTeX source, export citations, and subscribe to research topics. |
| [paper-search MCP](https://github.com/openags/paper-search-mcp) | Search 20+ scholarly sources, find open-access versions (including Unpaywall fallback), and download/read papers outside Zotero. Requires an Unpaywall email in `~/.config/paper-search-mcp/.env`; install from GitHub main or pin `mcp<2`, and set `use_scihub=false` explicitly when using fallback. |
| [Remotion](https://www.remotion.dev/docs/) | Compose, preview, and render videos with React. Start a new project with `npx create-video@latest`. |
| [Windows-MCP](https://github.com/CursorTouch/Windows-MCP) | Inspect and interact with the Windows desktop and apps. Run `uvx windows-mcp serve` on Windows to start the MCP server over stdio. |
| [World Labs Atlas](https://docs.atlas.worldlabs.ai/quickstart.md) | Generate and edit 3D scenes and novel views, render camera-path videos, and reconstruct Gaussian splats from text or images. Follow the coding-agent setup instructions; run requests only as required by the user's task. |
| Zotero | Connect through MCP. |
