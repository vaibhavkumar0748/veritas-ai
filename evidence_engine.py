import requests
import re
from html import unescape

WIKI_API = "https://en.wikipedia.org/w/api.php"
CROSSREF_API = "https://api.crossref.org/works"

HEADERS = {
    "User-Agent": "VeritasAI/2.0 (educational research project)"
}

STOPWORDS = {
    "the", "and", "are", "was", "were", "for",
    "that", "this", "with", "from", "have", "has",
    "had", "into", "about", "their", "they", "them",
    "which", "will", "would", "could", "should",
    "being", "been", "its", "who", "what", "when",
    "where", "how", "why", "can", "may", "might"
}


def clean_text(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return unescape(text).strip()


def get_keywords(text):
    words = re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
    return set(words) - STOPWORDS


def relevance_score(claim, evidence):
    claim_words = get_keywords(claim)
    evidence_words = get_keywords(evidence)

    if not claim_words:
        return 0

    overlap = claim_words.intersection(evidence_words)

    return round(
        len(overlap) / len(claim_words) * 100
    )


def search_wikipedia(claim):
    params = {
        "action": "query",
        "list": "search",
        "srsearch": claim,
        "format": "json",
        "srlimit": 4
    }

    response = requests.get(
        WIKI_API,
        params=params,
        headers=HEADERS,
        timeout=15
    )
    response.raise_for_status()

    results = response.json().get(
        "query", {}
    ).get("search", [])

    evidence = []

    for item in results:
        title = item.get("title", "")
        snippet = clean_text(item.get("snippet", ""))

        url = (
            "https://en.wikipedia.org/wiki/"
            + requests.utils.quote(title.replace(" ", "_"))
        )

        evidence.append({
            "source": "Wikipedia",
            "title": title,
            "snippet": snippet,
            "url": url,
            "relevance": relevance_score(
                claim, title + " " + snippet
            )
        })

    return evidence


def search_crossref(claim):
    params = {
        "query.bibliographic": claim,
        "rows": 3
    }

    response = requests.get(
        CROSSREF_API,
        params=params,
        headers=HEADERS,
        timeout=15
    )
    response.raise_for_status()

    items = response.json().get(
        "message", {}
    ).get("items", [])

    evidence = []

    for item in items:
        titles = item.get("title", [])
        if not titles:
            continue

        title = titles[0]

        abstract = clean_text(
            item.get("abstract", "")
        )

        authors = item.get("author", [])
        author_name = ""

        if authors:
            author_name = authors[0].get(
                "family", ""
            )

        doi = item.get("DOI", "")

        if doi:
            url = "https://doi.org/" + doi
        else:
            url = item.get("URL", "")

        evidence.append({
            "source": "Crossref",
            "title": title,
            "snippet": (
                f"Author: {author_name}. "
                + (abstract[:500] if abstract else
                   "Abstract not available.")
            ),
            "url": url,
            "relevance": relevance_score(
                claim, title + " " + abstract
            )
        })

    return evidence


def search_evidence(claim):
    evidence = []
    errors = []

    try:
        evidence.extend(search_wikipedia(claim))
    except requests.RequestException as error:
        errors.append("Wikipedia search unavailable.")

    try:
        evidence.extend(search_crossref(claim))
    except requests.RequestException as error:
        errors.append("Crossref search unavailable.")

    evidence.sort(
        key=lambda item: item["relevance"],
        reverse=True
    )

    if evidence:
        status = "Evidence retrieved"
    else:
        status = "No evidence retrieved"

    return {
        "claim": claim,
        "evidence": evidence,
        "status": status,
        "errors": errors
    }