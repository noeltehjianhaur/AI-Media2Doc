<h1 align="center">
  <p>
  <img src="docs/images/logo.jpeg" alt="logo" width="50" height="50" style="border-radius: 50%;">
 </p>
  AI Media2Doc Assistant
</h1>

<p align="center">
    <em>Convert video and audio into one bilingual HTML document with notes, articles, a summary, and a mind map.</em>
</p>

<p align="center">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Platform-Web-orange" alt="Web Platform">
</p>

<p align="center">
    <img src="docs/images/index.jpg" alt="index" width="80%">
</p>

[中文文档](./README.md)

### 📖 Introduction

AI Media2Doc Assistant is a web tool based on AI large models that converts video and audio into a unified bilingual document. No login or registration is required, and both frontend and backend support local deployment.

### ✨ Core Features

- ✅ **Fully Open Source**: Licensed under MIT, supports local deployment.
- 🔒 **Privacy Protection**: No login or registration required, task records saved locally.
- 💻 **Frontend Processing**: Uses ffmpeg wasm technology, no need to install ffmpeg locally.
- � **Multilingual Transcription**: The spoken language is auto-detected and transcribed in that same language.
- 🌐 **Bilingual Output**: Generate all five sections in two selected languages, English and Simplified Chinese by default, in one HTML document.
- 🗣️ **Interface Language Switch**: Toggle the whole UI between English and Simplified Chinese.
- 🔗 **Video Link Transcription**: Paste a video or web page link (e.g. Xiaohongshu, YouTube, Facebook) to transcribe it.
- 🎯 **Unified Document**: Includes study notes, Xiaohongshu, WeChat articles, a summary, and a mind map for each language.
- 🤖 **AI Conversation**: Supports secondary Q&A based on video content.
- 🤖 **Local Deployment Friendly**: With basic development knowledge, you can get it running in no time.
- 🐳 **One-Click Deployment**: Supports one-click deployment with Docker.

### 🔜 Future Plans

- 📷 Support intelligent extraction of video key frames, achieving true integration of text and images
- 🎙️ Support audio recognition using fast-whisper local large model processing to further reduce costs
- 🎨 Completely rebuild the frontend page using React for a smoother experience

### 📦 Installation Guide

1) Download `docker-compose.yaml` and `variables_template.env` from the project root.

2) Please refer to the [Backend Deployment Guide / Configuration Instructions](./backend/README.md) to complete the `variables.env` file in the root directory.

3) Run the Project:

```shell
$ make run
```

### LLM & ASR Configuration: Gemini with OpenRouter Fallback

Both transcription and document generation call Google Gemini first. If that request fails, OpenRouter is tried when configured. Both providers use OpenAI-compatible Chat Completions APIs. Volcengine Ark and Volcengine AUC are no longer used.

Set these values in `variables.env`:

```dotenv
# Primary provider: Google Gemini
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
GEMINI_MODEL_ID=gemini-3.6-flash
GEMINI_API_KEY=your-gemini-api-key

# Optional fallback provider: OpenRouter
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL_ID=openai/gpt-4o-mini
OPENROUTER_API_KEY=your-openrouter-api-key
OPENROUTER_MANAGEMENT_KEY=your-read-only-management-key

# Optional role-specific model allow-lists (comma-separated)
GEMINI_ASR_MODELS=your-audio-capable-model
GEMINI_VIDEO_MODELS=your-video-capable-model
GEMINI_TEXT_MODELS=your-text-capable-model
OPENROUTER_ASR_MODELS=your-audio-capable-model
OPENROUTER_TEXT_MODELS=openai/gpt-4o-mini
MAX_CONCURRENT_MODEL_REQUESTS=2

# S3-compatible object storage (e.g. Cloudflare R2)
STORAGE_ACCESS_KEY=your-access-key
STORAGE_SECRET_KEY=your-secret-key
STORAGE_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com
STORAGE_REGION=auto
STORAGE_BUCKET=your-bucket

# Optional live quota/usage telemetry
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_ACCESS_TOKEN=your-read-only-access-token
CLOUDFLARE_ACCOUNT_ID=your-account-id
CLOUDFLARE_ANALYTICS_TOKEN=your-read-only-analytics-token
PROVIDER_USAGE_CACHE_SECONDS=60

# Optional atomic output publication (disabled by default)
GITHUB_OUTPUT_ENABLED=false
GITHUB_OUTPUT_REPOSITORY=noeltehjianhaur/AI-Media2Doc-Output
GITHUB_OUTPUT_BRANCH=main
GITHUB_OUTPUT_TOKEN=your-fine-grained-contents-token
```

Setup steps:

1. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/) and copy it into `GEMINI_API_KEY`. Pick an audio-capable model for `GEMINI_MODEL_ID`.
2. Optionally create an [OpenRouter](https://openrouter.ai/) key for `OPENROUTER_API_KEY`. Note that `openai/gpt-4o-mini` is a paid model; use a `:free`-suffixed model to stay on the free tier.
3. Create an S3-compatible bucket (Cloudflare R2 works well) and add a CORS rule allowing `http://localhost:5173`.
4. Run `docker compose up -d`, then open `http://localhost:5173`.

### Rotating the GitHub publishing token

After regenerating the fine-grained PAT, update `GITHUB_OUTPUT_TOKEN` in
`variables.env`. Grant access to the output repository with **Contents: Read and
write**, then reload the backend environment:

```bash
docker compose up -d --no-deps --force-recreate backend
```

Restarting an existing container does not reload `env_file` values. Recreate the
backend after changing secrets; no frontend rebuild is required. For completed
records whose publication failed, use **Retry publication** in the original
browser's task history. The saved record does not need to be transcribed again.

### Features

- **Multilingual transcription** – the spoken language is auto-detected and the transcript is produced in that same language.
- **Bilingual document** – one HTML document contains all five sections in both languages. Set **Language 1** and **Language 2** defaults under **Settings → Language**, or override them after selecting a file or link. Transcript translation is a separate setting.
- **Output folder** – optionally name the record folder using 1–64 ASCII letters, digits, underscores, or hyphens, beginning and ending with a letter or digit. Leave it blank to use the sanitized document heading, falling back to a transcript-derived title. Records use `records/audio-video/YYYY/MM/<name>-YYYYMMDD-HHMMSS-NN/index.html` with UTC recording time (creation time if unavailable) and a sequence starting at `00`.
- **Interface language** – switch the whole UI between English and Simplified Chinese under **Settings → Language**.
- **File upload** – MP4, MOV, AVI, MKV, WebM and MP3 are supported.
- **Video link transcription** – paste a video or web page link on the upload screen. Audio + Video sends supported YouTube links directly to Gemini; for other sites, it sends the downloaded video, not the webpage. If no spoken or visual transcript is available, document generation stops. Success depends on platform restrictions; some sites block downloads.

### 👾 Developer's Note

The AI Media2Doc Assistant originated from an idea I had at the beginning of the year. As someone who enjoys reading, I prefer to convert video content into text for easier re-reading, thinking, and note-taking. However, I couldn't find a good tool to achieve this - most tools required login and payment. I didn't want to register too many accounts on the internet, nor did I want to upload my content to third-party platforms other than cloud providers. Therefore, I developed this small application under the MIT license, allowing anyone to experience audio/video to text conversion at a minimal cost.

### Project Screenshots

#### Support AI Q&A based on video content
<p align="center">
<img src="docs/images/details.png" alt="task details" width="80%">
</p>

#### Support mind map generation

Generated mind maps can be exported to third-party platforms for editing and optimization
<p align="center">
<img src="docs/images/mindmap.jpg" alt="mindmap" width="80%">
</p>

### 🔄 Processing Flow

<p align="center">
<img src="docs/images/process_flow.jpg" alt="architecture" width="80%">
</p>

### 🔧 Local Development Guide

- [Backend Local Deployment](./backend/README.md)
- [Frontend Local Deployment](./frontend/README.md)

### VS Code Copilot startup Git synchronization

After pulling this upgrade once, open the repository in a trusted Windows
workspace and select the **Copilot** session target. The
[Copilot `sessionStart` hook](https://code.visualstudio.com/docs/agent-customization/hooks)
runs on new and resumed sessions, only on `main` tracking `origin/main`.
It requires `git` and `python` on the agent host's PATH and workspace hooks
allowed by your settings and organization. The Linux cloud job does not run
desktop sync. Use **Tasks: Run Task → Workspace Git sync (safe fast-forward
only)** as a manual fallback; it checks the current branch's configured upstream
and uses `python3` outside Windows.

The script checks that the current branch has one configured remote branch
upstream and that the index and working tree are clean, including untracked
files. It refuses detached HEADs, index entries marked skip-worktree or
assume-unchanged, submodules, and divergent or incomplete history. It fetches
only that upstream into a new backup ref without updating remote-tracking refs.
If behind, it fast-forwards without overwriting ignored files; if ahead or equal,
it leaves the branch alone. It never pushes, creates commits or stashes, rebases,
or merges divergent history. Git may run configured hooks, filters, credential
helpers or remote helpers, so only allow the task in a trusted repository.

Each attempt that reaches the fetch first records the original HEAD under
`refs/workspace-sync/<id>/before`; fetched upstream commits are retained at
`refs/workspace-sync/<id>/remote`. These refs accumulate until manually removed
with `git update-ref -d <ref>`; inspect them with
`git for-each-ref refs/workspace-sync/`. Dirty and untracked work is not stashed
or changed. Git refuses a fast-forward that would overwrite ignored files.
Do not edit the repository concurrently while syncing: Git's normal locking is
not a transaction over external changes, hooks, and remote operations. Failures
(including offline, authentication, and blocked updates) appear
in the Copilot hook diagnostics or manual task terminal with a nonzero exit.
Fetch may have succeeded even when a later step fails. Git sync does not
rebuild Docker images; from the repository root, run `docker compose up -d --build`
to apply the synced code to the local containers.

### 📄 License

This project is licensed under the [MIT License](./LICENSE)

### 🔗 Related Links

- [volcengine-ai-app-lab](https://github.com/volcengine/ai-app-lab)
- [throttled-py](https://github.com/ZhuoZhuoCrayon/throttled-py): ✨Python rate-limiting library, reasonably limits and smooths cloud resource usage.


[韩数的开发笔记： 致力于分享 Github 上那些好玩、有趣、免费、实用的高质量项目](https://www.xiaohongshu.com/user/profile/5e2992b000000000010064a4)

### 🌟 Star History

[![Star History Chart](https://api.star-history.com/svg?repos=hanshuaikang/AI-Media2Doc&type=Date)](https://www.star-history.com/#hanshuaikang/AI-Media2Doc&Date)