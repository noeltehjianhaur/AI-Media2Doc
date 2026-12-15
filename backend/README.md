# 后端部署教程

在启动后端服务之前, 需要先安装好依赖, 并申请 Gemini API Key 以及一个 S3 兼容的对象存储服务(推荐 Cloudflare R2)。

**注意 ⚠️： 请至少保证你本地的 Python 版本为 3.9 及以上, 否则可能会出现依赖无法安装, 项目启动失败等问题。**

链接转写功能依赖 `ffmpeg`, 本地运行前请确保系统已安装 `ffmpeg`(Docker 镜像中已内置)。

## 1. 安装依赖
```bash
pip install -r requirements.txt
```

## 2. 配置环境变量

```bash
# 主用服务商: Google Gemini(转写与图文生成都会先调用它)
export GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
export GEMINI_MODEL_ID=gemini-3.6-flash
export GEMINI_API_KEY=xxxx

# 可选的备用服务商: OpenRouter
export OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
export OPENROUTER_MODEL_ID=openai/gpt-4o-mini
export OPENROUTER_API_KEY=xxxx
export OPENROUTER_MANAGEMENT_KEY=xxxx

# 可选：按用途配置允许使用的模型（逗号分隔）
export GEMINI_ASR_MODELS=your-audio-model
export GEMINI_VIDEO_MODELS=your-video-model
export GEMINI_TEXT_MODELS=your-text-model
export OPENROUTER_ASR_MODELS=your-openrouter-audio-model
export OPENROUTER_TEXT_MODELS=openai/gpt-4o-mini
export MAX_CONCURRENT_MODEL_REQUESTS=2

# S3 兼容对象存储(例如 Cloudflare R2)
export STORAGE_ACCESS_KEY=xxxx
export STORAGE_SECRET_KEY=xxxx
export STORAGE_ENDPOINT=xxxx
export STORAGE_REGION=auto
export STORAGE_BUCKET=xxxx

# 可选：实时用量/配额查询（只读凭据）
export GOOGLE_CLOUD_PROJECT=your-project-id
export GOOGLE_CLOUD_ACCESS_TOKEN=xxxx
export CLOUDFLARE_ACCOUNT_ID=your-account-id
export CLOUDFLARE_ANALYTICS_TOKEN=xxxx
export PROVIDER_USAGE_CACHE_SECONDS=60

# 可选：输出到 GitHub，默认关闭
export GITHUB_OUTPUT_ENABLED=false
export GITHUB_OUTPUT_REPOSITORY=noeltehjianhaur/AI-Media2Doc-Output
export GITHUB_OUTPUT_BRANCH=main
export GITHUB_OUTPUT_TOKEN=xxxx

export WEB_ACCESS_PASSWORD=xxx
```

### GitHub PAT 更新

重新生成 fine-grained PAT 后，将新值写入 `variables.env` 的
`GITHUB_OUTPUT_TOKEN`，并确保该 PAT 对输出仓库具有 **Contents: Read and write**
权限。Docker 部署需要重新创建后端容器才能加载新环境变量：

```bash
docker compose up -d --no-deps --force-recreate backend
```

仅重启现有容器不会重新读取 `env_file`，无需重新构建前端。之前已完成但发布失败的
记录，可在原浏览器的历史记录中点击 **Retry publication**，无需重新转写。

环境变量说明:

**GEMINI_API_KEY / GEMINI_MODEL_ID**【必填】: 在 [Google AI Studio](https://aistudio.google.com/) 创建 API Key, 并选择支持音频输入的模型。

**OPENROUTER_API_KEY / OPENROUTER_MODEL_ID**【选填】: Gemini 调用失败时的备用服务商。注意 `openai/gpt-4o-mini` 是付费模型, 若需免费额度请使用带 `:free` 后缀的模型。

**STORAGE_\***【必填】: S3 兼容对象存储配置, 需要为存储桶添加允许 `http://localhost:5173` 的跨域规则。

**WEB_ACCESS_PASSWORD**【选填】: 前端访问后端服务的密码, 后端指定之后需要在前端自定义设置-> 访问密码填写该密码才可以正常使用。

## 3. 启动服务
```bash
python app.py
```

## 接口说明

- `POST /api/v1/audio/transcription-tasks` — 上传后的音频转写(自动识别语种, 保持原始语言)
- `GET /api/v1/audio/transcription-tasks/{task_id}` — 查询转写结果
- `POST /api/v1/link/transcription-tasks` — 通过视频/网页链接转写(使用 yt-dlp 抓取音轨)
- `POST /api/v1/llm/translation` — 将转写文本翻译为目标语言
- `POST /api/v1/llm/markdown-generation` — 生成图文内容, 可传 `target_language` 指定输出语言

### 转写输出

上传文件或提交链接后，可以选择两种输出语言并填写可选的文件夹名称；留空时根据内容生成标题。
生成的一个独立 HTML 文档包含两种语言的学习笔记、小红书、微信公众号文章、摘要和思维导图，
以及嵌入的可视化内容。链接来源会记录原始 URL；直接上传不会记录来源 URL。
输出路径遵循 `records/audio-video/YYYY/MM/<标题>-YYYYMMDD-HHMMSS-NN/index.html`：
日期时间使用录制时间（UTC），不可用时使用创建时间（UTC），冲突序号从 `00` 开始。
清单元数据包含在 HTML 和接口响应中，不需要额外的清单文件。`files` 中对应 HTML
路径的值为 `null`：文件不能在自身内包含其最终内容的校验和。`publication_commit_sha`
同样为 `null`；实际提交 SHA 在发布响应的 `commit_sha` 中返回，避免循环依赖。
`folder_name` 是可选的单段路径前缀（1–64 个 ASCII 字母、数字、`_` 或 `-`，首尾必须为字母或数字）。
音频与音视频都使用上述路径；冲突时发布接口会返回更新后的 `output_path`、`files` 和 `manifest`。

GitHub Copilot 云代理在 GitHub 上工作，不需要桌面保持在线。应用本身的转写任务目前在
后端进程内运行，前端负责生成和保存输出；使用应用时仍需保持服务和浏览器运行，进程重启后
无法恢复进行中的任务。GitHub 输出发布需要单独配置上述凭据和仓库权限。

### FAQ
- ❓: 如何使用 ChatGPT, Claude 等第三方大模型。
- 后端统一使用 OpenAI SDK 调用。你可以把 `OPENROUTER_BASE_URL`, `OPENROUTER_API_KEY` 和 `OPENROUTER_MODEL_ID` 替换成任意 OpenAI 兼容的服务商。注意音频转写需要服务商支持音频输入。
