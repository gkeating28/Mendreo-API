"""Make a model reply match the writing rules the prompt already states."""

from __future__ import annotations

import re

_DASHES = {
    "\u2014": " - ",
    "\u2013": "-",
    "\u2003": " ",
    "\u2002": " ",
    "\u2001": " ",
    "\u2000": " ",
}

# Longer forms first so "recognized" is not partly matched as "recognize".
_SPELLINGS = (
    ("recognizing", "recognising"),
    ("recognized", "recognised"),
    ("recognizes", "recognises"),
    ("recognize", "recognise"),
    ("behaviors", "behaviours"),
    ("behavioral", "behavioural"),
    ("behavior", "behaviour"),
    ("favorites", "favourites"),
    ("favorite", "favourite"),
    ("favored", "favoured"),
    ("favor", "favour"),
    ("colors", "colours"),
    ("colored", "coloured"),
    ("color", "colour"),
    ("centers", "centres"),
    ("centered", "centred"),
    ("center", "centre"),
    ("defenses", "defences"),
    ("defense", "defence"),
    ("offenses", "offences"),
    ("offense", "offence"),
    ("canceled", "cancelled"),
    ("canceling", "cancelling"),
    ("modeled", "modelled"),
    ("modeling", "modelling"),
    ("labeled", "labelled"),
    ("labeling", "labelling"),
    ("fulfill", "fulfil"),
    ("analyzed", "analysed"),
    ("analyzing", "analysing"),
    ("analyze", "analyse"),
)

_SPELLING_MAP = {american: british for american, british in _SPELLINGS}
_SPELLING_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(word) for word, _british in _SPELLINGS) + r")\b",
    re.IGNORECASE,
)


def _match_case(source: str, replacement: str) -> str:
    if source.isupper():
        return replacement.upper()
    if source[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def reply_ends_mid_sentence(text: str | None) -> bool:
    """True when a reply has words but no full stop, question mark, or exclamation mark."""
    stripped = (text or "").strip()
    if not stripped:
        return False
    return re.search(r"[.?!]['\u2019\u201d\")\]]*$", stripped) is None


# "Let's try" is how a step asks for another attempt at its own work, such as
# more factual wording. Only opening a new activity counts.
_ACTIVITY_PATTERNS = (
    re.compile(r"\b(?:let'?s|let us)\s+(?:start|begin)\b", re.IGNORECASE),
    re.compile(r"\b(?:a|another|new|short|different)\s+exercise\b", re.IGNORECASE),
    re.compile(r"\bthis exercise will\b", re.IGNORECASE),
    re.compile(
        r"\b(?:we(?:'|’)ll|we will|let(?:'|’)s|i(?:'|’)ll|i will)\s+"
        r"(?:work on|use|practise|practice)\s+(?:a\s+|an\s+)?"
        r"(?:technique|exercise|practice|activity|strategy|skill|method)\b",
        re.IGNORECASE,
    ),
)

# The official close of a step. "Give it a try" is not this question.
_STEP_READY = re.compile(
    r"\bready (?:for|to) (?:the )?(?:next step|move on|continue|finish|see (?:your|the) summary)\b"
    r"|\bready to finish\b",
    re.IGNORECASE,
)

# A named technique is allowed only when the same idea is already in the step.
_TECHNIQUE_GROUPS = (
    ("reframe", "reframed", "reframing"),
    ("cognitive restructuring",),
    ("cognitive reappraisal",),
    (
        "shift perspective",
        "shift your perspective",
        "shifting perspective",
        "shifting your perspective",
    ),
)

# An offer of help the live step did not name. "Into practice" and "your strategy"
# describe the step's own plan. They are not an offer.
_OFFERED_TERMS = (
    ("grounding",),
    ("breathing", "breathe"),
    ("technique", "techniques"),
    ("strategy", "strategies"),
    ("practice", "practise", "practices", "practises", "practising", "practicing"),
)
# An invitation to do something. The named thing must already be in the step
# instructions. "Let's try that" restates the step's own wording, so "try" is
# not an invitation here.
_OFFER_LEAD = re.compile(
    r"\b(?:work(?:ing)?\s+(?:on|through)|start with|explore)\s+"
    r"(?:(?:a|an|another|some|the|these|those)\s+)?"
    r"([A-Za-z][\w'-]{3,})",
    re.IGNORECASE,
)
_OFFER_SKIP = {
    "that",
    "this",
    "them",
    "they",
    "your",
    "with",
    "some",
    "more",
    "just",
    "what",
    "when",
    "help",
    "together",
    "please",
    "short",
    "simple",
    "little",
}


def _word_is_in_instructions(word: str, instructions: str) -> bool:
    token = (word or "").lower().strip("'")
    if token in _OFFER_SKIP or len(token) < 4:
        return True
    stem = token[:6]
    for other in re.findall(r"[a-z']{4,}", (instructions or "").lower()):
        if other.startswith(stem) or token.startswith(other[:6]):
            return True
    return False


def _unlisted_method_match(text: str, allowed: str) -> str:
    """The first invited word the step instructions do not name."""
    for match in _OFFER_LEAD.finditer(text or ""):
        word = match.group(1)
        if not _word_is_in_instructions(word, allowed):
            return word
    return ""


def _offers_unlisted_method(text: str, allowed: str) -> bool:
    """True when the reply invites something the step instructions do not name."""
    return bool(_unlisted_method_match(text, allowed))


def _offered_as_activity(text: str, group: tuple[str, ...]) -> bool:
    """True when this group is offered as an activity, not merely mentioned."""
    words = "|".join(re.escape(term) for term in group)
    article = re.compile(
        rf"\b(?:a|an|another)\s+(?:[\w'-]+\s+){{0,2}}(?:{words})\b",
        re.IGNORECASE,
    )
    verb = re.compile(
        rf"\b(?:try|offer(?:ing)?|use|using)\s+(?:a|an|the|this|some)?\s*"
        rf"(?:[\w'-]+\s+){{0,2}}(?:{words})\b",
        re.IGNORECASE,
    )
    return bool(article.search(text) or verb.search(text))

_CALLED_ACTIVITY = re.compile(
    r"\b(?:technique|exercise|practice|activity|strategy|skill|method)\s+called\s+"
    r"[\"'\u201c\u2018]?"
    r"([A-Za-z][A-Za-z0-9'’\-]*(?:\s+[A-Za-z][A-Za-z0-9'’\-]*){0,4})",
    re.IGNORECASE,
)


def _contains_term(text: str, term: str) -> bool:
    return re.search(r"\b" + re.escape(term) + r"\b", text, re.IGNORECASE) is not None


def _called_name(raw: str) -> str:
    name = re.sub(r"\s+", " ", raw or "").strip(" \t\"'“”‘’.,;:!?")
    name = re.sub(r"^(?:the|a|an)\s+", "", name, flags=re.IGNORECASE)
    return name.strip()


def _unnamed_technique_match(text: str, allowed: str) -> str:
    """The technique term or called name the step script does not contain."""
    allowed_lower = (allowed or "").lower()
    for group in _TECHNIQUE_GROUPS:
        if any(_contains_term(text, term) for term in group) and not any(
            _contains_term(allowed, term) for term in group
        ):
            return next(term for term in group if _contains_term(text, term))
    for match in _CALLED_ACTIVITY.finditer(text or ""):
        name = _called_name(match.group(1))
        letters = re.sub(r"[^a-z]", "", name.lower())
        if len(letters) < 4:
            continue
        if name.lower() not in allowed_lower:
            return name
    return ""


def _unnamed_technique(text: str, allowed: str) -> bool:
    """True when the reply names a technique the step script does not."""
    return bool(_unnamed_technique_match(text, allowed))


def stay_on_step_catalogue_text() -> str:
    """Live guard text: the retry hint, then the patterns that decide a retry."""
    from .turn_hint import STAY_ON_STEP_HINT

    lines = [
        STAY_ON_STEP_HINT,
        "",
        "The runner retries once with that hint, then holds the reply on the step.",
        "Activity patterns:",
    ]
    for pattern in _ACTIVITY_PATTERNS:
        lines.append(pattern.pattern)
    lines.append("Technique groups:")
    for group in _TECHNIQUE_GROUPS:
        lines.append(", ".join(group))
    lines.append("Offered activities:")
    for group in _OFFERED_TERMS:
        lines.append(", ".join(group))
    return "\n".join(lines)


def _user_session_text(messages) -> str:
    """Words the user wrote in this exercise. Toni's messages are not included."""
    parts = []
    for message in messages or []:
        if isinstance(message, dict):
            role = message.get("role")
            text = message.get("text") or ""
        else:
            role = getattr(message, "role", None)
            text = getattr(message, "text", None) or ""
        if role != "user":
            continue
        stripped = str(text).strip()
        if stripped:
            parts.append(stripped)
    return "\n".join(parts)


def reply_leave_reason(text: str | None, instructions: str | None, messages=None) -> dict | None:
    """Which guard rule matched, or None when the reply stays on the step.

    The checks are the same ones reply_leaves_the_step uses, in the same order.
    ``rule`` names the check. ``match`` is the word or phrase that tripped it.
    Words from the user's own messages are allowed on the same terms as the step text.
    """
    from .summary_confirmation import is_summary_confirmation

    raw = text or ""
    if is_summary_confirmation(raw):
        return None
    user_text = _user_session_text(messages)
    allowed = instructions or ""
    if user_text:
        allowed = f"{allowed}\n{user_text}" if allowed else user_text
    method = _unlisted_method_match(raw, allowed)
    if method:
        return {"rule": "unlisted_method", "match": method}
    offered = _offered_activity_match(raw, allowed)
    if offered:
        return {"rule": "offered_activity", "match": offered}
    unnamed = _unnamed_technique_match(raw, allowed)
    if _STEP_READY.search(raw) and not unnamed:
        return None
    for pattern in _ACTIVITY_PATTERNS:
        found = pattern.search(raw)
        if found and not pattern.search(allowed):
            return {"rule": "activity", "match": found.group(0)}
    # "A method called thought defusion" is a different activity.
    # "Reframe that thought" is not, unless the reply asks them to switch into it.
    called = _called_name_match(raw, allowed)
    if called:
        return {"rule": "called_activity", "match": called}
    attempt = re.search(r"\b(?:give it a try|ready to try)\b", raw, re.IGNORECASE)
    if unnamed and attempt:
        return {"rule": "unnamed_technique", "match": unnamed}
    return None


def reply_leaves_the_step(text: str | None, instructions: str | None, messages=None) -> bool:
    """True when a reply starts an activity the live step does not name.

    A summary the user can confirm, and the question that asks if they are
    ready for the next step, are how a step finishes. They stay.
    """
    return reply_leave_reason(text, instructions, messages) is not None


def _offered_activity_match(text: str, allowed: str) -> str:
    """The offered term the live step does not name. Empty when none is offered."""
    for group in _OFFERED_TERMS:
        found = next((term for term in group if _contains_term(text, term)), "")
        if not found:
            continue
        if any(_contains_term(allowed, term) for term in group):
            continue
        if group[0] in {"grounding", "breathing"}:
            return found
        if _offered_as_activity(text, group):
            return found
    return ""


def _offered_activity_missing(text: str, allowed: str) -> bool:
    """True when the reply offers a technique the live step does not name."""
    return bool(_offered_activity_match(text, allowed))


def _called_name_match(text: str, allowed: str) -> str:
    allowed_lower = (allowed or "").lower()
    for match in _CALLED_ACTIVITY.finditer(text or ""):
        name = _called_name(match.group(1))
        letters = re.sub(r"[^a-z]", "", name.lower())
        if len(letters) < 4:
            continue
        if name.lower() not in allowed_lower:
            return name
    return ""


def _called_name_missing(text: str, allowed: str) -> bool:
    return bool(_called_name_match(text, allowed))


# Longer forms first, so "thank you for sharing" is not cut back to "thank you for".
_OPENER_PHRASE = re.compile(
    r"^(?:thank you for sharing|thanks for sharing|thank you for|it sounds like)(?:\s+that)?",
    re.IGNORECASE,
)


def _word_count(text: str) -> int:
    return len((text or "").split())


def _sentences(text: str) -> list[str]:
    return [
        part.strip()
        for part in re.split(r"(?<=[.!?])\s+", (text or "").strip())
        if part.strip()
    ]


def _is_only_a_question(text: str) -> bool:
    sentences = _sentences(text)
    return len(sentences) == 1 and sentences[0].endswith("?")


def _capitalize_first(text: str) -> str:
    chars = list(text)
    for index, char in enumerate(chars):
        if char.isalpha():
            chars[index] = char.upper()
            return "".join(chars)
    return text


def _strip_would_gut(original: str, candidate: str) -> bool:
    """A strip that leaves almost nothing, or only the closing question, is refused."""
    if _word_count(candidate) < 12:
        return True
    if len(_sentences(original)) >= 2 and _is_only_a_question(candidate):
        return True
    return False


def _strip_banned_openings(text: str) -> str:
    """Drop a leading filler sentence, or only the filler phrase when the sentence has more in it.

    A phrase cut that would leave fewer than 12 words, or a single question when the
    reply had two or more sentences, is not applied.
    """
    cleaned = text.strip()
    previous = None
    while cleaned and cleaned != previous:
        previous = cleaned
        match = _OPENER_PHRASE.match(cleaned)
        if not match:
            break
        rest = cleaned[match.end():].lstrip(" \t,:")
        if rest[:1] in ".?!":
            nxt = re.sub(r"^[.?!]+\s*", "", rest).strip()
            if not nxt:
                break
            cleaned = nxt
            continue
        candidate = _capitalize_first(rest)
        if _strip_would_gut(cleaned, candidate):
            break
        cleaned = candidate
    return cleaned


def normalise_reply(text: str | None) -> str | None:
    if not text:
        return text
    for dash, replacement in _DASHES.items():
        text = text.replace(dash, replacement)

    def _spell(match: re.Match) -> str:
        word = match.group(0)
        replacement = _SPELLING_MAP[word.lower()]
        return _match_case(word, replacement)

    text = _SPELLING_PATTERN.sub(_spell, text)
    stripped = _strip_banned_openings(text)
    if stripped:
        text = stripped
    return re.sub(r"[ \t]{2,}", " ", text)
