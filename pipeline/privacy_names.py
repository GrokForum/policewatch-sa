"""Privacy rule 3 check: private people in the Madlanga Commission story.

Private people who are accused, arrested, out on bail or referred for criminal
investigation are referred to by initials or a description. Their names are
stored here only as SHA-256 hashes of the lower-case surname or full name, so
this file does not itself carry the names. A hit outside a source URL fails
the gate. Source URLs are kept as published (privacy rule 8).
"""
import hashlib
import re

# Hashes of the lower-case names (surname, and full name) of private people
# accused or referred in the Madlanga Commission / ad hoc committee story,
# including a private businessman charged by the commission and a junior officer
# who testified. The given name of the junior officer is not hashed because a
# senior public official shares it.
# Only the narrative datasets are checked: a police station is also named after
# one of these surnames, so station tables legitimately contain it.
PRIVATE_NAME_HASHES = frozenset({
    "d26510645982daf7b0da7005a787ba1d81152939ba8e116a835a63fef766db81",
    "a4dca694ce44dd09a2975d1d95087a6f0fb68624023615eb4d0cb53e69db5c5a",
    "d10a5f4a2bf2ad9fbac6f95d2f707e3c5cbba2ed01a1b3080724580a22f03043",
    "a247681e6cdde53e207de4a7a39c2e4b36bcc8e794c74bcb8f841f8051639b24",
    "d7ac977bdf92d327fe450fcb3f1981d189cf313eea0eaff718f9992de8f892f8",
    "5e5f1f682a269944eaf14ed665b8890f2dc20375e65abf56c2de6a0d17a6b36a",
})

CHECKED_FILES = ("oversight_timeline.json", "leadership.json", "politician_links.json", "madlanga.json")
URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
WORD_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")


def _h(word: str) -> str:
    return hashlib.sha256(word.encode("utf-8")).hexdigest()


def strip_urls(text: str) -> str:
    return URL_RE.sub(" ", text)


def hits(text: str) -> int:
    """Count private-person name tokens outside URLs."""
    words = WORD_RE.findall(strip_urls(text).lower().replace("\u2019", "'"))
    return sum(1 for w in words if _h(w) in PRIVATE_NAME_HASHES)


def findings_in_json(doc) -> list:
    out = []

    def walk(v, where):
        if isinstance(v, str):
            if hits(v):
                out.append(f"{where}: names a private person who must be referred to by initials")
        elif isinstance(v, dict):
            for k, x in v.items():
                if isinstance(k, str) and hits(k):
                    out.append(f"{where}: field name names a private person")
                walk(x, f"{where}.{k}")
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{where}[{i}]")

    walk(doc, "")
    return out
