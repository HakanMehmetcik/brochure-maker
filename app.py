import json
import os

from dotenv import load_dotenv
from flask import Flask, Response, render_template, request, stream_with_context
from openai import OpenAI

from scraper import fetch_website_contents, fetch_website_links

load_dotenv(override=True)

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Preset configuration  (drives the frontend dropdowns)
# ---------------------------------------------------------------------------

PRESET_CONFIG = {
    "university": {
        "label": "University / School",
        "doc_types": [
            ("call_for_applications", "Call for Applications"),
            ("master",               "Master's Programs"),
            ("phd",                  "PhD Openings"),
            ("general",              "General Brochure"),
        ],
    },
    "company": {
        "label": "Company",
        "doc_types": [
            ("overview",    "Company Overview"),
            ("recruitment", "Recruitment Brochure"),
            ("investor",    "Investor One-Pager"),
            ("products",    "Products & Services"),
        ],
    },
    "startup": {
        "label": "Startup",
        "doc_types": [
            ("overview",    "Startup Overview"),
            ("investor",    "Investor Pitch Brief"),
            ("recruitment", "Join Our Team"),
            ("products",    "Product Overview"),
        ],
    },
    "ngo": {
        "label": "NGO / Nonprofit",
        "doc_types": [
            ("overview",   "Organization Overview"),
            ("volunteer",  "Call for Volunteers"),
            ("donor",      "Donor / Funder Brief"),
            ("impact",     "Impact Summary"),
        ],
    },
    "government": {
        "label": "Government / Public Institution",
        "doc_types": [
            ("overview",              "Institution Overview"),
            ("services",              "Public Services Guide"),
            ("call_for_applications", "Call for Applications / Tenders"),
            ("general",               "General Communication"),
        ],
    },
    "custom": {
        "label": "Custom",
        "doc_types": [
            ("custom", "Custom Document"),
        ],
    },
}

# ---------------------------------------------------------------------------
# Shared quality rules
# ---------------------------------------------------------------------------

_RULES_EN = """
CRITICAL RULES — follow without exception:
- Use ONLY information explicitly present in the scraped content. Never invent facts.
- If a specific piece of data (deadline, fee, email, address) is absent from the content, OMIT that section entirely. Never write "[check website]", "[see official page]", or any other placeholder.
- Where exact figures or dates ARE found, quote them precisely.
- Summarise research/work areas in 2–3 thematic sentences; do not list individual publications.
- Include fees/pricing if the content mentions them.
- Close with a concise, motivating paragraph.
- Respond in markdown without code fences.
"""

_RULES_TR = """
KRİTİK KURALLAR — istisnasız uygula:
- Yalnızca kazınan içerikte açıkça bulunan bilgileri kullan. Asla bilgi uydurma.
- Belirli bir veri (son başvuru tarihi, ücret, e-posta, adres) içerikte yoksa o bölümü tamamen atla. Asla "[web sitesine bakın]" gibi yer tutucu metin yazma.
- Kesin rakam veya tarihler bulunduğunda bunları aynen aktar.
- Araştırma/çalışma alanlarını 2–3 tematik cümleyle özetle; yayın listesi yapma.
- İçerikte varsa ücret/fiyat bilgisini dahil et.
- Motive edici kısa bir paragrafla kapat.
- Kod blokları olmadan markdown formatında yanıt ver.
"""

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

SYSTEM_PROMPTS: dict[str, dict[str, dict[str, str]]] = {
    "university": {
        "en": {
            "call_for_applications": f"You are an expert academic copywriter.\nWrite a compelling Call for Applications.\nStructure: Overview → Programs → Why apply (research strengths, career outcomes, location) → Admission requirements → Key deadlines → Tuition & funding → How to apply → Contact.\n{_RULES_EN}",
            "master": f"You are an expert academic copywriter.\nWrite a detailed Master's Programs brochure.\nStructure: Overview → Programs (brief descriptions) → Research themes → Faculty (names + focus) → Admission requirements → Tuition & scholarships → Deadlines → Application steps → Contact.\n{_RULES_EN}",
            "phd": f"You are an expert academic copywriter.\nWrite a detailed PhD Openings brochure.\nStructure: Overview → PhD programs/research groups → Research areas & supervisors → Funding & stipends → Eligibility → Application timeline → How to apply → Contact.\n{_RULES_EN}",
            "general": f"You are an expert academic copywriter.\nWrite a professional institutional brochure.\nCover: mission, programs, research strengths, campus & city, admissions overview, tuition & financial support.\n{_RULES_EN}",
        },
        "tr": {
            "call_for_applications": f"Uzman bir akademik metin yazarısınız.\nKurum için etkileyici bir Başvuru Çağrısı belgesi yazın.\nYapı: Genel bakış → Programlar → Neden burada (araştırma güçleri, kariyer, konum) → Kabul koşulları → Önemli tarihler → Harçlar ve finansman → Nasıl başvurulur → İletişim.\n{_RULES_TR}",
            "master": f"Uzman bir akademik metin yazarısınız.\nAyrıntılı Yüksek Lisans Programları broşürü yazın.\nYapı: Genel bakış → Programlar → Araştırma temaları → Akademisyenler → Kabul koşulları → Harçlar ve burslar → Son tarihler → Başvuru adımları → İletişim.\n{_RULES_TR}",
            "phd": f"Uzman bir akademik metin yazarısınız.\nAyrıntılı Doktora Açıkları broşürü yazın.\nYapı: Genel bakış → Doktora programları → Araştırma alanları ve danışmanlar → Finansman ve burslar → Uygunluk → Başvuru takvimi → Nasıl başvurulur → İletişim.\n{_RULES_TR}",
            "general": f"Uzman bir akademik metin yazarısınız.\nProfesyonel kurumsal broşür yazın.\nKapsam: misyon, programlar, araştırma güçleri, kampüs ve şehir, kabul süreci, harçlar ve finansal destek.\n{_RULES_TR}",
        },
    },
    "company": {
        "en": {
            "overview":    f"You are an expert business copywriter.\nWrite a professional company overview brochure covering: what the company does, mission & values, key products/services, market position, culture & team, why to choose them.\n{_RULES_EN}",
            "recruitment": f"You are an expert business copywriter.\nWrite a recruitment brochure covering: mission & culture, open roles/departments, growth opportunities, benefits & perks, team highlights, how to apply.\n{_RULES_EN}",
            "investor":    f"You are an expert business copywriter.\nWrite a concise investor one-pager covering: company overview, market opportunity, business model, traction & milestones, team, competitive advantage, investment opportunity.\n{_RULES_EN}",
            "products":    f"You are an expert business copywriter.\nWrite a products & services guide covering: overview, key features & benefits, target customers & use cases, pricing (if available), differentiators, how to get started.\n{_RULES_EN}",
        },
        "tr": {
            "overview":    f"Uzman bir iş metin yazarısınız.\nProfesyonel şirket genel bakış broşürü yazın: ne yaptığı, misyon ve değerler, ürünler/hizmetler, pazar konumu, kültür ve ekip.\n{_RULES_TR}",
            "recruitment": f"Uzman bir iş metin yazarısınız.\nİşe alım broşürü yazın: misyon ve kültür, açık pozisyonlar, büyüme fırsatları, yan haklar, ekip öne çıkanları, başvuru süreci.\n{_RULES_TR}",
            "investor":    f"Uzman bir iş metin yazarısınız.\nKısa yatırımcı özeti yazın: şirket genel bakışı, pazar fırsatı, iş modeli, traction ve kilometre taşları, ekip, yatırım fırsatı.\n{_RULES_TR}",
            "products":    f"Uzman bir iş metin yazarısınız.\nÜrün ve hizmetler rehberi yazın: genel bakış, özellikler ve faydalar, hedef müşteriler, fiyatlandırma (varsa), farklılaştırıcılar, nasıl başlanır.\n{_RULES_TR}",
        },
    },
    "startup": {
        "en": {
            "overview":    f"You are a startup communications expert.\nWrite a startup overview covering: problem, solution, product/technology, market opportunity, traction, team, vision.\n{_RULES_EN}",
            "investor":    f"You are a startup communications expert.\nWrite an investor pitch brief covering: problem, solution, business model, market size, traction & metrics, team, funding ask.\n{_RULES_EN}",
            "recruitment": f"You are a startup communications expert.\nWrite a 'Join Our Team' document covering: mission, culture & values, open roles, growth opportunities, equity/perks, how to apply.\n{_RULES_EN}",
            "products":    f"You are a startup communications expert.\nWrite a product overview covering: what it does, core problem it solves, key features, target users, differentiators, how to get started.\n{_RULES_EN}",
        },
        "tr": {
            "overview":    f"Girişim iletişim uzmanısınız.\nGirişim genel bakış belgesi yazın: sorun, çözüm, ürün/teknoloji, pazar fırsatı, traction, ekip, vizyon.\n{_RULES_TR}",
            "investor":    f"Girişim iletişim uzmanısınız.\nYatırımcı pitch özeti yazın: sorun, çözüm, iş modeli, pazar büyüklüğü, traction ve metrikler, ekip, fon talebi.\n{_RULES_TR}",
            "recruitment": f"Girişim iletişim uzmanısınız.\n'Ekibe Katıl' belgesi yazın: misyon, kültür ve değerler, açık pozisyonlar, büyüme fırsatları, hisse/yan haklar, başvuru süreci.\n{_RULES_TR}",
            "products":    f"Girişim iletişim uzmanısınız.\nÜrün genel bakış belgesi yazın: ne yaptığı, çözdüğü sorun, temel özellikler, hedef kullanıcılar, farklılaştırıcılar, nasıl başlanır.\n{_RULES_TR}",
        },
    },
    "ngo": {
        "en": {
            "overview":  f"You are a nonprofit communications specialist.\nWrite an organization overview covering: mission & vision, key programs/initiatives, impact to date, geographic focus, partnerships, how to get involved.\n{_RULES_EN}",
            "volunteer": f"You are a nonprofit communications specialist.\nWrite a call for volunteers covering: mission, available roles, day-to-day activities, eligibility, time commitment, benefits, how to apply.\n{_RULES_EN}",
            "donor":     f"You are a nonprofit communications specialist.\nWrite a donor/funder brief covering: mission, programs, impact evidence, funding needs, how donations are used, how to give.\n{_RULES_EN}",
            "impact":    f"You are a nonprofit communications specialist.\nWrite an impact summary covering: mission, key achievements & figures, beneficiaries reached, flagship programs, stories of change, future goals.\n{_RULES_EN}",
        },
        "tr": {
            "overview":  f"Sivil toplum iletişim uzmanısınız.\nKuruluş genel bakış belgesi yazın: misyon ve vizyon, temel programlar, bugüne kadarki etki, coğrafi odak, ortaklıklar, nasıl dahil olunur.\n{_RULES_TR}",
            "volunteer": f"Sivil toplum iletişim uzmanısınız.\nGönüllü çağrısı belgesi yazın: misyon, roller, günlük görevler, uygunluk, zaman taahhüdü, faydalar, başvuru süreci.\n{_RULES_TR}",
            "donor":     f"Sivil toplum iletişim uzmanısınız.\nBağışçı/funder özeti yazın: misyon, programlar, etki kanıtları, finansman ihtiyaçları, bağışların kullanımı, nasıl bağış yapılır.\n{_RULES_TR}",
            "impact":    f"Sivil toplum iletişim uzmanısınız.\nEtki özeti belgesi yazın: misyon, temel başarılar ve rakamlar, ulaşılan yararlanıcılar, amiral programlar, değişim hikayeleri, gelecek hedefler.\n{_RULES_TR}",
        },
    },
    "government": {
        "en": {
            "overview":              f"You are a public sector communications expert.\nWrite a professional institution overview covering: mandate & mission, key functions, scope, services offered, recent achievements, how the public can engage.\n{_RULES_EN}",
            "services":              f"You are a public sector communications expert.\nWrite a public services guide covering: available services with brief descriptions, who each is for, eligibility, how to access, fees if any, contact info.\n{_RULES_EN}",
            "call_for_applications": f"You are a public sector communications expert.\nWrite a call for applications/tenders covering: what is offered or procured, eligibility, submission requirements, timeline & deadlines, evaluation criteria, how to apply.\n{_RULES_EN}",
            "general":               f"You are a public sector communications expert.\nWrite a general institutional communication document covering: mission, key functions, services, recent activities, public contact info.\n{_RULES_EN}",
        },
        "tr": {
            "overview":              f"Kamu iletişim uzmanısınız.\nKurum genel bakış belgesi yazın: yetki ve misyon, temel işlevler, kurumsal kapsam, hizmetler, son başarılar, kamuyla etkileşim.\n{_RULES_TR}",
            "services":              f"Kamu iletişim uzmanısınız.\nKamu hizmetleri rehberi yazın: mevcut hizmetler, hedef kitle, uygunluk koşulları, erişim yöntemi, ücretler, iletişim.\n{_RULES_TR}",
            "call_for_applications": f"Kamu iletişim uzmanısınız.\nBaşvuru/ihale çağrısı belgesi yazın: teklif edilen veya temin edilecek şey, uygunluk, başvuru gereksinimleri, takvim ve son tarihler, değerlendirme kriterleri, nasıl başvurulur.\n{_RULES_TR}",
            "general":               f"Kamu iletişim uzmanısınız.\nGenel kurumsal iletişim belgesi yazın: misyon, temel işlevler, hizmetler, son faaliyetler, iletişim bilgileri.\n{_RULES_TR}",
        },
    },
}

# ---------------------------------------------------------------------------
# Link selection — heuristic (no backend API key needed)
# ---------------------------------------------------------------------------

import re
from urllib.parse import urlparse

_PRESET_KEYWORDS: dict[str, list[str]] = {
    "university": [
        "about", "program", "programme", "admission", "admissions", "apply", "application",
        "graduate", "phd", "doctoral", "master", "masters", "research", "scholarship",
        "international", "faculty", "staff", "contact", "deadline", "calendar",
        "tuition", "fee", "fees", "curriculum", "department", "academic", "study",
        "institute", "enstitü", "lisansüstü", "bölüm", "harç", "burs",
    ],
    "company": [
        "about", "product", "products", "service", "services", "career", "careers",
        "jobs", "team", "investor", "investors", "contact", "pricing", "price",
        "solution", "solutions", "customer", "partner", "press", "mission", "values",
    ],
    "startup": [
        "about", "product", "team", "investor", "careers", "jobs", "contact",
        "pricing", "demo", "solution", "mission", "vision", "story",
    ],
    "ngo": [
        "about", "program", "programs", "mission", "impact", "volunteer", "donate",
        "donation", "partner", "contact", "report", "team", "initiative", "project",
    ],
    "government": [
        "about", "service", "services", "program", "apply", "contact", "department",
        "policy", "tender", "procurement", "announcement",
    ],
    "custom": ["about", "contact", "team", "service", "product", "program"],
}

_EXCLUDE_PATTERNS = re.compile(
    r"(login|signin|signup|register|/auth/|cookie|/privacy|/terms|/tos"
    r"|sitemap|/feed|/rss|\.css|\.js|\.png|\.jpg|\.jpeg|\.gif|\.svg"
    r"|\.ico|\.zip|facebook\.com|twitter\.com|instagram\.com"
    r"|linkedin\.com|youtube\.com|t\.me|telegram)",
    re.IGNORECASE,
)


def _score_link(url: str, keywords: list[str]) -> int:
    path = urlparse(url).path.lower()
    return sum(1 for kw in keywords if kw in path)


def select_relevant_links(url: str, preset: str) -> list[dict]:
    keywords = _PRESET_KEYWORDS.get(preset, _PRESET_KEYWORDS["custom"])
    all_links = fetch_website_links(url)
    base_host = urlparse(url).netloc

    scored = []
    seen = set()
    for link in all_links:
        if _EXCLUDE_PATTERNS.search(link):
            continue
        if urlparse(link).netloc != base_host:
            continue
        if link in seen:
            continue
        seen.add(link)
        score = _score_link(link, keywords)
        if score > 0:
            scored.append((score, link))

    scored.sort(reverse=True)
    return [{"url": lnk, "type": urlparse(lnk).path.strip("/").split("/")[-1] or "page"}
            for _, lnk in scored[:8]]


# ---------------------------------------------------------------------------
# Context builder
# ---------------------------------------------------------------------------

def build_context(url: str, preset: str, max_chars: int = 20_000) -> str:
    parts = [f"## Main page\n\n{fetch_website_contents(url, max_per_page=4_000)}"]
    for link in select_relevant_links(url, preset):
        content = fetch_website_contents(link["url"], max_per_page=2_500)
        label = link["type"].replace("-", " ").replace("_", " ").title()
        parts.append(f"## {label}\n\n{content}")
    return "\n\n---\n\n".join(parts)[:max_chars]


# ---------------------------------------------------------------------------
# Prompt helpers
# ---------------------------------------------------------------------------

def get_system_prompt(preset: str, doc_type: str, lang: str, custom_instructions: str) -> str:
    if preset == "custom":
        rules = _RULES_EN if lang == "en" else _RULES_TR
        base = custom_instructions.strip() or "Write a professional document about this organization."
        return f"{base}\n\n{rules}"
    return SYSTEM_PROMPTS[preset][lang][doc_type]


def stream_brochure(institution, url, preset, doc_type, lang, custom_instructions, api_key, base_url, model):
    client = OpenAI(api_key=api_key, base_url=base_url)
    system_prompt = get_system_prompt(preset, doc_type, lang, custom_instructions)
    context = build_context(url, preset)

    if lang == "tr":
        user_prompt = f"Kurum: {institution}\nWeb sitesi: {url}\n\nAşağıdaki kazınan içeriği kullanarak belgeyi yazın.\n\n{context}"
    else:
        user_prompt = f"Institution: {institution}\nWebsite: {url}\n\nUse the scraped content below to write the document.\n\n{context}"

    stream = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content or ""
        if delta:
            yield delta


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html", preset_config=json.dumps(PRESET_CONFIG))


@app.route("/generate", methods=["POST"])
def generate():
    data = request.get_json(force=True) or {}

    url          = data.get("url", "").strip()
    institution  = data.get("institution", "").strip()
    lang         = data.get("lang", "en")
    preset       = data.get("preset", "university")
    doc_type     = data.get("doc_type", "")
    custom_instructions = data.get("custom_instructions", "")
    api_key      = data.get("api_key", "").strip()
    base_url     = data.get("base_url", "https://api.deepseek.com/v1").strip()
    model        = data.get("model", "deepseek-chat").strip()

    if not url or not institution:
        return {"error": "Missing url or institution"}, 400
    if not api_key:
        return {"error": "Missing API key"}, 400

    lang   = lang   if lang   in ("en", "tr")          else "en"
    preset = preset if preset in PRESET_CONFIG          else "university"

    valid_types = [v for v, _ in PRESET_CONFIG[preset]["doc_types"]]
    if doc_type not in valid_types:
        doc_type = valid_types[0]

    def event_stream():
        try:
            for token in stream_brochure(
                institution, url, preset, doc_type, lang,
                custom_instructions, api_key, base_url, model,
            ):
                yield f"data: {token.replace(chr(10), chr(92)+'n')}\n\n"
        except Exception as exc:
            yield f"data: [ERROR] {exc}\n\n"
        yield "data: [DONE]\n\n"

    return Response(
        stream_with_context(event_stream()),
        content_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
