"""Internal-dialogue check for public surfaces (owner rule of 29 Dec 2026).

Public pages and repository documents must not carry internal dialogue: agent,
bot or review names in a role position, transfer-note wording, request ids such as
"ask-" followed by an id, chat message ids such as a "t" number "u", or approval
short-hand such as "owner" followed by "GO".

Agent names are stored as SHA-256 hashes of the lower-case name so this file does
not publish them. Sister-site names (for example CrimeWatch SA) are public product
names and are not flagged.
"""
import hashlib
import re

AGENT_NAME_HASHES = frozenset({
    "2ef14060f7c45647e680cd38ab4c19cd04ac834ee9fbf305258003a7e99605d9",
    "34a4192e9a79e9a9d75e2cc8039cc7915ca952e7dec3b77582142e915dc47c23",
    "3afa0e9494c4b151fb66cdbf86dff2658095e683779cd46a0d905da38b7bcb29",
    "3d1bb9f68e6ac157317fdbd21d3a0c0c7e8caf8579ca7209f9db69e19861fce3",
    "47a7db1ca5e0b95db0cd0b3d54b932535d3e74013fe97c767b324db89793555b",
    "4aa59b5a3761c43828cf2c0f44a385d94d078934936482f66e573cb444e7e481",
    "850ca8e0ec3f2106b6a230cd36a86cf163b3b005dd2b6c94eafaf604cbdf03a8",
    "9b86d2cdb5a009d3da9101ebf7b37365dd24af106f520c6731b51a05add39171",
    "a01e7b27894b0a59510a675d78228eb0101758c764edf482046229b5a04d81ae",
    "a1e832187cff64f67dc72a277d910089be8bb8b46cab3f3c3dc5ea70694ada26",
    "ad09f5d898f29ed646373f116cd847bd6bedc99b58b5b1bc72dfb27f731db8bb",
    "dcd79ebce907b98a97ac818318c9e467731e44068412590ea34280dcadcf02d9",
})

PATTERNS = (
    ("transfer-note wording", re.compile(r"\bhand[\s\-]?offs?\b", re.I)),
    ("request id", re.compile(r"\bask-[a-z0-9]{5,}\b", re.I)),
    ("chat message id", re.compile(r"(?<![\w-])t\d{1,5}u\b", re.I)),
    ("internal approval short-hand", re.compile(r"\bowner(?:'s|\u2019s)?\s+(?:explicit\s+|named\s+)?GO\b")),
    ("internal approval short-hand", re.compile(r"\b(?:merge|named|explicit)\s+GO\b")),
    ("review chatter", re.compile(r"\b(?:review[e]r\s+[A-Z]\b|review\s+round|re-revie[w]\s+verdict)", re.I)),
    ("drafting-note wording", re.compile(r"\b(?:TOD[O]|FIXM[E]|XX[X])\b|\bdraftin[g] note", re.I)),
)

# Process words that must not reach public pages or session-update data.
# These are applied to built site files and to update data, but not to the
# change records in changes/, which name themselves (for example SC-001).
PUBLIC_PATTERNS = (
    ("change, incident or problem id", re.compile(r"\b[A-Z]{2,5}-\d{3}\b")),
    ("change, incident or problem id", re.compile(r"\b(?:INC|PRB|CHG|RFC|SC)-[A-Z]{2,4}-\d{4}-\d{2,4}\b")),
    ("change, incident or problem id", re.compile(r"\b(?:INC|PRB)[-_][A-Z0-9][A-Z0-9-]{1,30}\b")),
    ("build stage word", re.compile(r"\bwave\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|n)\b", re.I)),
    ("build stage word", re.compile(r"\bphase\s+(?:\d+|one|two|three|four|five|n)\b", re.I)),
    ("internal decision wording", re.compile(r"\b(?:PM|owner|per)\s+decision\b", re.I)),
    ("internal approval short-hand", re.compile(r"\bGO\b")),
)
WORD_RE = re.compile(r"[a-z]+")


def _h(word: str) -> str:
    return hashlib.sha256(word.encode("utf-8")).hexdigest()


def findings(text: str, where: str, public: bool = False) -> list:
    """Internal-dialogue findings. With public=True, also flag process ids,
    build stage words, decision wording and the approval short-hand "GO"."""
    out = []
    for name, rx in PATTERNS + (PUBLIC_PATTERNS if public else ()):
        if rx.search(text):
            out.append(f"{where}: internal dialogue ({name})")
    words = WORD_RE.findall(text.lower())
    n = sum(1 for w in words if _h(w) in AGENT_NAME_HASHES)
    # two-word names such as "<name> bot" are caught by their distinctive first word
    if n:
        out.append(f"{where}: internal dialogue (agent name)")
    return out
