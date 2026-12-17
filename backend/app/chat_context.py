"""Prioritize the portfolio facts each model request needs."""
import json
import re
import unicodedata


ALIASES = {
    "leyton": "leyton smart city smartcity",
    "nour": "nour aerovelo",
    "viseo": "viseo givenchy anaplan",
    "bidconnect": "bidconnect",
    "camunda": "camunda",
    "hotel": "hotel",
    "avm": "avm immobili",
}


def folded(value):
    return "".join(
        char for char in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(char)
    )


def project_rows(context):
    return [row for row in context if row.get("category") in {"personal", "internship"}]


def project_matches(context, message):
    words = folded(message)
    aliases = [terms.split() for terms in ALIASES.values() if any(
        re.search(rf"\b{term}\w*\b", words) for term in terms.split()
    )]
    matches = []
    for row in project_rows(context):
        identity = folded(" ".join(str(row.get(key) or "") for key in (
            "name", "organization", "title_en", "title_fr",
        )))
        if any(any(term in identity for term in group) for group in aliases):
            matches.append(row)
    return matches


def bounded(value, length):
    value = value.strip()
    if len(value) <= length:
        return value
    prefix = value[:length].rsplit(" ", 1)[0]
    return (prefix or value[:length]) + "…"


def compact_evidence(context, question, language):
    selected = project_matches(context, question)
    projects = selected or project_rows(context)[:8]
    selected_sources = {row["source"] for row in selected if "source" in row}
    excerpts = [row for row in context if row.get("excerpt") and (
        not selected_sources or row.get("source") in selected_sources
    )]
    items = []
    for row in projects:
        fields = ("source", "name", "category", "organization", f"title_{language}",
                  f"role_{language}", f"period_{language}", f"summary_{language}")
        item = {key: bounded(row[key], 320 if key.startswith("summary_") else 100) for key in fields if isinstance(row.get(key), str)}
        item["stack"] = [bounded(tag, 45) for tag in (row.get("stack") or [])[:8]]
        if selected:
            item["metrics"] = [bounded(metric, 130) for metric in (row.get("metrics") or [])[:4]]
        items.append(item)
    # Keep relevant project metadata even when embedding or vector retrieval times out.
    for row in excerpts[:2 if selected else 1]:
        items.append({"source": row.get("source"), "heading": bounded(row.get("heading") or "", 100),
                      "excerpt": bounded(row["excerpt"], 520)})
    if not items:
        items.extend(row for row in context if "experience" in row)
    return items


def compact_profile(profile, language):
    return {
        "bio": {language: profile["bio"][language]},
        "education": [row[language] for row in profile["education"][:3]],
        "skills": [bounded(row["name"], 45) for row in profile["skills"][:24]],
        "languages": profile["languages"],
    }


def portfolio_fallback(context, message, language, sources):
    """Return documented facts only when the visitor asked about the portfolio."""
    words = folded(message)
    english = language == "en"
    projects = project_rows(context)
    selected = project_matches(context, message)
    if re.search(r"\b(?:certifications?|certifie|certified)\b", words):
        text = (
            "Hamza’s published profile doesn’t verify that certification. You can ask him directly about any credentials outside the portfolio."
            if english else
            "Le profil public de Hamza ne confirme pas cette certification. Vous pouvez lui demander directement quels autres titres il détient."
        )
        return text, []
    if re.search(r"\bgoogle\b", words) and re.search(r"\b(?:internship|stage|kubernetes|migration)\b", words):
        text = (
            "Hamza’s published experience doesn’t list an internship or a Kubernetes migration at Google."
            if english else
            "Le parcours public de Hamza ne mentionne ni stage ni migration Kubernetes chez Google."
        )
        return text, []
    if not selected:
        if re.search(r"\b(?:resume pour les rh|hr summary|internships|experiences?)\b", words):
            selected = [row for row in projects if row["category"] == "internship"][:3]
        elif re.search(r"\b(?:portfolio|projets?|projects?|realisations?)\b", words):
            selected = [row for row in projects if row["category"] == "personal"][:3]
        else:
            return None
    if not selected:
        return None

    intro = "Here’s what the published portfolio documents." if english else "Voici ce que documente le portfolio public."
    lines = []
    citations = []
    for row in selected[:3]:
        title = row.get(f"title_{language}") or row.get("name")
        summary = row.get(f"summary_{language}")
        stack = (row.get("stack") or [])[:8]
        if not title or not (summary or stack):
            continue
        detail = bounded(summary, 360) if summary else ", ".join(stack)
        lines.append(f"- **{bounded(title, 120)}** — {detail}")
        citation = sources.get(row.get("source"))
        if citation and citation not in citations:
            citations.append(citation)
    if not lines:
        return None
    if re.search(r"\b(?:confidential|confidentiel\w*|nda|proprietary)\b", words):
        intro = (
            "The portfolio links to a sanitized public case study. Its public description supports the summary below."
            if english else
            "Le portfolio renvoie vers une étude de cas publique anonymisée. Voici ce que décrit sa version publique."
        )
    if re.search(r"\b(?:latency|latence|revenue|chiffre d affaires|impact financier)\b", words):
        intro = (
            "The summaries below describe the work. They don’t establish the exact latency or business impact you asked for."
            if english else
            "Les résumés ci-dessous présentent les travaux. Ils n’établissent pas la latence exacte ni l’impact financier demandé."
        )
    return "\n\n".join([intro, "\n".join(lines)]), citations
