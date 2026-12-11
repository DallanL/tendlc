# 10DLC Pre-Vetting & Registration Portal

A lightweight, AI-powered portal for strict 2026 CTIA and TCR compliance vetting. This utility allows users to submit business details and SMS campaign data for automated evaluation by a multi-agent AI backend.

## ✨ Features

- **Multi-Stage Brand Vetting**: Independent analysis of Privacy Policies and Terms of Service using a sliding context window (up to 100k characters).
- **Campaign Content Linter**: Strict cross-validation of campaign descriptions, step-by-step CTA flows, and sample messages against TCR standards.
- **Hybrid Opt-In Verification**: Supports both screenshot analysis (Vision-Language Model) and direct web form scraping.
- **AI Assist Tools**: Intelligent buttons to professionally expand use cases, message flows, and mandatory opt-in/out/help keywords.
- **Session Persistence**: Automatically saves and restores all form progress using browser local storage.
- **Markdown Export**: Download your completed application as a professionally formatted `.txt` file for easy submission.

## 🚀 Deployment

### Local Development

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment:**
   Copy `.env.example` to `.env` and update the variables.
   ```bash
   cp .env.example .env
   ```

3. **Run with Uvicorn:**
   ```bash
   uvicorn main:app --reload
   ```

### Docker (Recommended for Production)

1. **Build and Launch:**
   ```bash
   docker compose up -d --build
   ```
   *The application is configured with Traefik labels for automated HTTPS and proxying.*

## 🏠 Hosted Compliance Pages

Many small businesses have no compliant privacy policy, SMS terms or opt-in form on their own site. The portal can host brand-specific versions of all three, generated from a completed application.

1. Set `ADMIN_PASSWORD` (and `PUBLIC_BASE_URL`) in `.env`. The `/admin` area is disabled without a password.
2. Fill out the application in the portal and click **Generate Hosted Pages**. Review the prefilled profile and save.
3. Review the previews with the customer, record who approved them, and **Publish**.
4. Use **Use in portal** to fill the Privacy Policy URL, Terms URL and a matching CTA into the application.

Each brand gets:

- `/p/{slug}/privacy`: a privacy policy with a dedicated SMS section that excludes opt-in data from all sharing.
- `/p/{slug}/terms`: SMS terms with message types, frequency, rates, and STOP/HELP instructions for the brand's own program.
- `/p/{slug}/contact`: a contact form with optional, unchecked SMS consent checkboxes (marketing is a separate checkbox). It can be linked to directly or embedded on the brand's site with a one-line script (`/p/{slug}/embed.js`), which loads it in a self-resizing frame.

Content is versioned: saving creates a new immutable version, and publishing chooses which one is live. Every form submission stores the version and the exact consent text shown, plus time, IP, user agent and page, exportable as CSV. Data lives in SQLite at `DATABASE_PATH` (a Docker volume in `docker-compose.yml`).

### Restricting the portal and admin to your network

Set `ALLOWED_IPS` to a comma-separated list of IPs/CIDRs (e.g. `192.168.9.0/24`). The campaign portal, its API endpoints and `/admin` then return 404 unless the request comes **directly** from one of those addresses. Any request carrying reverse-proxy headers (`X-Forwarded-For`, `X-Real-IP`, `Forwarded`, `X-Forwarded-Host`) is refused, so they are never reachable through the public domain even if the proxy's own IP is in range. The hosted pages under `/p/` and `/healthz` stay public. To reach the portal directly, publish a port (see the commented `ports:` in `docker-compose.yml`) and browse to `http://<server-lan-ip>:8000`.

## 🧠 LLM Integration

The portal uses the OpenAI Python SDK and is model-agnostic. It can point to any local or remote provider that supports an OpenAI-compatible API.

### Local Models (Recommended)

To keep your data private and avoid API costs, use local inference servers:

- **Ollama**:
  - `AI_BASE_URL=http://localhost:11434/v1`
  - **Text Model**: `qwen3.5:9b` or `gemma4:e4b` (Highly recommended for speed and strict instruction following).
  - **Vision Model**: `qwen3.5:9b` or `gemma4:e4b` (Required for screenshot verification).
- **vLLM**: Perfect for dual-GPU setups. Point `AI_BASE_URL` to your vLLM endpoint.

### Reasoning Effort

Set `AI_EFFORT` to control how much the model "thinks" before answering. It is sent as the `reasoning_effort` parameter on every request (audits, AI Assist, and the chat widget).

- Accepted values: `none`, `minimal`, `low`, `medium`, `high`, `xhigh` (support varies by model/provider).
- Leave it empty to omit the parameter entirely — use this for models or servers that reject it.
- Higher effort generally improves compliance judgements at the cost of latency and tokens.

### Debugging & Monitoring

The portal includes detailed LLM statistics (duration, token counts, tokens/sec) for every call. To enable this output in your logs:
1. Set `DEBUG=true` in your `.env`.
2. Review the application logs (Uvicorn stdout or `docker logs`).

### Remote Providers

- **OpenAI**: Set `AI_BASE_URL` to `https://api.openai.com/v1` and provide your `AI_API_KEY`.
- **Groq/Together/OpenRouter/Gemini**: Point the base URL to their respective OpenAI-compatible endpoints.

## 🛠️ Usage

1. **Brand Identity**: Fill out your legal entity details. Submit for "Full Brand Compliance" to trigger the automated Privacy/ToS audit.
2. **Campaign Details**: Describe your campaign. Use the **AI Assist** buttons to refine your descriptions and message flows.
3. **Keywords**: Define your START/STOP/HELP keywords. Use the assist tool to generate TCR-compliant response messages.
4. **Validation**: Click "Validate Campaign" to run the AI compliance linter.
5. **Opt-In Proof**: Upload a screenshot or point to your web form URL for final verification.
6. **Save**: Use the sidebar to "Save Application" and download your registration as a Markdown file.

## 🛡️ Code Quality

Run the following to ensure everything is production-ready:
```bash
make check  # Runs Black, Ruff, and Mypy
```
