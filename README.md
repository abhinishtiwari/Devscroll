---
title: Dev Scroll
emoji: 🚀
colorFrom: indigo
colorTo: cyan
sdk: docker
app_port: 7860
short_description: 3D vertical scroll discovery for open-source GitHub repos
---

<div align="center">

<img src="./frontend/assets/hero-banner-3d.svg" alt="Dev Scroll — 3D Open-Source GitHub Discovery Banner" width="100%" />

<br />

[![Live on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Live%20Space-Dev%20Scroll-6366F1?style=for-the-badge&labelColor=0B1120)](https://abhinishtiwari-dev-scroll.hf.space)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![3D CSS & Vanilla JS](https://img.shields.io/badge/3D%20Perspective%20UI-22D3EE?style=for-the-badge&logo=css3&logoColor=0B1120)](#)
[![SQLite WAL](https://img.shields.io/badge/SQLite%20WAL-0F172A?style=for-the-badge&logo=sqlite&logoColor=38BDF8)](#)
[![Docker Ready](https://img.shields.io/badge/Docker-Port%207860-2496ED?style=for-the-badge&logo=docker&logoColor=white)](./Dockerfile)

<p align="center">
  <b><a href="https://abhinishtiwari-dev-scroll.hf.space">🚀 Launch Live App</a></b>
  &nbsp;•&nbsp;
  <a href="#-3d-interface-showcase">🧊 3D Showcase</a>
  &nbsp;•&nbsp;
  <a href="#-signature-capabilities">✨ Features</a>
  &nbsp;•&nbsp;
  <a href="#-architecture-pipeline">⚙️ Architecture</a>
  &nbsp;•&nbsp;
  <a href="#-quick-start--docker">🐳 Quick Start &amp; Docker</a>
</p>

</div>

---

## 🧊 3D Interface Showcase

**Dev Scroll** transforms traditional GitHub repository browsing into a tactile, zero-clutter **3D vertical scroll experience**. Every reload starts from a fresh randomized discovery seed, automatically translates foreign-language repositories into fluent English, and synthesizes dense documentation into scannable visual cards.

<div align="center">
  <img src="./frontend/assets/ui-showcase-3d.svg" alt="Dev Scroll 3D Dark Mode, Mobile Snap Feed, and Light Webpage Docs Showcase" width="100%" />
</div>

---

## ✨ Signature Capabilities

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>📱 Continuous 3D Vertical Scroll</h3>
      <p>Full-viewport CSS <code>scroll-snap</code> cards with hardware-accelerated 3D pointer tilt, subtle perspective depth, and zero competing sliders or scrollbars. Reloading always lands on a fresh, randomized starting point.</p>
    </td>
    <td width="50%" valign="top">
      <h3>🌐 Universal English Translation</h3>
      <p>Automatically detects non-English repositories (Chinese, Japanese, Korean, Telugu, Hindi, Russian, Spanish, and 50+ languages) and translates descriptions, summaries, and full READMEs into clear English while preserving code blocks and URLs.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🎯 Visual Project Summary</h3>
      <p>Distills every repository into structured visual blocks: <b>What This Project Does</b>, <b>Purpose &amp; Problem Solved</b>, <b>How It Works</b>, and numbered <b>Key Features</b>—powered by optional Gemini AI with an automatic zero-key English analyzer fallback.</p>
    </td>
    <td width="50%" valign="top">
      <h3>📖 Webpage-Formatted READMEs</h3>
      <p>Renders raw Markdown &amp; HTML READMEs as clean, XSS-sanitized webpages complete with tables, GitHub callout alerts, task checklists, badges, images, one-click copyable code cards, and direct links to GitHub.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🌗 Obsidian Dark &amp; Alabaster Light</h3>
      <p>Switch effortlessly between high-contrast neon-accented Dark Mode and crisp editorial Light Mode with instant <code>localStorage</code> persistence across all views.</p>
    </td>
    <td width="50%" valign="top">
      <h3>🧘 Distraction-Free Collapsible Nav</h3>
      <p>The navigation drawer stays <b>hidden by default</b> so 100% of the viewport belongs to the 3D repository card. Toggle it anytime via the top-left floating button or press <kbd>M</kbd>.</p>
    </td>
  </tr>
</table>

---

## ⚙️ Architecture Pipeline

<div align="center">
  <img src="./frontend/assets/pipeline-3d.svg" alt="Dev Scroll 4-Stage Real-Time Architecture Pipeline" width="100%" />
</div>

<br />

| Layer | Technology | Role in Dev Scroll |
| :--- | :--- | :--- |
| **3D Frontend** | HTML5, CSS3 `perspective` + `scroll-snap`, Vanilla JS | 60fps card snapping, reactive 3D pointer tilt, XSS-safe Webpage README renderer, Dark/Light theme engine |
| **API Backend** | Python 3.12, FastAPI, `httpx` (Async/Parallel) | Rotating 8-bucket GitHub discovery, zero-quota raw README fetching, parallel language & contributor enrichment |
| **Translation** | `translation_service.py` | Chunked parallel translation to English that shields fenced code blocks, inline code, and links |
| **Persistence** | SQLite (`WAL` mode) + SQLAlchemy 2.0 | High-concurrency local/container TTL caching for repositories, READMEs, and visual summaries |

---

## 🎮 Controls & Keyboard Shortcuts

| Input / Key | Action |
| :---: | :--- |
| <kbd>↑</kbd> / <kbd>↓</kbd> or <kbd>J</kbd> / <kbd>K</kbd> | Snap smoothly to the previous / next 3D project card |
| **Touch Swipe / Trackpad** | Native momentum vertical scrolling with crisp card snap |
| **Mouse Hover (Desktop)** | Subtle interactive 3D card perspective & specular tilt |
| <kbd>R</kbd> | Open the formatted **Webpage README** drawer for the active project |
| <kbd>M</kbd> | Show / hide the collapsible navigation drawer *(hidden by default)* |
| <kbd>Esc</kbd> | Close active README drawer or navigation panel |

---

## 🐳 Quick Start & Docker

### Option 1 — Run with Docker *(Matches Hugging Face Spaces)*

```bash
cd github-reels
docker build -t dev-scroll .
docker run -p 7860:7860 dev-scroll
```

Open **http://localhost:7860** in your browser.

### Option 2 — Run Locally with Python

```powershell
cd github-reels
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Open **http://127.0.0.1:8000** in your browser.

### Option 3 — Free Cloud Deployment on Hugging Face Spaces

1. Create a new **Docker** Space on [Hugging Face Spaces](https://huggingface.co/new-space) (Free `CPU basic` tier).
2. Upload `backend/`, `frontend/`, `Dockerfile`, `requirements.txt`, and `README.md` to the Space root.
3. Hugging Face automatically builds the `Dockerfile` on port `7860` and publishes your app at `https://<your-username>-dev-scroll.hf.space`.

<details>
<summary><b>🔑 Optional Environment Variables (<code>.env</code> or Space Secrets)</b></summary>

<br />

Dev Scroll works **out of the box with zero API keys**. You can optionally add keys to raise rate limits or enable LLM-enhanced summaries:

| Variable | Required | Description |
| :--- | :---: | :--- |
| `GITHUB_TOKEN` | No | Raises GitHub REST API quota from `60/hr` to `5,000/hr` |
| `GEMINI_API_KEY` | No | Enables Google Gemini structured summaries *(automatically falls back to the built-in English README analyzer if omitted)* |
| `DATABASE_URL` | No | Defaults to `sqlite:///data/github_reels.db` locally and `sqlite:////app/data/github_reels.db` in Docker |

</details>

---

## 📂 Project Structure

```text
github-reels/
├── backend/
│   ├── main.py                  # FastAPI app, HF CSP headers & static routes
│   ├── github_service.py        # 8-bucket seeded discovery & zero-quota raw READMEs
│   ├── translation_service.py   # Code-safe universal -> English translation engine
│   ├── ai_service.py            # Visual summary generator + automatic English fallback
│   ├── database.py              # SQLite WAL engine & session lifecycle
│   ├── models.py                # Repository, AISummary & APICache ORM models
│   └── routers/repositories.py  # REST API endpoints (/api/repositories, /search, /summary)
├── frontend/
│   ├── assets/                  # Logo & 3D SVG showcase artwork
│   ├── css/styles.css           # 3D perspective cards, Dark/Light tokens & Webpage README styles
│   ├── js/                      # common.js, reels.js, explore.js, repository.js
│   ├── index.html               # Full-screen 3D vertical discovery feed
│   ├── explore.html             # Instant search & randomized grid explorer
│   ├── repository.html          # Dedicated deep-dive project & Webpage README view
│   └── about.html               # Platform overview
├── Dockerfile                   # Hugging Face Spaces container (UID 1000, port 7860)
├── requirements.txt             # Production Python dependencies
└── README.md                    # 3D documentation & HF Space configuration
```

---

<div align="center">
  <sub>Built with ⚡ FastAPI, SQLite WAL &amp; 3D CSS Perspective • <b>Dev Scroll</b></sub>
</div>
