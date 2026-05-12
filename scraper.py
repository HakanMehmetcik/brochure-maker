import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/117.0.0.0 Safari/537.36"
    )
}

TIMEOUT = 15


def fetch_website_contents(url: str, max_per_page: int = 3_000) -> str:
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
    except requests.RequestException as exc:
        return f"[Could not fetch {url}: {exc}]"

    soup = BeautifulSoup(response.content, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else "No title"

    if soup.body:
        for tag in soup.body(["script", "style", "img", "input", "noscript", "nav", "footer"]):
            tag.decompose()
        text = soup.body.get_text(separator="\n", strip=True)
    else:
        text = ""

    return (title + "\n\n" + text)[:max_per_page]


def fetch_website_links(url: str) -> list[str]:
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
    except requests.RequestException:
        return []

    soup = BeautifulSoup(response.content, "html.parser")
    links = [a.get("href") for a in soup.find_all("a", href=True)]
    # Resolve protocol-relative URLs
    resolved = []
    base = url.rstrip("/")
    for link in links:
        if link.startswith("//"):
            link = "https:" + link
        elif link.startswith("/"):
            # Use the scheme+host from the base URL
            from urllib.parse import urlparse
            parsed = urlparse(base)
            link = f"{parsed.scheme}://{parsed.netloc}{link}"
        resolved.append(link)
    return [l for l in resolved if l.startswith("http")]
