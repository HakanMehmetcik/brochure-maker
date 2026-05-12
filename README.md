# BrochureAI

Turn any website into a professional brochure, investor pitch, call-for-applications, or recruitment document — in seconds, in English or Turkish.

**Live demo:** [brochureai.onrender.com](https://brochureai.onrender.com) *(free tier — first load may take ~30 s)*

---

## What it does

Paste any URL → pick an organization type and document style → get a polished, structured document streamed back in real time.

Built specifically for **universities and schools** generating calls for applications, Master's and PhD opening announcements — but works equally well for companies, startups, NGOs, and government institutions.

### Organization types & document styles

| Type | Available documents |
|---|---|
| University / School | Call for Applications, Master's Programs, PhD Openings, General Brochure |
| Company | Company Overview, Recruitment Brochure, Investor One-Pager, Products & Services |
| Startup | Startup Overview, Investor Pitch Brief, Join Our Team, Product Overview |
| NGO / Nonprofit | Organization Overview, Call for Volunteers, Donor Brief, Impact Summary |
| Government | Institution Overview, Public Services Guide, Call for Applications/Tenders |
| Custom | Free-text instructions — any document, any tone |

**Languages:** English and Turkish (TR/EN toggle in the UI).

---

## How it works

```
Step 1 — Scraping (our server)
  Browser → POST /scrape (no API key) → Flask scrapes up to 9 pages → returns prompts as JSON

Step 2 — Generation (your browser → LLM provider directly)
  Browser → POST to DeepSeek / OpenAI / Groq with your key → streams response back
```

Your API key is stored only in your browser's `localStorage` and sent **directly to the LLM provider** — it never touches our server at all.

## Security & privacy

| What happens to your API key | Answer |
|---|---|
| Stored on our server? | **No** |
| Sent to our server? | **No** — goes directly from your browser to DeepSeek/OpenAI/Groq |
| Stored in your browser? | Yes, in `localStorage` so you don't have to re-enter it |
| Can we see your generated content? | No — generation happens between your browser and the LLM provider |

The only data our server receives is the **target URL** and document settings (preset, language, etc.) — enough to scrape the site and build the prompt. Nothing else.

---

## Supported LLM providers

| Provider | Default model | Cost |
|---|---|---|
| **DeepSeek** (recommended) | `deepseek-chat` | ~$0.07 / M tokens |
| OpenAI | `gpt-4o-mini` | ~$0.15 / M tokens |
| Groq | `llama-3.3-70b-versatile` | Free tier available |
| **Ollama (local)** | `llama3.2` | **Free — runs on your machine** |
| Custom | any OpenAI-compatible API | — |

### Using Ollama (fully local, no API key, no cost)

[Ollama](https://ollama.com) lets you run open-source models on your own machine. BrochureAI detects it automatically — no API key required.

```bash
# 1. Install Ollama
brew install ollama          # macOS
# or download from https://ollama.com

# 2. Pull a model
ollama pull llama3.2         # fast, good quality
ollama pull mistral          # alternative
ollama pull qwen2.5          # strong multilingual (good for Turkish)

# 3. Start Ollama (if not already running)
ollama serve

# 4. In BrochureAI settings → select "Ollama (local)" → pick your model
```

> **Note:** Ollama only works when running BrochureAI **locally** (`python app.py`).  
> The deployed version at `brochureai.onrender.com` cannot reach your local machine.

---

## Run locally

**Prerequisites:** Python 3.10+, `uv` or `pip`

```bash
git clone https://github.com/HakanMehmetcik/brochure-maker.git
cd brochureai

# create and activate a virtual environment
uv venv && source .venv/bin/activate   # or: python -m venv .venv && source .venv/bin/activate

# install dependencies
uv pip install -r requirements.txt     # or: pip install -r requirements.txt

# start the server
python app.py
```

Open [http://localhost:5000](http://localhost:5000), enter your API key in the settings panel, and generate.

> No `.env` file is required to run — the API key is supplied by each user in the browser.

---

## Deploy to Render (free)

This repo includes a `render.yaml` for one-click deployment.

1. Fork this repository
2. Go to [render.com](https://render.com) → **New → Web Service**
3. Connect your repo — Render detects `render.yaml` automatically
4. Click **Deploy**

Your app will be live at `https://YOUR-APP-NAME.onrender.com`.

> **Free tier note:** The Render free plan spins down after 15 minutes of inactivity. The first request after a sleep takes ~30–60 seconds. Subsequent requests are fast.

---

## Project structure

```
brochureai/
├── app.py              # Flask backend — scraping, prompts, streaming
├── scraper.py          # BeautifulSoup page & link fetcher
├── templates/
│   └── index.html      # Single-page frontend (vanilla JS + marked.js)
├── requirements.txt
├── render.yaml         # Render deployment config
└── .env.example        # Template for local dev (optional)
```

---

## Tech stack

- **Backend:** Python · Flask · BeautifulSoup · OpenAI-compatible SDK
- **Frontend:** Vanilla HTML/CSS/JS · [marked.js](https://marked.js.org) for markdown rendering
- **Hosting:** Render free tier
- **LLM:** User-supplied key (DeepSeek / OpenAI / Groq / Custom)

---

## Contributing

Pull requests are welcome. If you add a new preset or language, please update the prompt tables in `app.py` and the `PRESET_CONFIG` dict.

---

## License

MIT
