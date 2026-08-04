---
name: codex-deepseek-vision
description: Configure OpenAI Codex CLI to use DeepSeek models (deepseek-v4-flash / deepseek-v4-pro) with image recognition via Zhipu GLM-4V. Use for: switch codex model, codex deepseek, codex image recognition, codex 识图, codex 换模型, configure codex provider, add vision to codex.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
metadata:
  author: fzp15
  os: windows
  codex_version: ">=0.144.0"
  deepseek_models: [deepseek-v4-flash, deepseek-v4-pro]
---

# Codex DeepSeek Setup

将 OpenAI Codex CLI 的模型从 GPT 切换为 DeepSeek，并添加智谱 GLM-4V 图片识别能力。

## 适用场景

- Codex 左下角显示 "deepseek" 但问它"你是什么模型"它说 GPT
- 需要 Codex 能识别图片角色/场景/内容
- 需要从 GPT 切换到 DeepSeek 模型
- 纯文本模型（如 deepseek-v4-flash）需要外挂视觉能力

## 核心原理

Codex 的模型行为由两个关键文件控制：

| 文件 | 作用 |
|------|------|
| `~/.codex/config.toml` | 主配置：provider、model、API key、endpoint |
| `~/.codex/models.json` | 模型定义：系统提示词、能力声明、工具权限 |

**常见踩坑**：只改 `config.toml` 里的 `model_provider` 和 `model` 不够，`models.json` 里的 `instructions_template` 和 `base_instructions` 会硬编码模型身份。如果你不更新它们，DeepSeek 会照着系统提示词说自己是 GPT-5。

另外，`models.json` 里的 `input_modalities` 控制 Codex 是否向模型暴露图片数据。纯文本模型默认只有 `["text"]`，Codex 会直接阻断所有图片工具。

## 操作步骤

### 步骤 1：配置 API 和 Provider

编辑 `~/.codex/config.toml`：

```toml
model_provider = "deepseek"
model = "deepseek-v4-flash"
model_reasoning_effort = "high"
model_catalog_json = "C:/Users/<username>/.codex/models.json"

[model_providers.deepseek]
name = "deepseek"
base_url = "https://api.deepseek.com/v1"
wire_api = "responses"
experimental_bearer_token = "sk-your-deepseek-api-key"
```

重点：
- `base_url` **必须**带 `/v1`，只写 `https://api.deepseek.com/` 会导致 API 路径拼接错误
- `experimental_bearer_token` 取代 `auth.json` 里的 OpenAI key

### 步骤 2：修复模型身份声明

`models.json` 里每个模型的 `instructions_template` 和 `base_instructions` 开头都有身份声明。必须把 "based on GPT-5" 改成 "based on DeepSeek-V4-Flash"：

```json
"instructions_template": "You are Codex, an agent based on DeepSeek-V4-Flash..."
```

**关键**：`instructions_template` 和 `base_instructions` 都要改，`replace_all` 确保不遗漏。

### 步骤 3：添加图片识别指令

在 `base_instructions` 最开头插入图片处理规则：

```
# CRITICAL: Image Handling
You are TEXT-ONLY — you cannot see images natively. When a user shares an image,
you MUST immediately identify the image file path and run:
`python C:/Users/<username>/.codex/scripts/describe_image.py "<path>"`
Then use the output to answer. NEVER say you can't see an image.
```

同时在 Rules 部分（`# Rules for getting work done` 后面）加入详细的识别流程。

### 步骤 4：启用图像模态

把 `models.json` 里每个模型的 `input_modalities` 从 `["text"]` 改为 `["text", "image"]`，`supports_image_detail_original` 改为 `true`。

这不会让 DeepSeek 直接接收图片数据，而是**骗过 Codex 的图像阻断机制**，让 Codex 不再禁用图片相关工具。

### 步骤 5：部署 describe_image 脚本

复制 `scripts/describe_image.py` 到 `~/.codex/scripts/`，确保 Codex 的 shell 能调用它。

脚本功能：
- 接收本地图片路径，base64 编码后发智谱 GLM-4.6V-Flash API
- 自动降级：429 限流时切换备用模型 (glm-4v → GLM-4V-Plus)
- 零外部依赖，仅用 Python 标准库

### 步骤 6：创建 MCP 插件（可选但推荐）

在 `~/.codex/plugins/cache/local/zhipu-vision/` 下创建插件：

`.codex-plugin/plugin.json`：
```json
{
  "name": "zhipu-vision",
  "version": "1.0.0",
  "description": "智谱 GLM-4V 图片识别",
  "mcpServers": "./.mcp.json",
  "interface": {
    "displayName": "智谱识图",
    "category": "AI Tools",
    "capabilities": ["Read"]
  }
}
```

`.mcp.json`：
```json
{
  "mcpServers": {
    "zhipu-vision": {
      "command": "<node-path>",
      "args": ["<path-to>/zhipu-vision-mcp/index.js"],
      "env": {
        "ZHIPU_API_KEY": "<your-zhipu-api-key>",
        "ZHIPU_MODELS": "GLM-4.6V-Flash,glm-4v,GLM-4V-Plus"
      }
    }
  }
}
```

`config.toml` 中注册：`[plugins."zhipu-vision@local"]` 并 `enabled = true`。

### 步骤 7：放行 Python 执行

在 `~/.codex/rules/default.rules` 添加：
```
prefix_rule(pattern=["python", "python3", "python.exe"], decision="allow")
```

### 步骤 8：验证

**重要**：修改 `models.json` 后，旧会话不会自动加载新配置。必须：
1. 完全退出 Codex
2. 重新打开
3. **新建一个对话/项目**（不要继续旧会话）

测试方法：发送一张图片，观察模型是否自动调用 `describe_image` 工具或 Python 脚本。

## 常见问题

| 现象 | 根因 | 解决 |
|------|------|------|
| 模型说自己是 GPT | `models.json` 里 `base_instructions` 没改 | 搜索 "GPT-5" 替换为 "DeepSeek-V4-Flash" |
| 模型说"看不到图片" | `input_modalities` 只有 `["text"]` | 改为 `["text", "image"]` |
| 改完配置不生效 | 旧会话缓存了启动时的配置 | 新建对话，不要继续旧会话 |
| base_url 路径错误 | 缺少 `/v1` | 写 `https://api.deepseek.com/v1` |
| describe_image 403 | ZHIPU_API_KEY 错误或过期 | 检查 `.mcp.json` 和 Python 脚本中的 key |
| MCP 插件未加载 | Codex 可能不支持本地 MCP 插件 | 用 Python 脚本兜底，模型可直接运行 |

## 文件清单

```
~/.codex/
├── config.toml              # 主配置 (provider + plugin 注册)
├── models.json              # 模型定义 (提示词 + 能力声明)
├── rules/default.rules      # 放行 python 执行
├── scripts/
│   └── describe_image.py    # 智谱识图脚本 (兜底)
├── plugins/cache/local/
│   └── zhipu-vision/        # MCP 插件
│       ├── .codex-plugin/plugin.json
│       └── .mcp.json
└── .mcp.json                # 根级 MCP 配置 (备用)
```

## 前置依赖

- **DeepSeek API Key**: https://platform.deepseek.com/ 获取
- **智谱 API Key**: https://open.bigmodel.cn/ 获取 (GLM-4.6V-Flash 免费额度)
- **Python 3.x**: 已在 PATH 中 (用于 `describe_image.py`)
- **Node.js**: 可选，用于 MCP server (zhipu-vision-mcp)
