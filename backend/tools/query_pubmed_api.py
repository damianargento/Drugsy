"""PubMed lookup without ephemeral RAG.

Returns structured references (PMID, title, authors, year, abstract excerpt)
so citations in the final answer can be checked against what was retrieved.
No local embedding model, no vector DB, no second LLM synthesis.
"""
import xml.etree.ElementTree as ET
import requests
from langchain_core.tools import tool

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
MAX_ARTICLES = 6
ABSTRACT_CHARS = 1200
TIMEOUT = 15

def _search_ids(query: str, max_results: int) -> list:
    r = requests.get(f"{EUTILS}/esearch.fcgi", params={
        "db": "pubmed", "term": query, "retmode": "json",
        "retmax": max_results, "sort": "relevance",
        "tool": "AmpliaDoc", "email": "drugsyai@gmail.com",
    }, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json().get("esearchresult", {}).get("idlist", [])

def _fetch_articles(ids: list) -> list:
    r = requests.get(f"{EUTILS}/efetch.fcgi", params={
        "db": "pubmed", "id": ",".join(ids), "retmode": "xml",
        "tool": "AmpliaDoc", "email": "drugsyai@gmail.com",
    }, timeout=TIMEOUT)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    articles = []
    for art in root.findall(".//PubmedArticle"):
        pmid = art.findtext(".//PMID") or "Unknown"
        title = "".join(art.find(".//ArticleTitle").itertext()) if art.find(".//ArticleTitle") is not None else "No title"
        year = art.findtext(".//PubDate/Year") or art.findtext(".//ArticleDate/Year") or ""
        authors = []
        for a in art.findall(".//Author")[:4]:
            last, initials = a.findtext("LastName"), a.findtext("Initials")
            if last:
                authors.append(f"{last} {initials or ''}".strip())
        abstract = " ".join(
            "".join(e.itertext()) for e in art.findall(".//AbstractText")
        ).strip()[:ABSTRACT_CHARS]
        articles.append({
            "pmid": pmid, "title": title.strip(), "authors": authors,
            "year": year, "abstract_excerpt": abstract,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        })
    return articles

@tool
def query_pubmed_api(query: str) -> str:
    """Search PubMed for scientific articles. Returns structured references
    with PMID, title, authors, year and abstract excerpt.

    Use focused queries (drug + drug + interaction, or condition + treatment).
    Cite only PMIDs returned here, with their exact title/authors/year.
    If nothing relevant comes back, say so instead of inventing references.
    """
    try:
        ids = _search_ids(query, MAX_ARTICLES)
        if not ids:
            return f"No PubMed articles found for '{query}'."
        articles = _fetch_articles(ids)
    except Exception as e:
        return f"PubMed lookup failed ({type(e).__name__}). Answer without PubMed references and say the lookup failed."
    lines = [f"PubMed results for '{query}' ({len(articles)} articles). Cite only these PMIDs:"]
    for a in articles:
        lines.append(
            f"\n[PMID {a['pmid']}] {a['title']} — {', '.join(a['authors'])} ({a['year']}) {a['url']}"
            f"\nAbstract: {a['abstract_excerpt']}"
        )
    return "\n".join(lines)
