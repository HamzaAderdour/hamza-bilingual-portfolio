import re

# Function words carry more signal than project names, technologies, or place names.
WORDS = {
    "en": frozenset("a an and are as at by can could did does for from has have he his how i in is it its of on or should the their them then there they this to was were what when which who will with would you your".split()),
    "fr": frozenset("au aux avec ce ces cet cette chez dans de des du elle en est et il la le les leur lui nous ont ou par pas pour qu que quel quelle quelles quels qui sa se ses son sont sous sur un une vos votre vous".split()),
}
WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def detected_language(text, *, minimum=2, limit=None):
    words = WORD.findall(text.casefold())[:limit]
    en = sum(word in WORDS["en"] for word in words)
    fr = sum(word in WORDS["fr"] for word in words)
    if en >= minimum and en >= 2 * fr and en - fr >= 2:
        return "en"
    if fr >= minimum and fr >= 2 * en and fr - en >= 2:
        return "fr"
    return None


def reply_language(message, ui_language, *, lock=False):
    if lock:
        return ui_language
    words = " ".join(WORD.findall(message.casefold()))
    if words in {"hello", "hi", "hey"}:
        return "en"
    if words in {"bonjour", "salut", "cava", "ça va", "bonjour ça va", "salam", "labas", "labas 3lik", "salam labas"} or re.match(r"^(fin|fayn) kay", words):
        return "fr"
    detected = detected_language(message)
    if detected:
        return detected
    if re.match(r"^(?:write|implement|generate|explain|tell me|describe)\b", words) or "weakness" in words:
        return "en"
    if re.match(r"^(?:écris|écrivez|implémente|génère|explique|décris)\b", words):
        return "fr"
    return ui_language
