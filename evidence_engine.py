import os
import re
import requests
from html import unescape
from urllib.parse import quote

HEADERS = {
    "User-Agent": "VERITAS-AI/3.0"
}


def clean_text(text):
    if not text:
        return ""

    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def get_keywords(text):
    stop_words = {
        "the", "is", "are", "was", "were", "a", "an",
        "and", "or", "of", "to", "in", "on", "for",
        "with", "by", "that", "this", "it", "as",
        "from", "be", "has", "have", "had"
    }

    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    return {
        word for word in words
        if len(word) > 2 and word not in stop_words
    }


def relevance_score(claim, evidence):
    claim_words = get_keywords(claim)
    evidence_words = get_keywords(evidence)

    if not claim_words:
        return 0

    overlap = claim_words.intersection(evidence_words)

    return round(
        len(overlap) / len(claim_words) * 100, 2
    )


def search_wikipedia(claim):
    url = "https://en.wikipedia.org/w/api.php"

    params = {
        "action": "query",
        "list": "search",
        "srsearch": claim,
        "format": "json",
        "srlimit": 5
    }

    try:
        response = requests.get(
            url, params=params,
            headers=HEADERS, timeout=15
        )
        response.raise_for_status()

        data = response.json()
        results = []

        for item in data.get("query", {}).get("search", []):
            title = item.get("title", "")
            snippet = clean_text(item.get("snippet", ""))

            results.append({
                "title": title,
                "snippet": snippet,
                "url": "https://en.wikipedia.org/wiki/"
                       + quote(title.replace(" ", "_")),
                "source": "Wikipedia",
                "relevance": relevance_score(
                    claim, title + " " + snippet
                )
            })

        return results

    except requests.RequestException:
        return []


def search_crossref(claim):
    url = "https://api.crossref.org/works"

    params = {
        "query.bibliographic": claim,
        "rows": 5
    }

    try:
        response = requests.get(
            url, params=params,
            headers=HEADERS, timeout=20
        )
        response.raise_for_status()

        data = response.json()
        results = []

        for item in data.get("message", {}).get("items", []):
            titles = item.get("title", [])

            if not titles:
                continue

            title = clean_text(titles[0])
            abstract = clean_text(item.get("abstract", ""))
            doi = item.get("DOI", "")

            link = (
                "https://doi.org/" + doi
                if doi else item.get("URL", "")
            )

            results.append({
                "title": title,
                "snippet": abstract[:600] if abstract
                           else "Abstract not available.",
                "url": link,
                "source": "Crossref",
                "relevance": relevance_score(
                    claim, title + " " + abstract
                )
            })

        return results

    except requests.RequestException:
        return []


def search_fact_checks(claim):
    api_key = os.getenv("GOOGLE_FACT_CHECK_API_KEY")

    if not api_key:
        return []

    url = (
        "https://factchecktools.googleapis.com/"
        "v1alpha1/claims:search"
    )

    params = {
        "query": claim,
        "key": api_key,
        "pageSize": 10
    }

    try:
        response = requests.get(
            url, params=params,
            headers=HEADERS, timeout=20
        )
        response.raise_for_status()

        data = response.json()
        results = []

        for item in data.get("claims", []):
            for review in item.get("claimReview", []):
                publisher = review.get("publisher", {})

                results.append({
                    "claim": item.get("text", ""),
                    "claimant": item.get("claimant", ""),
                    "publisher": publisher.get("name", "Unknown"),
                    "rating": review.get(
                        "textualRating", "Not provided"
                    ),
                    "title": review.get("title", ""),
                    "review_date": review.get("reviewDate", ""),
                    "url": review.get("url", ""),
                    "source": "Published Fact Check"
                })

        return results

    except requests.RequestException:
        return []


def search_evidence(claim):
    results = []
    errors = []

    for name, search_function in [
        ("Wikipedia", search_wikipedia),
        ("Crossref", search_crossref)
    ]:
        try:
            results.extend(search_function(claim))
        except Exception:
            errors.append(name + " search failed")

    unique_results = []
    seen = set()

    for item in results:
        key = item.get("url", "")

        if key and key not in seen:
            seen.add(key)
            unique_results.append(item)

    unique_results.sort(
        key=lambda item: item["relevance"],
        reverse=True
    )

    try:
        fact_checks = search_fact_checks(claim)
    except Exception:
        fact_checks = []
        errors.append("Fact-check search failed")

    return {
        "results": unique_results,
        "fact_checks": fact_checks,
        "status": (
            "Evidence retrieved"
            if unique_results or fact_checks
            else "No evidence retrieved"
        ),
        "errors": errors
    }