"""
api_client.py
-------------
APIs to fetch free research papers from open sources.

Implemented:
- arXiv
- PubMed (E-utilities, basic)

Stubs (return empty for now, extend later if you want):
- Semantic Scholar
- DOAJ
"""

import requests
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import List


@dataclass
class Paper:
    title: str
    authors: str
    year: int
    abstract: str
    source: str
    url: str
    pdf_url: str


# ------------------------ arXiv ------------------------ #

def search_arxiv(query: str, year_from: int, year_to: int, max_results: int = 50) -> List[Paper]:
    """
    Search arXiv using its public API.
    Returns a list of Paper objects.
    """
    url = "http://export.arxiv.org/api/query"
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    xml_data = resp.text

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_data)

    results: List[Paper] = []

    for entry in root.findall("atom:entry", ns):
        title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
        summary = (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip()

        published = entry.findtext("atom:published", default="", namespaces=ns) or ""
        year = None
        if len(published) >= 4 and published[:4].isdigit():
            year = int(published[:4])
        else:
            year = 0

        if year and (year < year_from or year > year_to):
            continue

        author_elems = entry.findall("atom:author", ns)
        authors = ", ".join(
            (a.findtext("atom:name", default="", namespaces=ns) or "").strip()
            for a in author_elems
        )

        # Main URL
        link_url = ""
        pdf_url = ""
        for link in entry.findall("atom:link", ns):
            rel = link.attrib.get("rel", "")
            href = link.attrib.get("href", "")
            if rel == "alternate" and not link_url:
                link_url = href
            if "pdf" in href:
                pdf_url = href

        if not link_url and pdf_url:
            link_url = pdf_url

        paper = Paper(
            title=title,
            authors=authors,
            year=year,
            abstract=summary,
            source="arXiv",
            url=link_url,
            pdf_url=pdf_url,
        )
        results.append(paper)

    return results


# ------------------------ PubMed ------------------------ #

def search_pubmed(query: str, year_from: int, year_to: int, max_results: int = 30) -> List[Paper]:
    """
    Basic PubMed search using E-utilities.
    We:
    1) call esearch to get IDs
    2) call efetch to get details (XML)
    NOTE: PubMed is mostly abstracts; PDF links often depend on journal site.
    We will include article URL if available.
    """
    # Step 1: esearch
    esearch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    esearch_params = {
        "db": "pubmed",
        "term": query,
        "retmode": "json",
        "retmax": max_results,
        "mindate": year_from,
        "maxdate": year_to,
    }

    r = requests.get(esearch_url, params=esearch_params, timeout=20)
    r.raise_for_status()
    data = r.json()
    id_list = data.get("esearchresult", {}).get("idlist", [])
    if not id_list:
        return []

    # Step 2: efetch to get article details
    efetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    efetch_params = {
        "db": "pubmed",
        "id": ",".join(id_list),
        "retmode": "xml",
    }

    r2 = requests.get(efetch_url, params=efetch_params, timeout=20)
    r2.raise_for_status()
    xml_data = r2.text

    root = ET.fromstring(xml_data)
    results: List[Paper] = []

    # XML structure: PubmedArticleSet / PubmedArticle
    for article in root.findall("PubmedArticle"):
        # Default values
        title = ""
        abstract_text = ""
        authors = []
        year = 0
        url = ""
        pdf_url = ""

        article_meta = article.find(".//Article")
        if article_meta is None:
            continue

        title_elem = article_meta.find("ArticleTitle")
        if title_elem is not None:
            title = "".join(title_elem.itertext()).strip()

        abstract_elem = article_meta.find("Abstract/AbstractText")
        if abstract_elem is not None:
            abstract_text = "".join(abstract_elem.itertext()).strip()

        # Authors
        for author in article_meta.findall("AuthorList/Author"):
            last = author.findtext("LastName", default="")
            fore = author.findtext("ForeName", default="")
            name = " ".join([fore, last]).strip()
            if name:
                authors.append(name)

        # Year (try ArticleDate first, then Journal pub date)
        year_text = article_meta.findtext("ArticleDate/Year") or article_meta.findtext(
            "Journal/JournalIssue/PubDate/Year"
        )
        if year_text and year_text.isdigit():
            year = int(year_text)
        else:
            year = 0

        # ArticleIdList for URL/DOI
        article_ids = article.findall(".//ArticleIdList/ArticleId")
        for aid in article_ids:
            id_type = aid.attrib.get("IdType", "")
            value = (aid.text or "").strip()
            if id_type == "doi":
                url = f"https://doi.org/{value}"
            elif id_type == "pubmed":
                if not url:
                    url = f"https://pubmed.ncbi.nlm.nih.gov/{value}/"

        paper = Paper(
            title=title or "(No title)",
            authors=", ".join(authors),
            year=year,
            abstract=abstract_text,
            source="PubMed",
            url=url,
            pdf_url=pdf_url,  # Often has to be resolved via journal site
        )
        # If year filtering is strict:
        if year == 0 or (year_from <= year <= year_to):
            results.append(paper)

    return results


# ---------------- Semantic Scholar (stub) ---------------- #

def search_semantic_scholar(query: str, year_from: int, year_to: int, max_results: int = 20) -> List[Paper]:
    """
    Placeholder for Semantic Scholar API.
    Their official Graph API requires an API key.
    You can extend this function using their docs and your personal key.
    For now, returns an empty list.
    """
    # TODO: implement using Semantic Scholar API and user's API key
    return []


# ------------------------ DOAJ (stub) ------------------------ #

def search_doaj(query: str, year_from: int, year_to: int, max_results: int = 20) -> List[Paper]:
    """
    Placeholder for DOAJ search.
    DOAJ has an API for open access articles.
    You can extend this function by calling their /search/articles endpoint.
    For now, returns an empty list.
    """
    # TODO: implement DOAJ API
    return []


# ------------------------ Combined search ------------------------ #

def search_all_sources(query: str, year_from: int, year_to: int, max_results: int) -> List[Paper]:
    """
    All sources ko call karo, results merge karo,
    duplicates hatao, fir max_results tak cut karo.
    """
    results: List[Paper] = []

    # 1) Har source se zyada se zyada results laane ki koshish
    try:
        arxiv_res = search_arxiv(query, year_from, year_to, max_results=max_results)
        results.extend(arxiv_res)
    except Exception as e:
        print("[ERROR] arXiv search failed:", e)

    try:
        pubmed_res = search_pubmed(query, year_from, year_to, max_results=max_results)
        results.extend(pubmed_res)
    except Exception as e:
        print("[ERROR] PubMed search failed:", e)

    # TODO: future me Semantic Scholar / DOAJ bhi yaha add kar sakte ho

    # 2) Duplicate hatao (same URL ko ek hi baar rakho)
    unique_by_url = {}
    for p in results:
        key = p.url or p.title  # agar URL na ho to title se dedupe
        if key not in unique_by_url:
            unique_by_url[key] = p

    unique_results = list(unique_by_url.values())

    # 3) Agar results max_results se zyada hain to cut karo
    if len(unique_results) > max_results:
        unique_results = unique_results[:max_results]

    return unique_results
