"""Allowlist-based person-name gate for Madlanga Commission session updates.

Privacy rule 3: private people who are accused, arrested or out on bail, and
junior police officers, are referred to by initials or a description. A list of
known names cannot catch a person who appears for the first time, so updates
are checked the other way round: every person-like name in the text must be

  (a) a public figure on PUBLIC_FIGURES, or
  (b) a masked form: initials such as "B.M.", initials with a description such
      as "V.M. (a businessman)", a commissioned rank plus initials such as
      "Lt-Col D.G.", or a protected-witness label such as "Witness D".

Person-like names are: runs of capitalised words, a single capitalised word
that is not ordinary page vocabulary, initials followed by a surname
("J. Smith"), a rank or title followed by a surname, a lower-case name after a
naming cue ("a man named ...", "constable ..."), and a lower-case word that is
not in the page vocabulary and is followed by a known public surname.

Places, organisations, outlets and ordinary words are listed in NON_PERSON and
VOCABULARY. Anything unknown fails (fail closed). The lists live here in code,
not in data/madlanga.json, so an update fragment cannot add to them. Changing
them is a normal change.

Known limits: the lower-case checks are heuristic. A lower-case name whose
words are ordinary vocabulary words, with no naming cue before it, is not
recognised as a name. A private person who shares a surname with a listed
public figure is not distinguished from that public figure.
"""
import re

# Public figures already named on the page, in their public roles (privacy rule 1),
# plus Marius van der Merwe, who is deceased (privacy rule 5).
PUBLIC_FIGURES = frozenset({
    "Cyril Ramaphosa", "Ramaphosa",
    "Mbuyiseli Madlanga", "Madlanga",
    "Sesi Baloyi", "Baloyi", "Sandile Khumalo",
    "Matthew Chaskalson", "Chaskalson",
    "Firoz Cachalia", "Cachalia",
    "Andy Mothibi", "Mothibi",
    "Khumbudzo Ntshavheni", "Ntshavheni",
    "Shamila Batohi", "Batohi",
    "Andrea Johnson", "Johnson",
    "Shadrack Sibiya", "Sibiya",
    "Senzo Mchunu", "Mchunu",
    "Julius Mkhwanazi", "Nhlanhla Mkhwanazi", "Mkhwanazi",
    "Lesetja Senona", "Senona",
    "Dumisani Khumalo", "Khumalo",
    "Fannie Masemola", "Masemola",
    "Petronella van Rooyen", "van Rooyen", "Rooyen",
    "Imtiaz Fazel", "Fazel",
    "Edward Kieswetter", "Kieswetter",
    "Makgothi Samuel Thobakgale", "Thobakgale",
    "Fadiel Adams", "Adams",
    "Deenadayalan Govender", "Govender",
    "Vusi Shongwe", "Shongwe",
    "Hendrik Flynn", "Flynn",
    "Rivo Spies", "Spies",
    "Richard Shibiri", "Shibiri",
    "Rachel Matjeng", "Matjeng",
    "Hilda Sinthumule", "Sinthumule",
    "Kelebogile Thepa", "Thepa",
    "Bheki Cele", "Cele",
    "Feroz Khan", "Khan",
    "Marius van der Merwe", "van der Merwe", "Merwe",
})

# Places, organisations, bodies, outlets and parties named on the page.
NON_PERSON = frozenset({
    "Madlanga Commission", "Judicial Commission", "Criminal Justice System",
    "Justice System", "Justice College", "Brigitte Mabandla Justice College",
    "Constitutional Court", "National Prosecuting Authority", "Prosecuting Authority",
    "Investigating Directorate Against Corruption", "Investigating Directorate",
    "Directorate Against Corruption", "Crime Intelligence",
    "Political Killings Task Team", "Killings Task Team", "Task Team",
    "Ekurhuleni Metro Police Department", "Ekurhuleni Metro Police",
    "Tshwane Metro Police Department", "Tshwane Metro Police", "Metro Police Department",
    "Metro Police", "South African Police Service", "South African Police",
    "Police Service", "South African Revenue Service", "Revenue Service",
    "South African Government", "State Security Agency", "National Assembly",
    "Correctional Services", "Forensic Services", "Organised Crime",
    "Serious Organised Crime", "Priority Crime Investigation", "Crime Detection",
    "North West", "Port Shepstone", "KwaZulu-Natal", "South Africa",
    "Daily Maverick", "Business Day", "MK Party", "Ad Hoc Committee", "Big Five",
    "Political Interference", "Inspector-General of Intelligence",
    "KwaZulu-Natal Hawks", "KZN Hawks", "SAPS Crime Intelligence",
    "SAPS Forensic Services", "SAPS Organised Crime", "Madlanga Commission archive",
    "Judicial Commission of Inquiry", "Commission of Inquiry",
})

NON_PERSON_WORDS = frozenset(w.lower() for p in NON_PERSON for w in p.split()) | frozenset({
    "r", "sars", "dec", "nov", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct",
    "johannesburg", "ekurhuleni", "tshwane", "pretoria", "brakpan", "durban",
    "gauteng", "hawks", "parliament", "presidency", "inspector-general",
    "commission", "committee", "directorate", "department", "authority",
    "government", "saps", "idac", "kzn", "sa", "fbi-type", "sc", "mp",
    "timeslive", "briefly", "news24", "sabc", "medicare24", "medicare",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "madlanga",
})

COMMISSIONED_RANKS = frozenset({
    "lieutenant-general", "lieutenant general", "major-general", "major general",
    "lieutenant-colonel", "lieutenant colonel", "lt-gen", "maj-gen", "lt-col",
    "brigadier", "brig", "general", "gen", "colonel", "col", "captain", "capt",
    "major", "maj", "lieutenant", "lt",
})
JUNIOR_RANKS = frozenset({
    "warrant officer", "warrant", "wo", "sergeant", "sgt", "constable", "const",
    "lance sergeant", "detective", "detective sergeant", "detective constable",
})
TITLES = frozenset({
    "advocate", "adv", "justice", "judge", "mr", "mrs", "ms", "miss", "dr",
    "professor", "prof", "minister", "commissioner", "president",
})
ROLE_PREFIXES = frozenset({
    "acting", "suspended", "former", "retired", "deputy", "police", "national",
    "provincial", "chief", "head", "inspector-general", "the",
})
PARTICLES = frozenset({"van", "der", "de", "du", "le", "la", "von"})
NAMING_CUES = frozenset({
    "named", "called", "identified", "namely", "aka", "alias", "known",
})

URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
INITIALS = r"[A-Z]\.(?:\s?[A-Z]\.)+"
MASKED_RE = re.compile(INITIALS + r"(?:\s?\([^()\n]{2,90}\))?")
MASK_PAREN_RE = re.compile(r"(?:" + INITIALS + r"|\bWitness\s+[A-Z]\b)\s?\(([^()\n]{1,120})\)")
WITNESS_RE = re.compile(r"\bWitness\s+[A-Z]\b(?:\s?\([^()\n]{2,60}\))?")
TOKEN_RE = re.compile(r"[^\W\d_]+(?:['\u2019\-][^\W\d_]+)*\.?")

RANK_OR_TITLE = COMMISSIONED_RANKS | JUNIOR_RANKS | TITLES


def strip_urls(text: str) -> str:
    return URL_RE.sub(" ", text)


def _clean(tok: str) -> str:
    t = tok.replace("\u2019", "'")
    t = t.rstrip(".")
    if t.endswith("'s") or t.endswith("'"):
        t = t[:-2] if t.endswith("'s") else t[:-1]
    return t


def _is_initials(tok: str) -> bool:
    return bool(re.fullmatch(r"(?:[A-Z]\.){1,4}", tok))


def _cap(tok: str) -> bool:
    t = _clean(tok)
    return bool(t) and t[0].isupper()


def _lower_word(tok: str) -> bool:
    t = _clean(tok)
    return bool(t) and t[0].islower()


# Page vocabulary: every lower-case word used in the reviewed dataset, plus
# ordinary English words. Built below from VOCAB_TEXT so the list stays in code.
VOCAB_TEXT = """a abetted about above absence accepted accepts account accumulating accused across act acted acting ad add address adequacy adhoc adjourn adjourned adopted adopts africa african after again against agencies agency aided all allegation allegation-chains allegations alleged alleging almost alone along already also although always among an and announced anonymity another answer answered anti-corruption any anyone anything appear appearance appointed appointment archive are around arrangements arrest arrested as ask asked asking associates association assured at attached authorise authority away back bags batohi be became because become been before began begin begins behind being below benefitted beside besides between beyond bid bigfive biggest billion block blogger bm bmws body bore boss both branding bribe briefing brutal building bulletproof business businessman but by cachalia called calls came camera can cannot carried cartel case cast casting cele central chains chair chaired chairperson challenge change changing chaos characterised charges charging chats checked chief cited civic claims clear cleared closed closes co cocaine collapsed colonel commission commissioner commissioners committee complete completed component conceded conceding concessions concludes confidential confirmed confirms consequences consists constitutional construction contains continued continues contract control correctional corroborated corroborates corroborating corruption could counter-intelligence country court covers crime criminal criminality current currently d dam dangled data date dates day day-by-day days dead deadline dealt death decided decision decisions decline declined defended defending defer deferment delivered denies deny departments deputy der described describes description detailed detective did directed directive directorate disappeared disband disbanded disbanding disbandment dismissed disowns disposed disputed disrupted do docket dockets document does doing done doors doubted down drawn due during each earlier early effectiveness either else employed employment end ended enforcement enough entirely escapes established even ever every everyone everything evidence examined exculpatory executive exert exhibit-safe exist existence extended extension extent faced facie facilitation facility facing facts failed failure far fell festive few fifth figure figures file final finally findings finished finishes firms first fixer flynn fn focused follow following for former forwarded found four-day from further gangs gave get give given gives giving go goes going gone got govender granted grants groom ground h had half has haul have having he head headed heard hearing hearings helped hence her here hers herself highlights him himself his hoc home housekeeping how however hundredth i identified if immediate implicated in in-camera incident including incriminate indeed independent individuals infiltrated infiltration influence initials innocent inquiry inserted insertions inside insisted instead institution institutional institutions instruction instructions intelligence interfered interference interim intermittent internal intimidation into investigate investigating investigation investigations investigators invoked invokes involvement involving irregular is issued it its itself job jogging johnson json judicial judiciary jukebox julius-mkhwanazi junior just justice kept key keys kg khumalo killed killing killings kind know known large largely last late later law lawful lawfully lay leader leaked least leave led left legal legislation less let letter lifted like likely limited link linked links list live loan log longstanding m made madlanga madlangacommission mainly make makes man mandate many marks masemola material matters may maybe mchunu me mechanism mechanisms media member members memory messages metro metropolitan middleman might million minister mkhwanazi money monitor monitoring more morning most mothibi move moved much must my name named national nature near nearly need needed neither networks never nevertheless newest news next night no nobody none nor not noted nothing notice now ntshavheni numbered oath object of off offered office officer officers official officials often on once one only onto open opened opening openly opens operating operation operations opportunity or ordered organised organised-crime other others otherwise our ours out outlet outside over oversight own page paid panel paragraphs parallel part parts party paying payments people per perhaps person persuade phase pktt placed places placing plan planned plans played plea-deal plunged pointed pointedly points police polices policies policing political politics possible postponements power premises president presumed prevent preventing prima private privilege probes procedural proceedings process proclamation produced profound project proposed prosecuting prosecution prosecutions prosecutor protected proven provincial provisionally public publication published pushed put question questioned questioning questions quite rather reach reached ready really rebuilt received receives receiving recess recommendations recommended record recorded records recused referred reform refreshed refusal refusing regarding rejected rejects relating relationship remained remedy removal repaid report reported reporting reporting-lines reports requests required reset resignation resolved response responses responsible resume resumed retired return returned returning returns reveals review right rogue rogueness role romantic room sadness said same say says scandal scheduled season second section security security-tender see seem seemed seems seen seizure self-incrimination senior senona series serious service services session sessions several shall shared she shield shielded shootings shot should shown sibiya since single sit site sitting so some someone something sometimes soon sorts source speaker special specific split stand start started state statement statements status stay stays steer still stolen stonewalls stop stored structural structures submission submitted subpoena substantiating such suffocated summoned suppression suspect suspended suspensions syndicate syndicates system take taken takes targeted task task-team taskteam team tell telling tells tender term tested testified testifies testifying testimony testing text th than that the theft their theirs them themselves then there therefore these they things third this those though threat three through throughout thus tied time timing to together told too took top toward towards tried turned turning twenty two tying unapproved undated under undue uninvestigated unit untested until unusual up upon urgent us use used van vanished vehicles version very vetting vm walked warned warns warrant was way we weaken weeks welcomes well were what whatever whatsapp when whenever where whereas whether which while whistleblower who whoever whom whose why wider will witch-hunt with withdraws withdrew within without witness witnesses work worth would wrap wrongdoing wrote year yes yet you your yours za"""

# Ordinary English words that session prose may use but the reviewed dataset did not.
COMMON_WORDS = frozenset("""new bombshell bombshells resumed resume continues continued continue began begin begins
started start starts ended end ends heard hear hears hearing told tell tells asked ask asks
answered answer answers replied reply denied deny denies admitted admit admits claimed claim
explained explain added add says say spoke speak appeared appear appears returned return
returned adjourn adjournment postponed postpone delayed delay resumed scheduled schedule
sitting sittings session sessions day days week weeks month months year years morning afternoon
early late later earlier today yesterday tomorrow next previous last first second third
several many few some most all none other another same different further more less much
very quite rather also still yet already soon again once twice often never always sometimes
about around over under between among during before after since until while because although
though however therefore thus so but or nor if then than as by for from with without within
into onto upon via per each every any both either neither such own only just even
police officer officers detective detectives investigator investigators prosecutor prosecutors
lawyer lawyers advocate advocates counsel judge judges magistrate court courts case cases
trial trials charge charges charged arrest arrested arrests bail custody prison jail
docket dockets statement statements affidavit affidavits evidence testimony witness witnesses
testified testifying allegation allegations alleged allegedly claim claims report reports
reported reporting news article articles media statement briefing interview interviews
money cash payment payments paid pay bribe bribes contract contracts tender tenders
phone phones call calls message messages text texts recording recordings video videos
car cars vehicle vehicles house houses home office offices station stations building
meeting meetings met meet held hold holds took take takes gave give gives got get gets
made make makes went go goes came come comes left leave leaves sent send sends
show showed shows shown found find finds knew know knows thought think said
people person man woman men women family brother sister wife husband son daughter
friend friends colleague colleagues member members team unit units head heads chief
minister ministers president deputy commissioner commissioners general
public private secret confidential protected unnamed named
question questions questioned questioning answer answers
truth lie lies lied lying
kill killed killing murder murdered death died dead shot shooting
threat threatened threats intimidation intimidated
corrupt corruption cartel cartels gang gangs crime crimes criminal criminals
syndicate syndicates drug drugs guns gun firearm firearms weapon weapons
investigation investigations investigated probe probed inquiry
suspend suspended suspension dismissed dismissal resign resigned resignation
appoint appointed appointment
province provinces provincial national local municipal metro
number numbers amount amounts million billion thousand hundred
part parts whole full half
way ways thing things matter matters issue issues point points fact facts
reason reasons result results outcome outcomes
work worked working job jobs role roles duty duties
order ordered orders instruction instructions instructed
help helped support supported
use used using
need needed needs want wanted
see saw seen look looked
read reading written write wrote
open opened close closed
start finish finished complete completed
include included including exclude excluded
relate related relating concern concerned concerns
refer referred reference references
base based basis
follow followed following
lead led leads
set sets setting
put puts placing place placed
keep kept keeps
let lets
seem seemed seems appear
become became becomes
remain remained remains
stay stayed
turn turned
move moved
bring brought
carry carried
run ran running
stand stood
fall fell
rise rose
grow grew
lose lost
win won
fail failed failure
succeed succeeded success
try tried attempt attempted
plan planned plans
decide decided decision decisions
agree agreed agreement
disagree disagreed
accept accepted acceptance
refuse refused refusal
allow allowed
prevent prevented
stop stopped
continue continued
change changed changes
happen happened happens event events
occur occurred
exist existed
live lived living
die died
born
young old new newer oldest
good bad better worse best worst
great small large big little long short high low
right wrong true false real actual
possible impossible likely unlikely certain sure
important significant serious major minor
clear unclear obvious
publicly privately
directly indirectly
later formerly previously recently currently presently
here there where when why how what who whom whose which
this that these those
it its they them their theirs he him his she her hers we us our you your i me my
is are was were be been being am
has have had having do does did done doing
will would shall should can could may might must
not no yes
one two three four five six seven eight nine ten
""".split())
VOCABULARY = frozenset(VOCAB_TEXT.split()) | frozenset("built corrected updated approved see example homepage".split()) | COMMON_WORDS


# Given names used to spot a lower-case "given-name surname" pair. Heuristic only.
GIVEN_NAMES = frozenset("""
john james robert michael william david richard joseph thomas charles daniel matthew anthony mark
donald steven paul andrew joshua kenneth kevin brian george edward timothy jason jeffrey ryan
jacob gary nicholas eric jonathan stephen larry justin scott brandon benjamin samuel gregory frank
alexander patrick jack dennis jerry tyler aaron henry douglas peter adam nathan zachary walter kyle
harold carl jeremy gerald keith roger arthur terry lawrence sean christian albert joe ethan austin
jesse willie billy bryan bruce jordan ralph roy eugene wayne louis philip bobby johnny mary patricia
jennifer linda elizabeth barbara susan jessica sarah karen nancy lisa margaret betty sandra ashley
dorothy kimberly emily donna michelle carol amanda melissa deborah stephanie rebecca sharon laura
cynthia kathleen amy angela shirley anna brenda pamela nicole samantha katherine christine helen
debra rachel carolyn janet catherine maria heather diane julie joyce victoria kelly christina joan
evelyn judith megan cheryl andrea hannah jacqueline martha gloria teresa ann sara madison frances
kathryn janice jean abigail alice judy sophia grace denise amber doris marilyn danielle beverly
isabella theresa diana natalie brittany charlotte marie kayla alexis lori
thabo sipho siphiwe themba mandla bongani sibusiso sifiso lucky lucky sfiso jabulani mpho tshepo
katlego lebogang kagiso tumelo karabo thabang tebogo dikeledi nomsa nomvula nokuthula zanele lerato
palesa precious blessing gift given justice innocent prince wisdom ayanda andile luyanda nhlanhla
sibusiso musa vusi bheki sandile sibusiso sello tshepiso kabelo ofentse katiso kgosi lesego
pieter johannes hendrik jacobus petrus willem andries francois jan johan riaan ruan gerhard stefan
annelie annelize marike liezel charl kobus deon dirk rudi jaco hennie
""".split())

PUBLIC_LOWER = frozenset(n.lower() for n in PUBLIC_FIGURES)
PUBLIC_SURNAMES = frozenset(n.split()[-1].lower() for n in PUBLIC_FIGURES)
NON_PERSON_LOWER = frozenset(n.lower() for n in NON_PERSON)


def _vocab(word: str) -> bool:
    w = word.lower()
    return w in VOCABULARY or w in NON_PERSON_WORDS or w in RANK_OR_TITLE or w in ROLE_PREFIXES \
        or w in PARTICLES or w in PUBLIC_SURNAMES or w in {p.lower() for p in PUBLIC_FIGURES for p in ()}


def _tokens(text: str) -> list:
    return [(m.group(0), m.start(), m.end()) for m in TOKEN_RE.finditer(text)]


def _rank_phrase(toks, i):
    """If tokens[i] starts a rank or title, return (phrase, length, kind)."""
    if not toks[i][0][:1].isupper():
        return None
    one = _clean(toks[i][0]).lower().rstrip(".")
    if i + 1 < len(toks):
        two = one + " " + _clean(toks[i + 1][0]).lower().rstrip(".")
        if two in COMMISSIONED_RANKS:
            return two, 2, "commissioned"
        if two in JUNIOR_RANKS:
            return two, 2, "junior"
    if one in COMMISSIONED_RANKS:
        return one, 1, "commissioned"
    if one in JUNIOR_RANKS:
        return one, 1, "junior"
    if one in TITLES:
        return one, 1, "title"
    return None


def _name_run(toks, j, allow_lower):
    """Collect a run of name tokens starting at j. Returns (words, end_index)."""
    words = []
    k = j
    while k < len(toks):
        raw = toks[k][0]
        t = _clean(raw)
        low = t.lower()
        if _is_initials(raw.rstrip(",")) or re.fullmatch(r"[A-Z]", t):
            words.append(t)
            k += 1
            continue
        if t[:1].isupper() and not _is_initials(raw):
            if words and (low in RANK_OR_TITLE or low in STOP_WORDS):
                break
            words.append(t)
            k += 1
            continue
        if low in PARTICLES and words:
            words.append(low)
            k += 1
            continue
        if allow_lower and t[:1].islower() and low not in VOCABULARY and low not in PARTICLES:
            words.append(t)
            k += 1
            continue
        if allow_lower and t[:1].islower() and not words and low in GIVEN_NAMES:
            words.append(t)
            k += 1
            continue
        break
    while words and words[-1].lower() in PARTICLES:
        words.pop()
        k -= 1
    return words, k


STOP_WORDS = frozenset({"the", "he", "she", "it", "a", "an", "this", "that", "they", "his", "her",
                        "their", "in", "on", "at", "and", "of", "untested", "day", "phase"})


def _strip_prefixes(words: list) -> list:
    words = list(words)
    changed = True
    while words and changed:
        changed = False
        low = words[0].lower()
        if low in RANK_OR_TITLE or low in ROLE_PREFIXES or low in STOP_WORDS or low in NON_PERSON_WORDS:
            words.pop(0)
            changed = True
            continue
        if len(words) > 1 and (low + " " + words[1].lower()) in COMMISSIONED_RANKS | JUNIOR_RANKS:
            del words[:2]
            changed = True
    while words and words[-1].lower() in STOP_WORDS:
        words.pop()
    return words


def _classify(words: list, junior: bool) -> bool:
    """True if the name run is acceptable (public figure or masked)."""
    words = _strip_prefixes(words)
    if not words:
        return True
    words = [w for w in words if w not in ("SC", "MP")] or words
    name = " ".join(words)
    if all(_is_initials(w) or re.fullmatch(r"[A-Z]", w) for w in words):
        return True  # initials only
    if junior:
        return False  # a junior officer is named by surname
    if name in PUBLIC_FIGURES or name.lower() in PUBLIC_LOWER:
        return True
    # drop leading initials: "J. Smith" is accepted only if the surname is a public figure
    rest = [w for w in words if not (_is_initials(w) or re.fullmatch(r"[A-Z]", w))]
    if len(rest) != len(words) and rest:
        r = " ".join(rest)
        return r in PUBLIC_FIGURES or r.lower() in PUBLIC_LOWER or r.lower() in PUBLIC_SURNAMES
    # a run of public-figure names joined by "and" is split earlier; allow "Surname" alone
    if len(words) == 1 and words[0].lower() in PUBLIC_SURNAMES:
        return True
    return False


def _non_person_run(words: list) -> bool:
    name = " ".join(words)
    if name in NON_PERSON or name.lower() in NON_PERSON_LOWER:
        return True
    return all(w.lower() in NON_PERSON_WORDS or w.lower() in VOCABULARY or w.lower() in ROLE_PREFIXES
               or w.lower() in RANK_OR_TITLE for w in words)


def check_text(text: str, where: str) -> list:
    out = []
    if not isinstance(text, str):
        return out
    s = strip_urls(text).replace("\u2019", "'")
    # A description after initials or a witness label is checked on its own, so a
    # name hidden inside it ("B.M. (John Smith, a businessman)") is not discarded.
    inner = []
    for m in MASK_PAREN_RE.finditer(s):
        inner.extend(check_text(m.group(1), where))
    s = WITNESS_RE.sub(" ", s)
    s = MASKED_RE.sub(" ", s)
    toks = _tokens(s)
    i = 0
    n = len(toks)
    seen = set()

    def flag(words, why):
        key = " ".join(words)
        if (where, key) in seen:
            return
        seen.add((where, key))
        out.append(f"{where}: person-like name not on the public-figure allowlist and not masked ({why}: {key})")

    while i < n:
        raw = toks[i][0]
        t = _clean(raw)
        low = t.lower().rstrip(".")
        rp = _rank_phrase(toks, i)
        if rp:
            _, ln, kind = rp
            j = i + ln
            # skip "of Intelligence" style job-title terms: a rank followed by lower-case job-title terms is not a name
            if j < n:
                words, k = _name_run(toks, j, allow_lower=True)
                if words:
                    if kind == "junior":
                        if not _classify(words, junior=True):
                            flag(words, "junior officer named")
                    elif not (_classify(words, junior=False) or _non_person_run(words)):
                        flag(words, "rank or title followed by a name")
                    i = max(k, j)
                    continue
            i = j
            continue
        # initials followed by a surname, e.g. "J Smith" or "JS Smith"
        if (re.fullmatch(r"[A-Z]{1,3}", t) and i + 1 < n and _cap(toks[i + 1][0])
                and low not in {"i"} and t not in ("A",)):
            words, k = _name_run(toks, i + 1, allow_lower=False)
            if words and not _classify([t] + words, junior=False):
                flag([t] + words, "initials and surname")
            i = max(k, i + 1)
            continue
        if _cap(raw) and not _is_initials(raw):
            words, k = _name_run(toks, i, allow_lower=False)
            # split runs on "and"
            if len(words) >= 2:
                if not (_classify(words, junior=False) or _non_person_run(words)):
                    # try splitting into public / non-person pieces
                    if not _pieces_ok(words):
                        flag(words, "capitalised name")
            elif len(words) == 1:
                w = words[0]
                if not (w.lower() in PUBLIC_SURNAMES or _non_person_run(words) or w.lower() in VOCABULARY
                        or w.lower() in ROLE_PREFIXES or _is_initials(raw)):
                    # acronyms such as SAPS, IDAC
                    if not (w.isupper() and len(w) <= 6 and w.lower() in NON_PERSON_WORDS | VOCABULARY):
                        flag(words, "capitalised word")
            i = max(k, i + 1)
            continue
        # lower-case cues
        if t[:1].islower() and (low in NAMING_CUES or low in JUNIOR_RANKS or low in COMMISSIONED_RANKS
                                or low in TITLES):
            j = i + 1
            if j < n and _clean(toks[j][0]).lower() in {"as", "a", "an", "the"} and low in NAMING_CUES | {"known", "identified"}:
                j += 1
                if j < n and _clean(toks[j][0]).lower() in {"a", "an", "the"}:
                    j += 1
            if j < n:
                words, k = _name_run(toks, j, allow_lower=True)
                words = [w for w in words]
                if words and any(w[:1].islower() for w in words):
                    junior = low in JUNIOR_RANKS
                    if junior:
                        if not all(_is_initials(w) for w in words):
                            flag(words, "junior officer named")
                    elif not (_classify(words, junior=False) or _non_person_run(words)):
                        flag(words, "lower-case name after a naming cue")
                    i = max(k, i + 1)
                    continue
        # lower-case given name followed by a surname-like word
        if t[:1].islower() and low in GIVEN_NAMES and i + 1 < n:
            nxt = _clean(toks[i + 1][0])
            if nxt[:1].islower() and nxt.lower() not in VOCABULARY and len(nxt) > 2:
                flag([t, nxt], "lower-case name")
                i += 2
                continue
            if nxt[:1].isupper() and not (nxt.lower() in PUBLIC_SURNAMES or nxt.lower() in NON_PERSON_WORDS):
                flag([t, nxt], "lower-case name")
                i += 2
                continue
        # lower-case given name, optional particles, then a lower-case surname:
        # "pieter van wyk", "pieter van wyk-smith"
        if t[:1].islower() and low in GIVEN_NAMES and i + 1 < n:
            j = i + 1
            while j < n and _clean(toks[j][0]).lower() in PARTICLES:
                j += 1
            if j > i + 1 and j < n:
                nxt = _clean(toks[j][0])
                if nxt[:1].islower() and nxt.lower() not in VOCABULARY and len(nxt) > 2:
                    flag([_clean(x[0]) for x in toks[i:j + 1]], "lower-case name")
                    i = j + 1
                    continue
        # lower-case initial followed by a surname-like word: "j smith"
        if len(t) == 1 and t.islower() and t not in {"a", "i"} and i + 1 < n \
                and not (toks[i][1] > 0 and s[toks[i][1] - 1].isdigit()):
            nxt = _clean(toks[i + 1][0])
            if nxt[:1].isalpha() and nxt.lower() not in PUBLIC_SURNAMES and \
                    (nxt[:1].isupper() or nxt.lower() not in VOCABULARY):
                flag([t, nxt], "initial and surname")
                i += 2
                continue
        # two unknown lower-case words in a row
        if t[:1].islower() and low not in VOCABULARY and low not in NON_PERSON_WORDS and len(low) > 2 \
                and "-" not in low and i + 1 < n:
            nxt = _clean(toks[i + 1][0])
            if nxt[:1].islower() and nxt.lower() not in VOCABULARY and len(nxt) > 2:
                flag([t, nxt], "lower-case name")
                i += 2
                continue
        # hyphenated lower-case surname after a lower-case word, e.g. "pieter van wyk-smith"
        i += 1
    return out + inner


def _pieces_ok(words: list) -> bool:
    """A capitalised run is acceptable if it splits into public figures, non-person terms and ordinary words."""
    n = len(words)
    ok = [False] * (n + 1)
    ok[0] = True
    for a in range(n):
        if not ok[a]:
            continue
        for b in range(a + 1, n + 1):
            piece = words[a:b]
            if _classify(piece, junior=False) or _non_person_run(piece):
                ok[b] = True
            elif len(piece) == 1 and piece[0].lower() in {"and", "of", "the"}:
                ok[b] = True
    return ok[n]


SKIP_KEYS = frozenset({"url", "id", "dataset", "date", "published", "refreshed", "as_of", "next_sitting",
                       "report_due", "recorded", "state", "kind", "label", "basis", "mode"})


def findings_in_json(doc) -> list:
    """Check every text field of a Madlanga dataset or fragment, source URLs excluded."""
    out = []

    def walk(v, where, key=None):
        if isinstance(v, str):
            if key in SKIP_KEYS:
                return
            out.extend(check_text(v, where))
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{where}.{k}", k)
        elif isinstance(v, list):
            for idx, x in enumerate(v):
                walk(x, f"{where}[{idx}]", key)

    walk(doc, "")
    return out
