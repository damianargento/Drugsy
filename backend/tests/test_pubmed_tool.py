import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from unittest.mock import patch, MagicMock
from tools.query_pubmed_api import _search_ids, _fetch_articles

XML = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>12345</PMID>
<Article><ArticleTitle>Warfarin and amiodarone interaction</ArticleTitle>
<Abstract><AbstractText>Amiodarone increases INR.</AbstractText></Abstract>
<AuthorList><Author><LastName>Smith</LastName><Initials>J</Initials></Author></AuthorList>
<Journal><JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue></Journal>
</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"""

def test_fetch_parses_structured_reference():
    resp = MagicMock(content=XML); resp.raise_for_status = lambda: None
    with patch("tools.query_pubmed_api.requests.get", return_value=resp):
        arts = _fetch_articles(["12345"])
    assert arts[0]["pmid"] == "12345" and arts[0]["year"] == "2024"
    assert "amiodarone" in arts[0]["title"].lower()
    assert arts[0]["url"].endswith("/12345/")

def test_search_ids():
    resp = MagicMock(); resp.raise_for_status = lambda: None
    resp.json = lambda: {"esearchresult": {"idlist": ["1", "2"]}}
    with patch("tools.query_pubmed_api.requests.get", return_value=resp):
        assert _search_ids("warfarin", 6) == ["1", "2"]
