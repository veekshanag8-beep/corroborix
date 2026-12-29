"""Did the change that a sentence speaks of take place?

COMPLETED      the sentence states it: "dropped x", "x was dropped", "the removal of x is done", or a plain "drop x" as the title of a change on record
NOT_COMPLETED  the sentence states that it did not, or not yet: "x was not dropped", "drop x once approved", "skip the removal of x"
UNCERTAIN      anything else: no statement, a doubt, a contradiction, or words around it that are not understood

It works by what is shown and not by what is excluded. A word such as "dropped", "done" or "approved" counts only in a construction that ties it to
the action: "the review of the removal is done" completes a review. The whole statement is read. A remark, a place or a time that is not understood
leaves it UNCERTAIN, as in "vetoed by the data team", "in my branch" or, for a title, "tonight". That holds for the forms known here: words that only
look like a part of the running system or like a reason can still mislead it. Whether a completed change could cause a failure is not answered here.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Literal

Label = Literal["COMPLETED", "NOT_COMPLETED", "UNCERTAIN"]
_L, _R = r"(?<![\w\-])", r"(?![\w\-])"

# -- names -----------------------------------------------------------------------------------------
# A name by its spelling: joined words, inner capitals, digits, or in code quotes. "stop_seq" stops nothing.
_IDENTIFIER = re.compile(r"`[^`\n]+`|(?<![\w.\-/])(?![QqHh][1-4](?![\w.\-/]))(?=[\w.\-/]*(?:\w_|_\w|[a-z][A-Z]|\w\.\w|\w/\w|[A-Za-z]\d|\d[A-Za-z]))\w[\w.\-/]*\w")


def hide(text: str, names: Iterable[str] = ()) -> str:
    """The text with every name replaced by as many ø, so that places in it stay the same."""

    text = text.replace("ø", "o").replace("Ø", "O")
    text = _IDENTIFIER.sub(lambda found: "ø" * len(found.group()), text)
    for name in sorted({name for name in names if name}, key=len, reverse=True):
        # A name that is an ordinary word may also open the sentence as a verb: "stop writing stop".
        plain = name.isalpha()
        text = re.sub(rf"(?i){_L}{re.escape(name)}{_R}", lambda found: found.group() if plain and not text[:found.start()].strip() and not re.match(r"\s*:", text[found.end():]) else "ø" * len(found.group()), text)
    return text


# -- verbs -----------------------------------------------------------------------------------------
_VERBS = """accept add adjust aggregate allow alter append archive assign attach authorize avoid backfill bake batch block bound bump bundle cache cap cast change clean clear coalesce collapse combine compact compress compute configure
 connect consolidate convert copy correct create cut deactivate decommission decrease decouple dedupe dedup deduplicate default define delete deny deprecate derive detach disable disconnect discard double downgrade drain drop dump emit
 enable encode encrypt enforce evict exclude expire export expose extend extract fail fetch fill filter fix flip flush force format freeze gather generate group halve handle harden hash hide ignore import include increase index ingest inline insert
 install introduce invert isolate issue join keep launch lengthen lift limit link load lock log loosen lower make map mark mask merge migrate mirror mount move narrow normalize normalise obtain omit open optimize optimise overwrite pad
 parallelize parse partition patch pause permit pin pipe point pool populate prevent prune publish pull purge push quadruple query quote raise randomize rank read rebalance rebuild recalculate receive recompute reconfigure recreate redirect reduce
 refactor refresh refuse regenerate reindex reject relax reload relocate remap remove rename render renew reorder reorganize repartition replace replay replicate report represent require rerun resend reserve reset reshape resize resolve restart
 restrict restructure retain retire retry retype return reuse revise revoke rewire rework rewrite rotate round route sample save scale scan schedule select send separate serialize serialise serve set shard share shift shorten show shrink shut sign
 simplify skip slice slow sort source speed split spread stage stop store stream strip sum suppress swap switch sync take tag throttle tighten tidy toggle track transform translate treat trim triple truncate trust tune turn unify union unmount unset
 update upgrade upsert use validate vary wait warm widen wipe withhold wrap write zero apply deploy release run execute roll perform finish complete revert restore reinstate comment document describe explain annotate test cover benchmark lint
 reformat trace monitor alert count measure display highlight colour color print localize localise visualize plot draw style polish organize organise allocate deallocate grant give provision terminate kill boot bring get put plug unplug
 support hold reserve calculate process scrub sanitize sanitise anonymize retag rebase relabel eliminate erase nuke rip phase throw vanish disappear withdraw lose override bypass omit bias correct stub gate ungate relay forward broadcast subscribe unsubscribe register unregister""".split()
_IRREGULAR = {"cut": ("cut", "cut"), "set": ("set", "set"), "reset": ("reset", "reset"), "unset": ("unset", "unset"), "put": ("put", "put"), "split": ("split", "split"), "shut": ("shut", "shut"), "cast": ("cast", "cast"), "spread": ("spread", "spread"),
              "write": ("wrote", "written"), "rewrite": ("rewrote", "rewritten"), "overwrite": ("overwrote", "overwritten"), "make": ("made", "made"), "send": ("sent", "sent"), "resend": ("resent", "resent"), "take": ("took", "taken"), "read": ("read", "read"),
              "run": ("ran", "run"), "rerun": ("reran", "rerun"), "give": ("gave", "given"), "get": ("got", "gotten"), "bring": ("brought", "brought"), "rebuild": ("rebuilt", "rebuilt"), "shrink": ("shrank", "shrunk"), "freeze": ("froze", "frozen"),
              "speed": ("sped", "sped"), "bind": ("bound", "bound"), "keep": ("kept", "kept"), "hide": ("hid", "hidden"), "draw": ("drew", "drawn"), "withhold": ("withheld", "withheld"), "override": ("overrode", "overridden"), "withdraw": ("withdrew", "withdrawn"), "lose": ("lost", "lost"), "wake": ("woke", "woken"), "throw": ("threw", "thrown")}


def _regular(verb: str) -> tuple[str, str]:
    """The past form and the gerund."""

    if verb.endswith("e") and not verb.endswith("ee"):
        return verb + "d", verb[:-1] + "ing"
    if re.search(r"[^aeiou]y$", verb):
        return verb[:-1] + "ied", verb + "ing"
    if re.search(r"(?:^|[^aeiou])[aeiou][bdgklmnprt]$", verb) and (len(verb) <= 5 or re.search(r"(?:drop|ship|map|set|run|cut|put|get|mit|tag|plug|dup)$", verb)) and verb not in ("alter", "limit", "open", "lower", "order", "revert", "enter"):
        return verb + verb[-1] + "ed", verb + verb[-1] + "ing"
    return verb + "ed", verb + "ing"


_BASE, _PAST, _PARTICIPLE, _GERUND, _THIRD = set[str](), set[str](), set[str](), set[str](), set[str]()
_LEMMA: dict[str, str] = {}  # each form of a verb, and the verb
for _verb in dict.fromkeys([*_VERBS, *(prefix + verb for prefix in ("re", "un", "pre") for verb in _VERBS if len(verb) > 2 and verb not in _IRREGULAR)]):
    _done, _doing = _regular(_verb)
    _first, _second = _IRREGULAR.get(_verb, (_done, _done))
    _BASE.add(_verb)
    _LEMMA.update(dict.fromkeys((_done, _doing, _first, _second), _verb) | {_verb: _verb} | {re.sub(r"y$", "ie", _verb) + "s": _verb, _verb + "s": _verb, _verb + "es": _verb})
    _PAST.add(_first)
    _PARTICIPLE.update((_second, _first) if _second == "gotten" else (_second,))
    _GERUND.add(_doing)
    _THIRD.add(re.sub(r"y$", "ie", _verb) + "s" if re.search(r"[^aeiou]y$", _verb) else _verb + ("es" if re.search(r"(?:s|x|z|ch|sh|o)$", _verb) else "s"))


def _any(words: Collection[str]) -> str:
    return "(?:" + "|".join(sorted(words, key=len, reverse=True)) + ")"


_BASE_RE, _PAST_RE, _PART_RE, _GERUND_RE, _THIRD_RE = _any(_BASE), _any(_PAST), _any(_PARTICIPLE), _any(_GERUND), _any(_THIRD)

# The event of changing something. "Skip the removal of x" leaves x alone, "skip the dedup step" and "stop exporting x" are changes themselves.
_NOUN = (r"(?:change|alteration|modification|removal|drop|deletion|rename|renaming|switch|migration|replacement|revocation|revoke|rotation|rollout|upgrade|downgrade|rewrite|refactor|reduction|increase|decrease|cut|move|cleanup|clean-up|retirement"
         r"|disablement|deactivation|decommissioning|update|swap|shift|deployment|release|transition|adjustment|fix|introduction|addition|conversion|truncation|split|merge)")
_CHANGING = (r"(?:changing|altering|modifying|removing|dropping|deleting|renaming|switching|migrating|retyping|replacing|revoking|disabling|upgrading|downgrading|rewriting|refactoring|rotating|lowering|reducing|raising|increasing|shrinking"
             r"|decommissioning|retiring|deactivating|updating|swapping|moving|cutting)")
_ROWS = r"(?:duplicates?|dups?|rows?|records?|nulls?|blanks?|empt(?:y|ies)|values?|entries|messages?|events?|files?|(?:white)?spaces?|characters?|prefix(?:es)?|suffix(?:es)?|zeros?|outliers?|partitions?|batch(?:es)?|quer(?:y|ies)|locks?|connections?)"
_DET = r"(?:(?:the|a|an|this|that|our|its|their|his|her|every|all|any|each|some|\w+['’]s)\s+)"
_ADJ = r"(?:(?:planned|proposed|requested|scheduled|agreed|approved|announced|final|full|complete|whole|old|new|unused|temporary|manual|nightly|recent|latest|earlier|long-awaited|type|schema|name|key|column|database|config|configuration)\s+)"
_EVENT = rf"(?:{_DET}?{_ADJ}{{0,2}}{_NOUN}{_R}(?=\s*$|\s+(?:of|to|from|for|in|on|is|was|has)\b)|{_CHANGING}{_R}(?!(?:\s+(?!(?:of|for|from|to|in|on)\b)\S+){{0,2}}?\s+{_ROWS}{_R}))"
_CHANGED = r"(?:(?:un)?(?:chang|alter|modif|remov|dropp?|delet|renam|switch|migrat|retyp|replac|revok|disabl|rotat|convert|retir)(?:e|es|ed|s|ied|ing|es)?|gone|keep|kept)"

# -- what was stated about it ----------------------------------------------------------------------
_ADV = (r"(?:(?:now|then|also|just|already|finally|successfully|manually|automatically|completely|fully|entirely|permanently|temporarily|quietly|recently|since|later|today|yesterday|actually|indeed|silently|accidentally|mistakenly|intentionally|deliberately"
        r"|globally|promptly|immediately|eventually|safely|cleanly|directly|again|all|both|meanwhile|therefore|thus|subsequently|once more|by hand)\s+)")
_ADV_END = r"(?:now|already|finally|successfully|manually|automatically|completely|fully|entirely|permanently|temporarily|quietly|recently|earlier|today|yesterday|again|too|as\s+well|altogether|entirely|together|everywhere|globally|properly|immediately|silently|at\s+last|right\s+away|here|there)"
_WAS = rf"(?:(?:is|are|was|were|got|(?:has|have|had)\s+{_ADV}*been)\s+)"
_EXECUTED = (r"(?:done|completed?|finished|deployed|released|applied|executed|performed|carried\s+out|implemented|made|shipped|live|rolled\s+out|landed|running\s+in\s+production|in\s+production|in\s+effect|effective|active\s+in\s+production"
             r"|in\s+place|through|over\s+and\s+done|installed|put\s+in\s+place|put\s+into\s+(?:production|effect)|successful|pushed\s+(?:out|to\s+production))")
_HAPPENED = (r"(?:(?:has\s+|have\s+|had\s+)?(?:went|gone)\s+(?:live|out|through|ahead|into\s+(?:production|effect))|(?:has\s+|have\s+|had\s+)?(?:took|taken)\s+(?:effect|place)|(?:has\s+|have\s+|had\s+)?(?:landed|shipped|happened|succeeded|completed|finished|deployed)"
             rf"|{_EXECUTED}\W*$|(?:is|are)\s+running\s+in\s+production|{_WAS}{_ADV}*{_EXECUTED})")
_CARRIED_OUT = r"(?:finished|completed|executed|performed|carried\s+out|rolled\s+out|deployed|shipped|released|applied|implemented|made|did|concluded|pushed\s+out|pushed|went\s+through\s+with|went\s+ahead\s+with|got\s+rid\s+of)"
_MISSED = (r"(?:reject|declin|cancel|cancell|postpon|deferr|skipp|refus|den|withdraw|abandon|abort|block|propos|plann|request|consider|discuss|suggest|schedul|veto|shelv|scrapp|dismiss|halt|paus|delay|suspend|overrul)(?:ed|led|ied|n|oed)"
           r"|vetoed|called\s+off|turned\s+down|ruled\s+out|voted\s+down|put\s+off|put\s+on\s+hold|on\s+hold|on\s+ice|pending|off\s+the\s+table|on\s+the\s+(?:roadmap|wish\s*list|agenda|backlog|table|plan)|in\s+the\s+backlog|overdue|outstanding|stuck|waiting"
           r"|awaiting|due|yet\s+to|still\s+(?:open|to\s+be|waiting|pending|under)|under\s+(?:review|discussion|consideration)|in\s+review|an\s+(?:idea|option|open)|only\s+(?:a|an)\s+(?:idea|plan|proposal|draft)|a\s+(?:proposal|plan|draft|candidate|wish)|to\s+be|supposed\s+to|going\s+to|about\s+to|not")
_STATUS_NO = (r"(?:(?:not|never)\s+(?:yet|appl\w+|done|made|deployed|released|merged|executed|run|performed|carried|started|implemented|changed|approved|happened|shipped|live)|(?:to\s+be\s+)?(?:rejected|declined|cancell?ed|postponed|deferred|skipped|refused|denied|withdrawn"
              r"|abandoned|aborted|blocked|proposed|planned|requested|considered|discussed|suggested|scheduled|vetoed|shelved|scrapped|dismissed|called\s+off|turned\s+down|ruled\s+out)|on\s+hold|pending|dry[ \-]run|todo|to-do|wip|no[ \-]op|what[ \-]if|(?:draft|proposal|simulation|preview|rfc|idea|request|plan|backlog|wish\s*list|roadmap|hypothesis)(?=\W*(?:$|:)|\s+only)|open(?=\W*$)"
              r"|later|tomorrow|soon|someday|eventually|next\s+\w+|not\s+(?:now|today|this\s+(?:week|month|release|sprint|time)))")
_UNDONE = r"(?:reverted|rolled\s+(?:it\s+|this\s+|that\s+|them\s+|everything\s+)?back|undone|undid|restored|reinstated|backed\s+(?:it\s+|this\s+)?out|put\s+(?:it\s+|them\s+)?back|brought\s+back|revoked\s+again)"
_DOUBT = re.compile(rf"(?i){_L}(?:maybe|perhaps|probably|possibly|reportedly|allegedly|apparently|supposedly|presumably|partially|partly|half[ -]?(?:done|way|finished)|likely|unlikely|seemingly|seems?|unclear|unknown|unsure|uncertain|unconfirmed|unverified|according\s+to|whether|claims?|claimed|believed|rumou?red"
                    rf"|assumed|think|thinks|thought|in\s+progress|ongoing|started|starting|being|halfway|some\s+of|attempt\w*|tried|trying|hopefully|if\s+i\s+recall|(?:he|she|they|who|someone|report)\s+(?:said|says|wrote|told|claimed)|(?:said|says)\s*:|should\s+have|tbc|tbd|from\s+(?:the|our)\s+(?:\w+\s+)?(?:list|plans?|agenda|backlog|scope|roadmap|candidates|wish\s*list)|into\s+the\s+(?:discussion|conversation|chat|agenda)){_R}|\?")
_ELSEWHERE = re.compile(rf"(?i){_L}(?:in|on|to|against|for|at)\s+(?:the\s+|a\s+|our\s+)?(?:staging|sandbox|test|testing|dev|development|qa|uat|demo|preview|canary|local|copy|clone|simulation|lab|playground|training)(?:\s+(?:env\w*|cluster|system|copy|only|first|instance|stage|database))?(?=\s*(?:$|[,.;)]))|{_L}locally{_R}")
_NEVER = re.compile(rf"(?i){_L}(?:(?:do|does|did|is|was|were|are|has|have|had|can|could|will|would|should|must|shall)(?:\s+not|n['’]t)|cannot|can't|won't|never|nobody|no\s+one|none|nothing|neither|nor|nearly|almost|hardly|scarcely|not\s+to|against|without\s+{_CHANGING}|no\s+(?:{_CHANGING}|{_NOUN})){_R}|^\W*not{_R}")
_WOULD = re.compile(rf"(?i){_L}(?:to\s+be\s+{_PART_RE}|may|might|could|would|should|shall|must|can|will|(?<!had )to\s+be|let's|let\s+us|want|wants|wanted|need|needs|intend\w*|hop(?:e|es|ed|ing)|aim\w*|going\s+to|about\s+to|ready\s+to|yet\s+to|supposed\s+to|scheduled\s+(?:to|for)|decided\s+(?:to|against)|plan(?:s|ned|ning)?\s+(?:to|for|the)|propos\w+\s+(?:to|the)|suppose|imagine|wish\w*|had\s+(?:we|i|they)){_R}")
_AHEAD = re.compile(rf"(?i){_L}(?:tomorrow|soon|someday|eventually(?=\W*$)|by\s+(?:the\s+)?(?:end\s+of|monday|tuesday|wednesday|thursday|friday|weekend)|in\s+(?:the\s+)?(?:near\s+)?future|(?<!to )(?<!to the )(?:next|coming|upcoming|following)\s+(?:day|week|month|quarter|year|sprint|release|version|deploy\w*|window|monday|tuesday|wednesday|thursday|friday|weekend|spring|summer|autumn|winter)s?|(?<!not )later(?!\s+than){_R}(?!\s+(?:that|the\s+same)\s)|at\s+a\s+later\s+\w+"
                    rf"|(?:for|by|in|until)\s+(?:q[1-4]|h[12])){_R}")
_CONDITION = re.compile(rf"(?i){_L}(?:once|after|as\s+soon\s+as|when|if|until|unless|provided|assuming|subject\s+to|pending)\s+(?:(?:\w+\s+){{0,2}}(?:approval|review|sign[ -]?off|decision)\b|(?:it\s+is\s+|this\s+is\s+)?(?:approved|agreed|confirmed|possible|allowed|ready|signed|unused)|we\b|approval|review|sign[ -]?off|nobody|no\s+one|(?<=unless )\S|(?:\S+\s+){{1,5}}?(?:is|are|has|have|used|needed|ends?|finishes|closes|passes|completes|agrees?|approves?|starts|opens|expires|confirms?|signs?)\b)")
# From here on a sentence tells about something else: a reason, a purpose, a time, or what the thing is.
_ASIDE = re.compile(rf"(?i){_L}(?:which|that(?!\s+{_PAST_RE}{_R})|who|whose|because|since(?!\s+(?:been|then))|although|though|even\s+though|so\s+that|so|in\s+order\s+to|(?<!is )(?<!are )(?<!was )(?<!were )(?<!has )(?<!have )(?<!had )(?<!yet )(?<!about )(?<!going )(?<!ready )to\s+(?:be(?!\s+{_PART_RE}{_R})|{_any(_BASE - {'number', 'set', 'default', 'index', 'log', 'zero', 'source', 'double', 'batch'})})(?=\s)|before|when|once|while|where|until|unless|if|instead\s+of|rather\s+than|without|except|excluding|apart\s+from|other\s+than"
                    rf"|as\s+(?:planned|proposed|requested|agreed|discussed|suggested|scheduled|approved|announced|it|they|we|the|per|nobody|no\s+one|there|expected|usual|intended|described|required|a\s+result)|after|due\s+to|owing\s+to|despite){_R}")
_SPARED = re.compile(rf"(?i){_L}(?:without\s+(?:touching|changing|affecting|altering|{_CHANGING})|except(?:\s+for)?|excluding|apart\s+from|other\s+than|instead\s+of|rather\s+than|(?:but|and)\s+not|leaving|keeping)\s")

_AGENT = (r"(?:team|operators?|release|migration|hotfix|deploy(?:ment)?|job|script|owners?|engineers?|on-?call|dba|admins?|administrators?|vendor|producer|provider|colleague|change|patch|commit|version|pipeline|group|run|update|rollout|maintainer|developers?|contractor|crew"
          r"|department|build|workflow|automation|bot|cleanup|refactor(?:ing)?|session|review|audit|maintenance|window|ops|platform|side|partner|upstream|supplier|exporter|export|feed|loader|source|system|server|application|app|api|gateway|client|service)")
# A name at the start of a sentence, which looks like any other first word: neither a verb nor a word of grammar.
_PERSON = rf"(?!(?:{_BASE_RE}|{_PAST_RE}|{_PART_RE}|{_GERUND_RE}|{_THIRD_RE}|{_ADJ}|{_NOUN}|{_CHANGING}|the|an?|this|that|these|our|its|we|it|they|he|she|if|when|once|not|no|yes|nobody|nothing|never|all|every\w*|some\w*|any\w*|new|old|column|field|table|role|index|key|to|for|in|on|at|\w+ly){_R})(?-i:[A-Z][a-z]+)"
_SUBJECT = rf"(?:we|i|they|he|she|you|it|this|(?:{_DET}|[A-Z][\w\-]*\s+)?(?:(?!(?:the|a|an|we|i|they|he|she|it|this|that|no|not|says?|said|{_THIRD_RE}|{_PAST_RE}){_R})[\w\-]+\s+){{0,2}}?{_AGENT}(?:\s+(?:[#\d][\w.\-]*|ø+))?(?:\s+(?:of|from|for|on)\s+(?:{_DET})?[\w\-]+)?(?:\s+(?:tonight|today|yesterday))?|ø+|{_PERSON}(?:\s+and\s+{_PERSON})?)"
_TIME = rf"(?:(?:{_ADV}|\w+ly,?\s+|(?:on|at|in|during|as\s+of|with|around|by|after|since|last|earlier|this)\s+(?:(?!(?:we|i|they|he|she|the\s+team)\b)[\w:.\-]+\s*){{1,4}}?)(?:,\s*|(?=\s*(?:we|i|they|he|she|the)\s)|(?<=\s)))"
_THING = r"(?:(?:the|a|an|our|its|this|that)\s+)?(?:(?!(?:is|are|was|were|has|have|had|be|got|not|never)\b)[\w'’\-]+\s+){0,6}?"
_AFTER = r"(?=\s*$|[\s,.;:)]+(?:to|from|on|in|at|by|with|for|as|into|of|via|during|this|today|yesterday|last|again|\d|now|and|$))"
_FINITE = re.compile(rf"(?i){_L}(?:is|are|was|were|has|have|had|remains?|stays?|got|went|did|does|failed|fails|requires|awaits|waits|depends|needs|looks|sounds|became|becomes|got|keeps|causes|breaks|broke|means|survives?|took|lies|sits|belongs){_R}")

_DONE_ACTIVE = re.compile(rf"(?i)^(?:{_SUBJECT}\s+)?(?:have\s+|has\s+|had\s+)?{_ADV}*(?:{_PAST_RE}|went\s+ahead\s+and\s+{_PAST_RE}|got\s+rid\s+of){_R}")
_DONE_PERFECT = re.compile(rf"(?i)^{_SUBJECT}\s+(?:have|has|had)\s+{_ADV}*{_PART_RE}{_R}")
_DONE_PASSIVE = re.compile(rf"(?i)^(?!{_EVENT})(?!{_BASE_RE}\s(?!access|permission|rights?|on\s|to\s)){_THING}{_WAS}{_ADV}*{_PART_RE}{_R}|^(?!{_EVENT}){_THING}(?:had\s+to\s+be\s+{_PART_RE}|(?:is|are)\s+(?:now\s+)?gone)(?!\S)")
_DONE_NOW = re.compile(rf"(?i)^(?!{_EVENT})(?:(?:{_SUBJECT}|{_THING}ø+)\s+no\s+longer\s+\w+|{_THING}ø+\s+now\s+\w+s{_R}|{_SUBJECT}\s+(?:(?:is|are)\s+now\s+{_GERUND_RE}|now\s+{_THIRD_RE}){_R}|{_THING}ø+\s+(?:has\s+)?(?:disappeared|vanished){_R})")
# In a title nothing is told about the thing. "Drop x expired without action" tells what became of it.
_TOLD_OF_IT = re.compile(rf"(?i)ø\s+(?!(?:used|named|called|based|shared|stored|generated|derived|read|set|put){_R})(?:(?:{_PAST_RE}|\w{{3,}}ed){_R}|{_THIRD_RE}\s+(?:the|a|an|our|all|every|no|ø))")
_DONE_SHORT = re.compile(rf"(?i)^(?:the\s+)?(?:(?!{_EVENT})(?!(?:{_BASE_RE}|{_PAST_RE}){_R})[\w\-]+\s+){{0,5}}?(?<=\s){_PART_RE}{_AFTER}")
_DONE_THIRD = re.compile(rf"(?i)^(?:(?:this|the|our)\s+(?:change|release|commit|patch|version|update|deployment|migration|hotfix)(?:\s+[#\d][\w.\-]*)?\s+)?{_THIRD_RE}{_R}\s+(?:\S+)")
_DONE_EVENT = re.compile(rf"(?i)^(?:{_DET}?(?:\w+\s+(?={_NOUN}\s+of\s))?{_ADJ}{{0,3}}(?:{_NOUN}|{_CHANGING}|{_GERUND_RE}){_R})(?:(?!{_FINITE.pattern[4:]}).)*?\s*{_L}{_HAPPENED}{_R}")
_ORDERED = re.compile(rf"(?i)^(?:the\s+|our\s+)?(?:proposal|plan|request|decision|ticket|task|order)\s+to\s+{_BASE_RE}{_R}.*{_WAS}{_ADV}*(?:carried\s+out|executed|implemented|performed|put\s+into\s+(?:effect|production)){_R}")
_APPLIED = re.compile(rf"(?i)^(?:{_SUBJECT}\s+)?(?:have\s+|has\s+)?{_ADV}*(?:applied|ran|executed|deployed|rolled\s+out|shipped|released)\s+(?:the|a|our)\s+(?:\w+\s+)?(?:migration|change|release|version|script|patch|hotfix|update|commit|build)\s+(?:that|which)\s+(?:{_THIRD_RE}|{_PAST_RE})\s+[^;,]*?ø")
_DONE_TITLE_IS = re.compile(rf"(?i)^{_BASE_RE}{_R}(?:(?!{_FINITE.pattern[4:]}).)*?\s{_HAPPENED}{_R}")
_DONE_CARRIED = re.compile(rf"(?i)^(?:{_SUBJECT}\s+)?(?:have\s+|has\s+|had\s+)?{_ADV}*{_CARRIED_OUT}\s+(?:with\s+)?{_DET}?{_ADJ}{{0,3}}(?:{_NOUN}{_R}(?=\s*$|\s+(?:of|to|from|for|in|on|by|with|at)\b)|{_CHANGING}{_R}|{_GERUND_RE}{_R})")
_DONE_RELATIVE = re.compile(rf"(?i)^(?:the|our|a)\s+[\w\-]+(?:\s+[#\d][\w.\-]*)?\s+(?:that|which)\s+{_ADV}*{_PAST_RE}{_R}.*?{_L}(?:{_HAPPENED}|ended|ran){_R}")
_DONE_ARROW = re.compile(r"^\W*(?:(?:column|field|type)\s+)?ø+:?\s*[\w()., ]+?\s*(?:->|=>|\u2192)\s*[\w(), ]+$")
_TITLE = re.compile(rf"(?i)^(?:please\s+)?(?:{_ADV})*(?:{_BASE_RE}{_R}(?!\s*(?:$|[:]))|(?:new|faster|slower|smaller|larger|bigger|shorter|longer|fewer|more|less|higher|lower|stricter|looser|simpler|additional|extra)\s+\w+|(?!{_CHANGING}{_R}){_GERUND_RE}\s+\w+|hotfix\s+\w+|(?:emergency\s+|quick\s+)?fix\s+\w+|right-siz\w+\s+\w+|(?:deploy|release|version|hotfix)\s+(?:of\s+)?v?[\d0])")
# "Removal of x" as a title states it like "remove x" does. "The removal of x" only refers to it.
_HEADLINE = re.compile(rf"(?i)^(?:{_ADJ}|routine\s+|regular\s+|weekly\s+|monthly\s+|yearly\s+|emergency\s+)*{_NOUN}\s+of\s+\S")
_HEADLINE_NO = re.compile(rf"(?i)^(?:{_DET})?(?:{_ADJ})*{_NOUN}\s+of\s+\S+(?:\s+\S+){{0,6}}?\s+(?:{_STATUS_NO}|{_MISSED})(?:\W*$|\s+(?:by|until|for|because|due){_R})")
_GOVERNS = re.compile(rf"(?i)^(?:{_SUBJECT}\s+)?(?:have\s+|has\s+|had\s+)?{_ADV}*(?P<verb>[\w\-]+(?:\s+(?:out|off|through|over|about|for|on|in|with|against|up))?)\s+(?:[\w'’\-]+\s+){{0,2}}?(?P<event>{_EVENT})")
_LETS = re.compile(rf"(?i)^(?:{_SUBJECT}\s+)?(?:allow|permit|enable|let|cause|get|prevent|block|stop)\w*\s+(?:\S+\s+){{1,4}}?(?:to\s+(?:be\s+)?(?:{_BASE_RE}|{_PART_RE})|(?:from\s+)?{_CHANGING}){_R}")
# Verbs for what one means to do, asks for or puts off. What they act on has not been done by that.
_MEANS = re.compile(rf"(?i)^(?:{_SUBJECT}\s+)?(?:have\s+|has\s+)?(?:tentatively|hypothetically|refus\w+\s+to|(?:plan|propos|request|postpon|defer|delay|consider|suggest|recommend|ask|decid|intend|agre|discuss|investigat|estimat|veto|shelv|schedul|cancell?|reject|declin)(?:e|es|ed|ing|n|red|ring|ned|ning|s)?){_R}(?!\s*$)(?!\s+(?:\S+\s+)?{_ROWS}{_R})")
_LEAVES = re.compile(rf"(?i)^(?:{_SUBJECT}\s+)?(?:leav(?:e|es|ing)|left|keep(?:s|ing)?|kept|retain(?:s|ed|ing)?|spare[sd]?){_R}(?!(?:\s+\S+){{0,2}}?\s+{_ROWS}{_R})")
_PREFIX = re.compile(r"(?i)^\W*(?P<word>[A-Za-z][\w\- #]{0,40}?(?:\([^)\n]*\))?!?(?:\s+v?\d[\w.]*)?|ø+(?:\s+[\wø]+)?|v?\d[\w.]*)\s*:\s+(?=\S)")
_PLAIN_PREFIX = re.compile(r"(?i)^(?:(?:new\s+)?(?:docs?|documentation|style|readme|feat|feature|fix|perf|refactor|chore|build|ci|hotfix|schema|db|data|infra|ops|config|sql|model|etl|security|cleanup|clean-up|maintenance|emergency|urgent|quick|breaking|merge|pr|mr|ticket|issue|jira|change|update|release|version|deploy|deployment|patch|migration|bugfix|bug|job|service|api|access review)"
                           r"(?:\([^)]*\))?!?\s*(?:fix|change|release)?\s*(?:v?\d[\w.]*|ø+)?|ø+(?:\s+ø+)*|v?\d[\w.]*|[a-z]+-\d+|[a-z]+-[a-z\-]+|cleaned\s+up|cleaned|fixed|changed|updated|removed)$")
_CLOCK = (r"(?:yesterday|today|tonight|overnight|now|once|noon|midnight|lunch|dawn|(?:mon|tues|wednes|thurs|fri|satur|sun)day|january|february|march|april|may|june|july|august|september|october|november|december|[QqHh][1-4]|seconds?|minutes?|hours?|days?|weeks?|months?"
          r"|quarters?|years?|weekend|holidays?|morning|afternoon|evening|night|time|ago|utc|am|pm)")
_OPENS_ASIDE = re.compile(rf"(?i)^\W*(?:{_ASIDE.pattern[4:]}|see|ref|refs|part\s+of|ticket|issue|pr|closes|fixes|by|via|in|on|at|for|from|to|with|of|per|no\s+longer|now|not\s+(?!{_STATUS_NO})\S+(?:\s+\S+){{0,2}}\s*$|unused|deprecated|obsolete|(?:release|version|build|v)\s*[\dø]|\d+(?=\W*$|\s+(?:{_CLOCK}))|[A-Z]+-\d+|ø+\s*$|and\s+ø|thanks|yesterday|today|finally){_R}")
_PRONOUN = r"(?:it|this|that|these|they|the\s+(?:whole\s+)?(?:change|deployment|release|rollout|migration|removal|drop|rename|work|update|job|action|switch|rotation|revocation|operation|run|deploy))"
_LEAD = r"(?:(?:and|but|then|later|now|also|still|currently|only|so|or|status|state|subsequently|afterwards|again|however|yet|was|were|is|are|has|have|had|been|got|it|this|that|an?|the)\s*:?\s+)*"
_M_UNDONE = re.compile(rf"(?i)^\W*(?:{_PRONOUN}\s+)?{_LEAD}{_ADV}*{_UNDONE}{_R}")
_M_NO = re.compile(rf"(?i)^\W*(?:but\s+)?to\s+be\s|^\W*(?:{_PRONOUN}\s+)?{_LEAD}(?:{_STATUS_NO}|failed|(?:did|has|have|had|was|is|do|does)(?:\s+not|n['’]t)|never|needs?|awaits?|awaiting|waiting){_R}|^\W*(?:nothing|none\s+of\s+it|no\s+one|nobody){_R}|^\W*no\W*$")
_M_DONE = re.compile(rf"(?i)^\W*(?:{_PRONOUN}\s+)?{_LEAD}{_ADV}*(?:{_EXECUTED}|confirmed\s+(?:done|live|deployed|applied))(?:\W*$|\s+(?:to|in|on|at|by|with|today|yesterday|this|now|and|successfully|last|\d))|^\W*{_PRONOUN}\s+{_HAPPENED}{_R}")
_M_ABOUT = re.compile(rf"(?i)^\W*(?:and\s+|but\s+)?{_PRONOUN}{_R}")
# "Dropped x. Only in staging so far.", "dropped x, production is still to come"
_M_PARTLY = re.compile(r"(?i)^\W*(?:but\s+|and\s+|so\s+far\s+)?(?:only|just|not|never)\s+(?:yet\s+)?(?:in|on|at|to|for)\s|^\W*(?:but\s+|and\s+)?(?:(?:in|on|to)\s+)?(?:the\s+)?prod(?:uction)?\b.*\b(?:still|next|follows?|pending|come|later|waits?|remains?|not|unchanged|untouched|tomorrow|soon|will)\b")
_BREAK = re.compile(r"(?P<end>\s*;\s*|\s*\n\s*|[.!](?:\s+|$)|\?(?:\s+|$))|(?P<mark>\s+(?:--|[\u2013\u2014-])\s+|(?:^|\s+)[(\[]|[)\]](?!!?:)\s*)|(?P<soft>,\s+(?!ø+(?:\s*,|\s+and\s))|\s+but\s+|\s+yet\s+)|(?P<join>\s+(?:and\s+then|and|then|or|[+&/])\s+)")


_TOLD = re.compile(rf"(?i){_L}(?:(?:that|which|who|where|why|how|whether|after|before|because|when|since|if|saying|say)\s+(?=(?:[^\s]+\s+){{0,6}}?{_CHANGED}{_R})|(?:for|about|of|on|over|from|against)\s+(?:{_DET})?{_CHANGING}{_R}|(?:for|about|on|over|against)\s+(?:{_DET})?{_NOUN}\s+of\s|(?:about|regarding|concerning)\s+(?=(?:\S+\s+){{0,3}}?ø)|to\s+(?:drop|remove|delete|rename|revoke|rotate|keep|change|alter|convert|replace|disable|retire){_R})")


# -- where, when and for whom it was done ----------------------------------------------------------
# What stands behind the thing can take the statement back: "dropped x in my branch", "from the sprint", "tonight". Each phrase is read by its
# preposition and its last word. Words of a kind that is known pass. Any other phrase that says where or when leaves the statement open.
_WHERE = r"(?:in|on|at|from|off|within|inside|into|onto|to|across|over|under|throughout|through|until|as|behind|against|between|toward|towards|out\s+of|versus|vs)"
_WHY = r"(?:in\s+(?:favou?r|line|accordance|response|reaction|addition|view|the\s+course)\s+(?:of|with|to)|by|per|with|via|using|for|of|without|due\s+to|because\s+of|despite|after|before|during|since|along\s+with|together\s+with|instead\s+of|rather\s+than|thanks\s+to)"
# Parts of a running system. "from the feed" and "from the ledger table" say where a thing was. "From the sprint" does not.
_SYSTEM = (r"(?:prod(?:uction)?|tables?|feeds?|exports?|imports?|payloads?|schemas?|views?|models?|files?|datasets?|data|databases?|dbs?|warehouse|lake|marts?|buckets?|topics?|queues?|streams?|ind(?:ex|exes|ices)|quer(?:y|ies)|messages?|events?|records?|rows?|requests?"
           r"|responses?|apis?|endpoints?|interfaces?|pipelines?|jobs?|dags?|tasks?|services?|apps?|applications?|servers?|hosts?|clusters?|nodes?|instances?|containers?|pods?|images?|environments?|configs?|configurations?|settings?|systems?|platforms?|modules?"
           r"|packages?|class(?:es)?|functions?|code|scripts?|loaders?|exporters?|importers?|parsers?|joins?|outputs?|inputs?|extracts?|sources?|targets?|sinks?|upstream|downstream|storage|archives?|partitions?|caches?|pools?|stores?|catalog(?:ue)?|registry|roles?"
           r"|groups?|accounts?|polic(?:y|ies)|gateways?|prox(?:y|ies)|clients?|producers?|consumers?|workers?|columns?|fields?|keys?|variables?|regions?|zones?|everywhere|vault|primary|bus|contracts?|serializers?|console|steps?|users?|owners?|partners?|customers?|vendors?|shipments?|orders?|invoices?)")
# What a thing has: "drop x column", "reduce x pool size".
_OF_THING = (r"(?:size|limits?|timeouts?|retries|retry|count|width|length|values?|types?|names?|key|handling|logic|checks?|grants?|access|permissions?|rights?|rules?|rounding|parsing|validation|defaults?|flags?|options?|parameters?|connections?|memory|capacity"
             r"|threshold|filter|format|mapping|lookup|usage|call|calls|cast|column|field|table|step|row|rows|dedup|join|index|secret|password|token|credential|credentials|certificate|version|header|label|labels|contact)")
_RUN = r"(?:releases?|versions?|deploy(?:ment)?s?|rollouts?|migrations?|hotfix|patch|maintenance|outages?|incidents?|windows?|freeze|clean-?up|runs?|builds?|upgrades?|updates?|refactor(?:ing)?|audits?|commits?|change|changes)"
# Work on something that is not what runs.
_UNREAL = (r"(?:branch(?:es)?|fork|staging|sandbox|tests?|testing|dev|development|qa|uat|demo|preview|prototype|drafts?|designs?|diagrams?|paper|mock-?ups?|spec|specification|proposals?|documents?|docs?|documentation|wiki|sprints?|backlog|plans?|roadmap|agenda|tickets?|reviews?"
           r"|slides?|sketch|theory|principle|laptop|copy|clone|experiments?|simulations?|rehearsal|training|lab|local|locally|canary|example|exercise|drill|sake|discussions?|meeting|vote)")
_MANNER = r"(?:go|hand|mistake|accident|default|purpose|force|good|ever|request|error|design|law|all|scratch|place|full|part|parts|half|once|speed|safety|simplicity|clarity|now|then)"
_CHANGERS = r"(?:chang|set|renam|switch|convert|mov|migrat|map|point|repoint|redirect|lower|rais|reduc|increas|cut|turn|swap|shift|bump|updat|replac|alter|modif|grow|shrink|shrunk|shrank|extend|limit|cap|upgrad|downgrad|rout|connect|attach|add|assign|grant|copy|copi|send|sent|writ|wrote|export|publish|expos|merg|split|consolidat|unif|give|gave|bind|bound|link|tun|adjust|scal|resiz|truncat|round|cast|format|encod|trim|pad|set)\w*"


def _scope(clause: str, title: bool) -> bool:
    """Does all that stands behind the thing fit a change that was made in the running system?

    A title says no time of its own, so one that names a day or an hour announces more than it reports.
    """

    if re.search(rf"(?i){_L}(?:my|your|his|her|their|someone's)\s+(?:\w+\s+)?(?!{_SYSTEM}){_UNREAL}{_R}|{_L}{_WHERE}\s+(?:my|your)\s", clause) or re.search(rf"(?i){_L}only{_R}(?!\s+in\s+prod)(?<!production only)(?<!prod only)", clause) and not re.search(r"(?i)not\s+only", clause):
        return False
    if re.search(rf"(?i){_L}with\s.*\soff\W*$|{_L}(?:except|but|outside|excluding|apart\s+from)\s+(?:(?:in|on|for|of)\s+)?(?:the\s+)?prod(?:uction)?{_R}", clause):
        return False
    first = re.search("ø+", clause)
    if first is None:
        return not any(re.match(rf"(?i)(?:\S+\s+){{0,3}}?{_UNREAL}\W*$", phrase) for phrase in re.split(rf"(?i){_L}(?:{_WHERE}|{_WHY}){_R}", clause)[1:])
    ends = [found.end() for pattern in (_DONE_PASSIVE, _DONE_EVENT, _DONE_TITLE_IS, _DONE_NOW, _DONE_ACTIVE) if (found := pattern.search(clause)) and found.end() > first.start()]
    if not ends and not _DONE_ACTIVE.search(clause) and not _TITLE.search(clause) and (found := _DONE_SHORT.search(clause)):
        ends = [found.end()]
    front, tail = clause[:first.start()], clause[max(ends) if ends else first.end():]
    changers = re.search(rf"(?i){_L}{_CHANGERS}{_R}", clause) is not None
    if re.match(rf"(?i)\W*{_WHERE}\s", front) and not _known(re.split(r",|\s(?=we\s|i\s|they\s|the\s\w+\s\w+ed\s)", re.sub(rf"(?i)^\W*{_WHERE}\s+", "", clause), maxsplit=1)[0], False):
        return False
    if any(re.match(rf"(?i)(?:{_DET})?(?:\w+\s+)?{_UNREAL}\s*(?:$|,)", phrase) for phrase in re.split(rf"(?i){_L}{_WHERE}{_R}\s*", front)[1:]):
        return False
    words = [part for part in re.split(rf"(?i)\s*({_L}(?:{_WHY}|{_WHERE}){_R})\s*", tail)]
    lead = re.sub(r"[^\w\s]", " ", words[0]).strip()
    if lead and not _plain(lead):
        return False
    if title and re.search(rf"(?i){_L}(?!now{_R}|once{_R}){_CLOCK}{_R}", lead):
        return False
    for word, phrase in zip(words[1::2], words[2::2], strict=True):
        word, phrase = re.sub(r"\s+", " ", word.lower()), phrase.strip(" ,.;:!\"'")
        if not phrase:
            continue
        if re.fullmatch(_WHY, word):
            if word in ("for", "with", "of") and re.search(rf"(?i){_L}{_UNREAL}{_R}", phrase) or word == "during" and re.search(r"(?i)test|demo|rehears|experiment|simulation|meeting|discussion", phrase):
                return False
        elif word in ("to", "into", "onto") and re.fullmatch(rf"(?i)go|be|do|come|(?:\w+\s+)?{_CLOCK}", phrase):
            return False
        elif word in ("to", "into", "onto") and changers or word == "from" and changers and "to" in words[1::2] or word == "as" and re.match(r"(?i)(?:an?\s+)?(?:(?:free|plain|raw|quoted)\s+)?(?:text|string|number|int\w*|decimal|float|double|date|timestamp|bool\w*|json|varchar|numeric|bigint|ø|part\b|unused|one|usual|well|\w+(?:ed|ing)\b)", phrase):
            if re.fullmatch(rf"(?i)(?:[\w\-]+\s+){{0,3}}?{_UNREAL}", phrase):
                return False
        elif word in ("from", "off", "out of") and re.fullmatch(rf"(?i)(?:.*\s)?(?:{_CLOCK}|{_RUN}|{_MANNER})", re.sub(r"(?i)\s+(?:today|yesterday|overnight|(?:last|this)\s+\w+|now|again)$", "", phrase)) and not title or word in ("under", "behind") and not re.fullmatch(r"(?i)(?:(?:ticket|change|incident|issue|pr)\s+)?(?:ø+|#?\d.*|[a-z]+-\d+)", phrase):
            return False
        elif not _known(phrase, title):
            return False
    return True


_PLAIN_WORD = re.compile(rf"(?i)(?:ø+|\d[\w.]*|{_ADV_END}|{_OF_THING}|{_SYSTEM}|{_PART_RE}|or|not\s+later|(?:last|this|earlier|the|other|early|late)(?=\s+(?:\w+\s+)?{_CLOCK}{_R})|(?:\w+\s+){{1,2}}ago|(?<=last ){_CLOCK}|(?<=this ){_CLOCK}|(?<=other ){_CLOCK}|(?<=early ){_CLOCK}|(?<=late ){_CLOCK}|\w+(?=\s+{_OF_THING}\s*$)){_R}\s*")


def _plain(words: str) -> bool:
    """Only words that belong to the thing, or say nothing against it. They are read one after the other, so that a long text cannot take long."""

    at = 0
    while at < len(words):
        if re.compile(r"(?i)and\b").match(words, at):
            return True
        found = _PLAIN_WORD.match(words, at)
        if found is None or found.end() == at:
            return False
        at = found.end()
    return True


# Something that was done to it, or not: "proposed", "rejected", "unmerged". The exceptions say how it is built.
_UNSURE = re.compile(r"(?i)(?!(?:shared|nested|partitioned|clustered|materiali[sz]ed|hosted|managed|distributed|replicated|combined|merged|deployed|released|exported|imported|loaded|used|named|called|affected|feed|speed|red|seed)$)(?:un\w+|non-?\w*|\w{2,}ed|future|open|fake|dummy|sample|imaginary|possible|potential|alternative)")
_RUN_WORD = re.compile(rf"(?i)(?:the|a|an|our|its|this|that|last|same|latest|current|previous|regular|nightly|daily|weekly|monthly|big|live|emergency|\d[\w.]*|ø+|{_CLOCK}|{_RUN}|{_SYSTEM}|deployed|released|merged|of|and)")


def _known(phrase: str, title: bool) -> bool:
    """Is this a place in the system, a run of it, or a time that fits? ``title``: a day or an hour in it is still to come."""

    phrase = re.sub(rf"(?i)\s+(?:{_ADV_END}|today|yesterday|too|as\s+well)\s*$", "", re.sub(r"[^\w\s\-:.]", " ", phrase).strip())
    phrase = re.split(r"(?i)\s+(?:and|or)\s+", phrase)[-1].strip(" .:")
    last = re.search(r"[\w.:\-]+$", phrase)
    if last is None:
        return True
    head, before = last.group(), phrase[:last.start()].split()
    if before and re.fullmatch(r"\d[\w.:]*|ø+", head) and re.fullmatch(rf"(?i){_CLOCK}|{_RUN}|{_SYSTEM}|{_UNREAL}", before[-1]):
        head = before[-1]
    elif before and re.fullmatch(r"(?i)table|schema|topic|queue|bucket|host|cluster|database|dataset|index|view|stream|region|zone", before[-1]) and not re.fullmatch(rf"(?i){_UNREAL}", head):
        return True  # "on table visits" calls it by its name
    if re.fullmatch(rf"(?i){_UNREAL}", head) and not re.fullmatch(rf"(?i){_SYSTEM}", head):
        return False
    # A word before it can say that it is not what runs: "in the proposed schema", "in an open change".
    if any(_UNSURE.fullmatch(word) for word in before) or re.fullmatch(rf"(?i){_RUN}", head) and not all(_RUN_WORD.fullmatch(word) for word in before):
        return False
    if re.fullmatch(rf"(?i){_CLOCK}", head) or re.fullmatch(r"\d{1,2}:\d\d(?::\d\d)?|\d{4}-\d\d-\d\d", head):
        return not title or re.fullmatch(r"\d{4}-\d\d-\d\d|(?i:now|once)", head) is not None
    return re.fullmatch(rf"(?i)ø+|\d[\w.%]*|{_SYSTEM}|{_RUN}|{_MANNER}|{_OF_THING}", head) is not None and not any(re.fullmatch(rf"(?i){_UNREAL}|priority|imaginary|parallel|scratch|first|to-do|todo|pull|merge", word) for word in before)


@dataclass(frozen=True)
class Part:
    """One statement within a description, and where it stands."""

    start: int
    end: int
    label: Label
    undone: bool = False  # it took place and was taken back, at a time that the text does not tie to the failure
    tied: bool = False  # the outcome is stated of the very thing, although a subordinate clause names it


def _aside(clause: str) -> int:
    # "the rename of x to route": after a word for turning one thing into another, "to" names what it became.
    turns = re.search(rf"(?i){_L}(?:renam|switch|convert|chang|turn)\w*\s(?:[^ø]*\s)?ø+\s+(?=to\s)", clause)
    found = next((item for item in _ASIDE.finditer(clause) if clause[:item.start()].strip() and not (turns and item.start() == turns.end())), None)
    return found.start() if found else len(clause)


def main_clause(text: str, names: Iterable[str] = ()) -> str:
    """The part that says what was done, without the reason, the purpose or what is told about the thing."""

    found = next((item for item in _ASIDE.finditer(hide(text, names)) if text[:item.start()].strip() and not re.match(r"(?i)instead|rather", item.group())), None)
    return text[:found.start()] if found else text


def _elsewhere(clause: str) -> bool:
    """Is the change of the named thing told only in a subordinate clause? "Fixed the bug that dropped x" drops nothing."""

    found = _TOLD.search(clause)
    return bool(found) and "ø" not in clause[:found.start()] and "ø" in clause[found.start():]  # type: ignore[union-attr]


def _statement(clause: str) -> tuple[Label, bool]:
    """What one clause states about the action it names, and whether it does so in the past or the perfect. The whole clause is read."""

    label, firm = _core(clause)
    if label == "COMPLETED" and not _DONE_ARROW.search(clause):
        text = clause.strip(" \t\"'“”*")
        main = text[:_aside(text)].strip()
        # "x is dropped on friday" can tell a plan as well as a fact.
        present = re.search(rf"(?i){_L}(?:is|are|gets?)\s+(?!now\s){_ADV}*{_PART_RE}{_R}", main) is not None
        if not _scope(main, not firm or present) or re.search(rf"(?i){_L}except\s+(?:in|on|for)\s", text) or re.search(rf"(?i){_L}{_RUN}\s+(?:that|which)\s", text) and _NEVER.search(text[len(main):]) or not firm and re.search(rf"(?i){_L}(?:where|when|if|as)\s+(?:needed|possible|necessary|required|appropriate|applicable|convenient){_R}|{_L}(?:after|before|when|once){_R}", text) and re.search(rf"(?i){_L}{_CHANGED}{_R}", main):
            return "UNCERTAIN", firm
    return label, firm


def _core(clause: str) -> tuple[Label, bool]:

    clause = clause.strip(" \t\"'“”*")
    clause = re.sub(r"^(?:[A-Z]{2,}-\d+|#\d+)\s+(?=\w)", "", clause)
    clause = re.sub(rf"(?i)^(?:after|since|during|following)\s+(?:(?!{_FINITE.pattern[4:]}|we{_R}|i{_R})\S+\s+){{1,6}}?(?={_SUBJECT}\s+{_ADV}*{_PAST_RE}{_R})", "", clause)
    whole, main = clause, clause[:_aside(clause)].strip()
    if _DONE_ARROW.search(clause):
        return "COMPLETED", False
    if _ORDERED.search(whole) and not _NEVER.search(whole) and not _DOUBT.search(whole):
        return "COMPLETED", True
    if _APPLIED.search(whole) and not _NEVER.search(whole) and not _DOUBT.search(whole) and not _ELSEWHERE.search(whole) and not _WOULD.search(whole):
        return "COMPLETED", True
    if relative := _DONE_RELATIVE.search(whole):
        return ("UNCERTAIN" if _DOUBT.search(whole) or _NEVER.search(relative.group()) else "COMPLETED"), True
    if _LEAVES.search(main):
        return "NOT_COMPLETED", False
    if not _NEVER.search(main) and not _DOUBT.search(whole) and re.search(rf"(?i){_L}(?:access|permissions?|rights?|grants?|roles?|privileges?){_R}.*{_WAS}{_ADV}*withdrawn{_R}", main):
        return "COMPLETED", True
    refused = bool(_NEVER.search(main) or _WOULD.search(main) or re.search(rf"(?i){_L}(?:is|are|was|were|has|have|had|got|remains?|stays?|be)\s+(?:been\s+)?{_ADV}*(?:{_MISSED}){_R}|{_L}(?:failed|got\s+stuck|has\s+no\s+date|on\s+(?:hold|ice|the\s+(?:roadmap|agenda|backlog|wish\s*list))|off\s+the\s+table|out\s+of\s+scope|overdue|still\s+open){_R}", main))
    if _DOUBT.search(whole[:len(main) + 1] if not whole.endswith("?") else whole) or _ELSEWHERE.search(main) and not re.search(rf"(?i){_L}production{_R}", main):
        return "NOT_COMPLETED" if refused and not whole.endswith("?") else "UNCERTAIN", False
    if refused or re.match(r"(?i)(?:if|when|once|until|unless|suppose|assuming)\b", clause):
        return "NOT_COMPLETED", False
    if _MEANS.search(whole) or _HEADLINE_NO.search(whole):
        return "NOT_COMPLETED", False
    fronted = re.sub(rf"(?i)^(?:{_TIME}){{1,2}}(?=(?:{_SUBJECT}\s|{_PAST_RE}{_R}|{_THING}{_WAS}))", "", main)
    for text in dict.fromkeys((main, fronted)):
        if _DONE_CARRIED.search(text) or _DONE_EVENT.search(text) or _DONE_TITLE_IS.search(text):
            return "COMPLETED", True
        if _HEADLINE.search(text) and not re.match(rf"(?i)(?:planned|proposed|requested|scheduled){_R}", text) and not _AHEAD.search(main) and not _CONDITION.search(whole) and not _FINITE.search(text) and not _TOLD_OF_IT.search(text):
            return "COMPLETED", False
        if _elsewhere(whole) and not re.match(rf"(?i)(?:{_SUBJECT}\s+)?{_ADV}*(?:{_THIRD_RE}|{_BASE_RE}|{_PAST_RE})\s+ø", whole):
            return "UNCERTAIN", False
        governed = _GOVERNS.search(text)
        if _DONE_NOW.search(text):
            return "COMPLETED", True
        passive = _DONE_PASSIVE.search(text)
        if passive and re.search(rf"(?i){_L}(?:kept|left|retained|spared|preserved){_R}\W*(?:$|\s(?:as|in|alone|for))", passive.group() + text[passive.end():passive.end() + 8]):
            return "NOT_COMPLETED", False
        if passive and not _AHEAD.search(main):
            return ("UNCERTAIN" if re.search(rf"(?i){_L}(?:for|about|as)\s+{_EVENT}", text[passive.end():]) else "COMPLETED"), True
        if governed and not re.match(rf"(?i)(?:{_WAS.strip()}|of|the|a|an)$", governed["verb"]) or _LETS.search(whole):
            # The verb acts on a change, as in "skip the removal of x" or "talked through dropping x". Only carrying it out would complete it.
            return ("NOT_COMPLETED" if _AHEAD.search(main) or _CONDITION.search(whole) or re.match(r"(?i)\W*(?:skip|stop|allow|permit|enabl|refus|reject|den|block|prevent|avoid|paus|suppress|withh|bypass|omit|ignor|revert)", governed["verb"] if governed else text) else "UNCERTAIN"), False
        ahead = bool(_AHEAD.search(main))
        if not ahead and (_DONE_PERFECT.search(text) or _DONE_ACTIVE.search(text) or _DONE_SHORT.search(text)):
            active = _DONE_ACTIVE.search(text)
            if not active and re.match(rf"(?i)\s*to\s+{_BASE_RE}{_R}", clause[len(text):]) and "ø" not in text:
                return "UNCERTAIN", False  # "exception granted to keep x"
            if active and _FINITE.search(text[active.end():]):
                return "UNCERTAIN", False  # "dropped x was a mistake" says something else
            return "COMPLETED", True
        if _TITLE.search(text) or _DONE_THIRD.search(text):
            if ahead or _CONDITION.search(whole):
                return "NOT_COMPLETED", False
            return ("UNCERTAIN" if _FINITE.search(text) or _TOLD_OF_IT.search(text) else "COMPLETED"), False  # "drop x is on the roadmap" speaks about dropping it
    return ("NOT_COMPLETED" if _AHEAD.search(main) else "UNCERTAIN"), False


@lru_cache(maxsize=4096)
def _parts(hidden: str, known: frozenset[str]) -> tuple[Part, ...]:
    parts: list[Part] = []
    firm: list[bool] = []  # stated as past
    start, link, first = 0, "end", 0
    carried: Label | None = None
    opened = awaiting = elsewhere = contrast = False

    def amend(label: Label | None, *, undone: bool = False, tied: bool = False) -> None:
        for i in range(first, len(parts)):
            old = parts[i]
            parts[i] = Part(old.start, old.end, label or old.label, old.undone or undone, old.tied or tied)

    for found in [*_BREAK.finditer(hidden), None]:
        end = found.start() if found else len(hidden)
        if found and found.lastgroup == "join" and not re.match(rf"(?i)(?:{_ADV})*(?:(?:{_SUBJECT}|{_PRONOUN})\s|(?:{_BASE_RE}|{_PAST_RE}|{_GERUND_RE}|{_CHANGING}|is|are|was|were|has|have|had|it|leave|left|leaving|closed|nothing|nobody|not|plans?|{_UNDONE}|the\s+\w+|this|in\s+production|column\s|{_STATUS_NO}){_R})", hidden[found.end():]):
            continue  # "drop x and y"
        if found and (found.group().strip() in (")", "]") and not opened or found.lastgroup == "soft" and re.match(rf"(?i)(?:and\s+)?(?:(?!{_STATUS_NO}{_R})not(?!\s+(?:in|on|at|to|for)\s)|rather\s+than|instead\s+of)\s+[^ø,;.\s]+(?:\s+[^ø,;.\s]+)?\s*(?:$|[.;\n])", hidden[found.end():])):
            continue  # "f(x)", "as text, not as a number"
        text, place = hidden[start:end], start
        if text.strip():
            if link != "join" and not _DONE_ARROW.search(text) and (prefix := _PREFIX.match(text)):
                word = prefix["word"].strip()
                if _PLAIN_PREFIX.match(word) or word.lower() in known:
                    place, text = start + prefix.end(), text[prefix.end():]
                elif not _DONE_ARROW.search(text):
                    before, after = word, text[prefix.end():]
                    if re.match(rf"(?i)\W*(?:{_STATUS_NO}|reverted|undone|rolled\s+back){_R}", before + ":"):
                        parts.append(Part(start, end, "NOT_COMPLETED"))
                        firm.append(False)
                        text = ""
                    elif len(parts) > first and re.fullmatch(r"(?i)(?:status|state)", word):
                        text = after
                    elif _statement(after)[0] == "COMPLETED" and not re.match(rf"(?i){_BASE_RE}{_R}|{_THING}ø", before):
                        # "Hypothesis: drop x". What is not known to be a mere heading may take it back.
                        said: Label = "COMPLETED" if re.fullmatch(rf"(?i){_LEAD}{_EXECUTED}", before) or (to := re.fullmatch(r"(?i)(?:deployed|released|shipped|rolled\s+out|pushed|applied)\s+(?:to|in|on)\s+(.+)", before)) and _known(to[1], False) else "UNCERTAIN"
                        parts.append(Part(start, end, said))
                        firm.append(False)
                        text = ""
                    else:  # "drop x: vetoed by the team"
                        label, past = _statement(before)
                        parts.append(Part(start, start + prefix.end(), label))
                        firm.append(past)
                        text, link = after, "mark"
            has = len(parts) > first
            named = re.search(r"ø", text) is not None
            if text.strip() and has and (link == "mark" or not named or _M_UNDONE.search(text)):
                previous = parts[-1]
                if not named and re.match(r"(?i)\W*(?:which|that)\s", text) and _NEVER.search(text) and re.search(r"(?i)\b(?:yet|out|live|deployed|released|merged|shipped|applied|production)\b", text):
                    amend("UNCERTAIN" if previous.label == "COMPLETED" else None)
                    text = ""
                elif not named and (_M_PARTLY.search(text + " ") or contrast and re.match(r"(?i)\W*(?:in|on|for|at|to)\s", text)):
                    amend("UNCERTAIN" if previous.label == "COMPLETED" else None)
                    text = ""
                elif _M_UNDONE.search(text) and (not named or link in ("join", "soft")):
                    amend(None, undone=True)
                    text = ""
                elif _M_NO.search(text) and not re.match(rf"(?i)\W*(?:but\s+)?(?!{_STATUS_NO}{_R})not\s", text) and not (opened and re.match(r"(?i)(?:was|were)\b", text)):
                    amend("UNCERTAIN" if firm[-1] and previous.label == "COMPLETED" else "NOT_COMPLETED")
                    text = ""
                elif _M_DONE.search(text) and not _DOUBT.search(text):
                    if previous.label == "UNCERTAIN" and not _DOUBT.search(hidden[previous.start:previous.end]) or previous.label == "COMPLETED":
                        amend("COMPLETED")
                    elif previous.label == "NOT_COMPLETED":
                        amend("COMPLETED" if re.search(rf"(?i){_L}to\s+be\b|^\W*(?:planned|scheduled)", hidden[previous.start:previous.end]) else "UNCERTAIN")
                    text = ""
                elif link == "soft" and re.match(r"(?i)\W*or\s", text):
                    amend("UNCERTAIN")
                    text = ""
                elif link in ("join", "soft") and re.match(rf"(?i)\W*(?:(?:so|and|but|then|which\s+is\s+why)\s+)?(?:{_PRONOUN}\s+)?{_WAS}{_ADV}*{_PART_RE}\W*$", text) and not re.search(rf"(?i){_MISSED}", text):
                    amend("COMPLETED", tied=True)  # "the owners wanted x gone, so it was dropped"
                    text = ""
                elif link in ("join", "soft") and re.match(rf"(?i)\W*(?:(?:so|and|but|then)\s+)?(?:(?:{_SUBJECT})\s+)?{_ADV}*{_PAST_RE}\s+(?:it|them){_R}", text) and not _DOUBT.search(text):
                    amend("COMPLETED", tied=True)  # "we were asked to keep x but dropped it"
                    text = ""
                elif re.fullmatch(r"(?i)\W*(?:(?:the|column|field|table|role|index|variable|type|api|key)\s+)*ø+\W*", hidden[previous.start:previous.end]) and re.match(rf"(?i)\W*{_ADV}*(?:gone|{_PART_RE}){_AFTER}", text):
                    amend("COMPLETED")  # "x: removed on 3 march"
                    text = ""
                elif link == "soft" and not firm[-1] and re.match(rf"(?i)\W*(?:{_PART_RE}|\w+ed)\s+(?:to|by|on|for|with|in|from|at)\s", text):
                    amend("UNCERTAIN")  # "drop x, assigned to ana"
                    text = ""
                elif _DOUBT.search(text) and link in ("mark", "soft") or link in ("mark", "soft", "join") and not opened and re.match(r"(?i)\W*(?:is|was|are|were|has|have|had)\b", text) and not _M_DONE.search(text) or _M_ABOUT.search(text) and link != "end" and _statement(text)[0] != "COMPLETED":
                    amend("UNCERTAIN")
                    text = ""
                elif opened and re.match(r"(?i)(?:was|were)\b", text):
                    text = ""  # "(was proposed in rfc 12)" tells its past
                elif _OPENS_ASIDE.search(text):
                    if previous.label == "COMPLETED" and not firm[-1] and (_CONDITION.search(text) or _AHEAD.search(text)):
                        amend("NOT_COMPLETED")
                    elif _ELSEWHERE.search(text):
                        amend("UNCERTAIN")
                    text = ""
                elif link == "mark" and not re.fullmatch(r"\W*[A-Z]\w*\W*", text) or link == "soft" and re.search(r"(?i)\w+ed\b", text) and _statement(text)[0] != "COMPLETED":
                    amend("UNCERTAIN" if _statement(text)[0] != "NOT_COMPLETED" or firm[-1] else "NOT_COMPLETED")  # a remark that is not understood
                    text = ""
                elif not named and _statement(text)[0] == "UNCERTAIN":
                    text = ""
            if text.strip():
                lead = re.match(r"(?i)\W*(?:but\s+|and\s+|also\s+)?not\s+(?=ø|the\s|column|field|table|role|variable|index)", text)
                if has and lead:
                    parts.append(Part(place, end, "NOT_COMPLETED"))
                    firm.append(False)
                elif has and link == "soft" and re.match(rf"(?i)\W*(?:which|that)\s+(?:{_THIRD_RE}|{_PAST_RE}|{_CHANGED})\s", text):
                    parts.append(Part(place, end, parts[-1].label, parts[-1].undone))  # "deployed release 9, which drops x"
                    firm.append(firm[-1])
                elif has and link in ("join", "soft") and re.match(r"(?i)\W*(?:column\s+|field\s+)?ø+(?:\s+(?:included|excluded|too|as\s+well))?\W*$", text):
                    parts.append(Part(place, end, parts[-1].label, parts[-1].undone))
                    firm.append(firm[-1])
                else:
                    label, past = _statement(text)
                    if awaiting:
                        label = "UNCERTAIN" if elsewhere and label == "COMPLETED" else "NOT_COMPLETED" if not elsewhere else label  # "if approved, x is dropped"
                    if carried and not past and re.match(rf"(?i)\W*(?:{_BASE_RE}|{_GERUND_RE}|{_CHANGING}){_R}", text) and label == "COMPLETED":
                        label = carried  # "plan to drop x and rename y"
                    if link == "mark" and has and opened and label == "COMPLETED":
                        label = parts[-1].label
                    parts.append(Part(place, end, label))
                    firm.append(past)
        if found is None:
            break
        kind = found.lastgroup or "end"
        awaiting = kind == "soft" and len(parts) == first + 1 and "ø" not in text and re.match(rf"(?i)\W*(?:if|once|unless|until|when|as\s+soon\s+as|assuming|provided|pending|tomorrow|soon|next\s+\w+){_R}", hidden[parts[-1].start:parts[-1].end]) is not None
        elsewhere = kind == "soft" and len(parts) == first + 1 and "ø" not in text and re.match(r"(?i)\W*(?:in|on|at|within)\s", hidden[parts[-1].start:parts[-1].end]) is not None \
            and not _known(re.sub(r"(?i)^\W*\w+\s+", "", hidden[parts[-1].start:parts[-1].end]), False)
        awaiting = awaiting or elsewhere  # "in the draft, x was dropped"
        if parts and len(parts) > first and parts[-1].label != "COMPLETED":
            last = hidden[parts[-1].start:parts[-1].end]
            lone = not re.search("ø", last) and not re.match(rf"(?i)\W*(?:{_BASE_RE}|{_PAST_RE}){_R}", last)
            if kind == "join" and (re.search(rf"(?i){_L}(?:to|whether|not|about|if|will|would|may|might|could|should|never|against|for|{_CHANGING}){_R}", last)) or kind == "soft" and lone:
                carried = parts[-1].label
            elif kind != "join":
                carried = None
        elif kind != "mark":
            carried = None
        opened, contrast = found.group().strip() in ("(", "["), found.group().strip().lower() == "but"
        if kind == "end":
            # A question is not a statement, and a remark after it may still belong to it.
            if found.group().startswith("?"):
                amend("UNCERTAIN" if not any(part.label == "NOT_COMPLETED" for part in parts[first:]) else None)
            following = hidden[found.end():]
            following = re.split(r"[.;\n!?]", following, maxsplit=1)[0]
            if not (_M_UNDONE.search(following) or _M_NO.search(following) or _M_DONE.search(following) or _M_PARTLY.search(following)) or re.search("ø", following):
                first = len(parts)
        link = kind
        start = found.end()
    return tuple(parts)


def statements(said: str, names: Iterable[str] = ()) -> list[Part]:
    """The statements of a description, each with its own label. Negation reaches only what it is joined to."""

    names = [name for name in names if name]
    return list(_parts(hide(said[:4000], names), frozenset(name.lower() for name in names) | {re.sub(r"[-_.]+", " ", name.lower()) for name in names}))


# -- plain statements ------------------------------------------------------------------------------
_T_WORDS = r"text|strings?|str|char|varchar\d?|nvarchar\d?|character|integers?|int|int\d+|long|bigint|smallint|tinyint|numeric|number|decimal|float\d*|double|real|date|timestamp|timestamptz|datetime|bool|boolean|jsonb?|variant"
_COMMON_WORDS = (r"(?:deduplication|long|hand|hands|mistake|accident|purpose|notice|further|without|after|before|two|three|result|results|weight|price|amount|quantity|volume|distance|currency|currencies|tariffs?|ledger|carrier|payments?|products?|items?|stock|dashboards?|the|a|an|our|its|this|that|all|both|every|each|and|or|to|from|in|on|at|of|for|by|as|into|onto|with|over|per|no|not|longer|now|then|also|so|is|are|was|were|has|have|had|been|be|we|i|it|they|there|instead|rather|than|because"
                 r"|unused|old|new|obsolete|temporary|nightly|daily|weekly|hourly|emergency|quick|routine|regular|planned|full|free|big|small|main|whole|final|faster|slower|smaller|larger|shorter|longer|fewer|more|less|higher|lower|strict|loose|empty|missing|wrong"
                 r"|step|steps|write|read|select|up|down|out|off|away|live|effect|place|gone|speed|space|cost|costs|memory|cpu|disk|heap|thread|threads|worker|parallel|concurrency|retention|log|logs|logging|level|cluster|batch|chunk|window|schedule|replica|replicas"
                 r"|index|duplicate|duplicates|null|nulls|blank|default|unique|distinct|primary|foreign|owner|admin|editor|viewer|reader|writer|member|service|security|firewall|egress|ingress|allow-?list|network|route|dns|proxy|certificate|tls|ssl|driver|library|dependency"
                 r"|jvm|sql|json|csv|api|http|url|port|header|body|line|lines|error|errors|failure|failures|traffic|load|connection|connections|pool|limits?|rate|quota|budget|time|times|zone|currency|unit|units|number|numbers|date|dates|day|today|yesterday"
                 r"|free-?text|plain|raw|text|string|str|char|varchar\d?|nvarchar|integer|int|int\d+|bigint|smallint|numeric|decimal|float\d*|double|real|timestamp|datetime|bool|boolean|jsonb?|types?|digits?|precision|scale|encoding|format)")
_NOT_PLAIN = re.compile(rf"(?i){_L}(?:{_UNREAL}|only|one|some|few|most|several|part|half|nobody|none|if|when|while|until|unless|except|but|my|your|his|her|their|someone|name|idea|next|maybe|again|once){_R}|\d+\s+(?:of|out\s+of)\s+\d+|\d+\s*%|{_L}for\s+(?:now|an?|the\s+(?:time|length|duration|moment)|\S+\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?)){_R}|{_L}from\s+memory{_R}"
                        rf"|ø.*{_L}(?:in|on|at|from)\s+(?:the\s+|an?\s+|our\s+)?(?:old|empty|temporary|temp|spare|standby|archived?|backup|replica|shadow){_R}")
_VOCABULARY = re.compile(rf"(?i)(?:ø+|\d[\w.:%]*|[a-z]+-\d+|{_COMMON_WORDS}|{_SYSTEM}|{_OF_THING}|{_CLOCK}|{_RUN}|{_NOUN}|{_CHANGING}|{_ADV.replace(chr(92) + 's+)', ')')}|{_ADV_END}|{_EXECUTED}|{_AGENT}|{_ADJ.replace(chr(92) + 's+)', ')')}|went|took|gone)")


_OUTSIDE = (r"(?:branch(?:es)?|fork|staging|stage|sandbox|dev|qa|uat|demo|preview|prototype|draft|simulat(?:or|ion)|mock(?:-?up)?|laptop|notebook|pilot(?:\s+\w+)?|canary|playground|hackathon|drill|rehearsal|dry[ -]?run|lab|test\s+(?:cluster|system|environment|env|database|account|instance|host|tables?)"
            r"|(?:non|pre)-?\s?prod(?:uction)?|local\s+copy)")
_OUTSIDE_AT = re.compile(rf"(?i){_L}(?:in|on|to|at|with|via|using|for|during|within|inside|into|through|under)\s+(?:(?!prod)[\w'’\-]+\s+){{0,2}}?{_OUTSIDE}{_R}|^\W*{_OUTSIDE}\W*:|[(\[]\s*{_OUTSIDE}\s*(?:only\s*)?[)\]]|{_L}locally{_R}")


def outside(said: str, names: Iterable[str] = ()) -> bool:
    """Does the text itself say that this was done somewhere else than in production? That holds against recorded values too."""

    names = [name for name in names if name]
    parts = [said[part.start:part.end] for part in statements(said, names) if part.label != "NOT_COMPLETED"]
    about = [part for part in parts if any(name.lower() in part.lower() for name in names)] or parts
    whole = said if len(parts) <= 1 else " ; ".join(about)
    return any(_OUTSIDE_AT.search(text) and not re.search(rf"(?i){_L}prod(?:uction)?{_R}", text) for text in [hide(whole, names)])


_PLACED = re.compile(rf"(?i){_L}(?:in|on|from|off|to|for|at|with|per)\s+(?:[\w'’\-]+\s+){{0,3}}?(?:{_UNREAL}|imagin\w*|parallel){_R}|(?<!not ){_L}only{_R}(?!\s+(?:in\s+)?prod)|{_L}(?:tonight|tomorrow|within|nice\s+to\s+have|still\s+there){_R}")


def limited(said: str, names: Iterable[str] = ()) -> str:
    """Do its own words place the change elsewhere ("PLACED": in the design, only on paper), or speak of a part or a condition ("PARTLY": for one customer, if needed)?"""

    hidden = re.split(rf"(?i),?\s+{_L}(?:because|since|although|though|due\s+to|instead\s+of|rather\s+than|after\s+the|as\s+(?:agreed|proposed|requested|planned|discussed))\s", hide(said, names), maxsplit=1)[0]
    return "PLACED" if _PLACED.search(hidden) else "PARTLY" if _NOT_PLAIN.search(hidden) or re.search(rf"(?i){_L}who{_R}", hidden) else ""


def doubted(said: str, names: Iterable[str] = ()) -> bool:
    """Does the text speak of the change as open, as in "probably lowered x" or "talked about lowering x"? Words on another matter, such as "cost saving", do not."""

    hidden = hide(said, names)
    return judge(said, names).label != "COMPLETED" and any(pattern.search(hidden) for pattern in (_DOUBT, _WOULD, _MEANS, _AHEAD, _GOVERNS))


# Every word that opens a phrase about where, for whom, how far or by what means something was done.
_OPENER = re.compile(rf"(?i){_L}(?P<word>{_WHERE}|{_WHY}|on\s+behalf\s+of|among|around|near|beyond|above|below|beside|besides|upon|inside|outside){_R}")
_HOLDER = r"(?:columns?|fields?|tables?|roles?|keys?|index|variables?|types?|steps?|environment|api|dedup|function|service|component|schema|topic|bucket|queue|name|write|read|access)"
_VALUE = rf"(?:(?:an?\s+)?(?:(?:free|plain|raw)\s+)?(?:{_T_WORDS})(?:\(\d+(?:,\s*\d+)?\))?|\d[\w.]*(?:\s?(?:%|[a-z]{{1,3}}))?|ø+)"
_WHEN = rf"(?:(?:the|last|this)\s+)?(?:(?:\d[\w:.\-]*|{_CLOCK})\s*)+"


def qualified(said: str, names: Iterable[str] = (), anchors: Iterable[str] = ()) -> bool:
    """Does the text say where, for whom, how far or by what means it was done? Then the text alone does not show that it was done where it failed.

    This looks at the structure and not at the words: a phrase counts unless it only names the thing itself ("the index on x"), gives a value ("from
    integer to text"), a new name, a date, or who did it. ``anchors`` are names from the evidence: the components, and what the failure blames.
    """

    names = [name for name in names if name]
    hidden = hide(said, [*names, *(name for name in anchors if name)])
    for part in statements(said, names):
        text = hidden[part.start:part.end]
        about = any(name.lower() in said[part.start:part.end].lower() for name in names)
        if not about and "ø" not in hide(said[part.start:part.end], names) and part is not statements(said, names)[0]:
            continue  # an action of its own, on something else
        body = re.split(rf"(?i),?\s+{_L}(?:because|since(?!\s+\d)|although|though|due\s+to|instead\s+of|rather\s+than|to\s+(?={_BASE_RE}{_R}))\s?", text, maxsplit=1)[0]
        found = list(_OPENER.finditer(body))
        for n, item in enumerate(found):
            word = re.sub(r"\s+", " ", item["word"].lower())
            phrase = body[item.end():found[n + 1].start() if n + 1 < len(found) else len(body)]
            phrase = re.split(r"(?i)\s+(?:and|or|but)\s+|\s+(?:is|was|were|has|have|had|went|took|got|are)\s", phrase, maxsplit=1)[0].strip(" ,.;:!\"'()")
            phrase = re.sub(r"(?i)\s+(?:finished|completed|ended|ran|landed|shipped|away)$", "", phrase)
            phrase = re.sub(rf"(?i)\s+(?:yesterday|today|(?:this|last)\s+{_CLOCK})$", "", phrase)
            if re.fullmatch(rf"(?i)(?:{_DET})?(?:{_HOLDER}\s+)*ø+(?:\s+(?:{_HOLDER}|ø+))*", phrase) or "ø" in body[item.end():] and re.fullmatch(rf"(?i)(?:{_DET})?{_HOLDER}(?:\s+{_HOLDER})*", phrase):
                continue
            turned = re.search(rf"(?i){_L}(?:chang|conver|switch|renam|lower|reduc|rais|increas|cut|set|limit|turn|migrat|alter|shrink|shrunk|emit|send|sent|writ|wrote|stor|publish|export|mov|cast)", body[:item.start()])
            if word in ("without", "instead of", "rather than", "by", "before", "after", "since", "as"):
                continue  # how, when or in place of what, not where. The words themselves are still read one by one
            if word in ("for", "of") and "ø" not in hide(said[part.start:part.end], names) and n == 0:
                continue  # "the key for the gateway" says which key it is: a thing without a name of its own is named by what it is for
            if word in ("from", "to", "into") and turned and re.fullmatch(rf"(?i){_VALUE}(?:,?\s+(?:and\s+)?(?:not|instead|rather)\b.*)?", phrase):
                continue
            if word == "to" and re.search(r"(?i)\brenam", body[:item.start()]) and re.fullmatch(r"[\w\-]+", phrase):
                continue
            if word in ("in", "on", "at", "since") and re.fullmatch(rf"(?i){_WHEN}", phrase) and re.search(rf"(?i){_CLOCK}|\d[:\-]\d", phrase):
                continue
            return True
        # The same without a preposition: "dropped x upstream", "dropped x host 7".
        last = body.rfind("ø")
        tail = body[last + 1:found[-1].start() if found and found[-1].start() > last else len(body)] if last >= 0 else ""
        if re.search(rf"(?i){_L}(?:upstream|downstream|everywhere|globally|here|there|{_SYSTEM}\s+\d[\w.]*){_R}", tail):
            return True
    return False


_LIMITS = re.compile(rf"(?i){_L}(?:{_OUTSIDE}|only|until|unless|if|try|test|tested|pretend\w*|see){_R}")


def plain(said: str, names: Iterable[str] = (), known: Collection[str] = frozenset()) -> bool:
    """Is every single word understood, and does none of them limit or doubt what is said?

    ``judge`` reads the form of a statement and can be misled by a word that it does not know: "dropped x during the hackathon" has a good form.
    A statement that no other fact supports may be relied on only if nothing in it is left to guess. ``known`` are words from the evidence itself.
    """

    names = [name for name in names if name]
    hidden, extra = hide(said, names), {word.lower() for word in known}
    parts = statements(said, names)
    if len(said) > 600 or not parts:
        return False
    rest, last = "", 0
    for part in parts:
        rest, last = f"{rest} {hidden[last:part.start]}", part.end
        text = hidden[part.start:part.end]
        first = re.match(r"(?i)\W*(?:we\s+)?(?:did\s+not\s+)?([\w\-]+)", text)
        about = [name for name in names if name.lower() in said[part.start:part.end].lower()]
        if len(parts) > 1 and first and first.group(1).lower() in {*_LEMMA, "leave", "touch"} and not about and (names or "ø" not in text):
            continue  # "and add tests", "but kept y": an action of its own, on something else
        text = re.sub(r"(?i)^\W*(?:which|that)\s", " ", text)
        # A reason is not what was done. It may use any word that does not limit the statement.
        body, *reason = re.split(rf"(?i),?\s+{_L}(?:because|since|although|though|due\s+to|instead\s+of|rather\s+than|after\s+the|as\s+(?:agreed|proposed|requested|planned|discussed)|to\s+(?={_BASE_RE}{_R}))\s?", text, maxsplit=1)
        if _NOT_PLAIN.search(body) or reason and _LIMITS.search(reason[0]) or not _all_known(re.sub(rf"(?i)^\W*{_PERSON}\s", " ", body), extra):
            return False
    rest = re.sub(r"(?i)\b(?:but|and)\b", " ", f"{rest} {hidden[last:]}")
    if re.match(r"(?i)\W*(?:because|since|although|though)\s", rest) and not _LIMITS.search(rest):
        return True
    return _NOT_PLAIN.search(rest) is None and _all_known(rest, extra)


def _all_known(text: str, extra: Collection[str]) -> bool:
    words = [bare for word in re.findall(r"[^\W_][\w.:%\-'’]*", text) if (bare := re.sub(r"['’]s$", "", word.strip(".:'’").lower()))]
    unknown = [n for n, word in enumerate(words) if not (word in _LEMMA or word in extra or _VOCABULARY.fullmatch(word))]
    if not unknown:
        return True
    # The object of a known verb may have any name: "join tariffs without x". Behind the thing, an unknown word can limit the statement.
    named = next((n for n, word in enumerate(words) if "ø" in word or word in extra), 0)
    return len(unknown) <= 2 and words[0] in _LEMMA and all(0 < n < named for n in unknown)


# -- the status that a record states ---------------------------------------------------------------
_KEYS = ("status", "state", "deployment_status", "change_status", "outcome", "phase", "result")
_RECORDED = ((re.compile(r"(?i)(?:roll(?:ed)?[ _-]?back|revert(?:ed)?|undone|backed[ _-]?out)$"), "UNDONE"),
             (re.compile(r"(?i)(?:not[ _-].*|cancel\w*|plan(?:ned|ning)?|propos\w*|reject\w*|schedul\w*|pending.*|draft|declin\w*|postpon\w*|deferr?\w*|on[ _-]?hold|abort\w*|skipp?\w*|request\w*|queued|waiting.*|awaiting.*|todo|backlog|denied|withdrawn|vetoed|dry[ _-]?run)$"), "NOT_COMPLETED"),
             (re.compile(r"(?i)(?:approved|fail\w*|error\w*|in[ _-]?progress|running|started|partial\w*|unknown|deploying|under[ _-]?review|in[ _-]?review|timed[ _-]?out|stopped)$"), "UNCERTAIN"),
             (re.compile(r"(?i)(?:deployed|succe\w*|completed?|applied|done|released|live|implemented|executed|finished|ok|rolled[ _-]?out|active)$"), "COMPLETED"))


def recorded_status(data: dict[str, object]) -> str:
    """What the record itself says of the change, apart from its description. Empty if it says nothing that is known."""

    lowered = {str(key).lower(): value for key, value in data.items()}
    found = {meaning for key in _KEYS if isinstance(value := lowered.get(key), str) for pattern, meaning in _RECORDED if pattern.match(value.strip())}
    return next((meaning for meaning in ("UNDONE", "NOT_COMPLETED", "UNCERTAIN", "COMPLETED") if meaning in found), "")


@dataclass(frozen=True)
class Occurrence:
    label: Label
    undone: bool = False

    @property
    def shown(self) -> bool:
        """May it serve as evidence that the change was in effect?"""

        return self.label == "COMPLETED" and not self.undone


def _spares(text: str, names: list[str]) -> Label | None:
    """Does the statement reach these names only through "without touching x", "but not x" or "after x was dropped"?"""

    def at(name: str) -> int | None:
        found = re.search(rf"(?i)(?<![\w\-]){re.escape(name)}(?![\w\-])", text)
        return found.start() if found else None

    if _ORDERED.search(hidden := hide(text, names)) or _APPLIED.search(hidden) or _DONE_RELATIVE.search(hidden):
        return None  # "the plan to drop x was carried out"
    places = [place for name in names if (place := at(name)) is not None]
    if not places:
        return None
    if (told := _TOLD.search(hidden)) and text[:told.start()].strip() and min(places) > told.start():
        return "UNCERTAIN"
    spared = _SPARED.search(hidden)
    if spared is None or not text[:spared.start()].strip() or min(places) < spared.start():
        return None
    # "use a instead of b for x" does something to x
    return "NOT_COMPLETED" if re.search(rf"(?i){_L}(?:for|in|on|from|of|to|at|when|where)\s", hidden[spared.end():min(places)]) is None else None


_DATED = re.compile(r"(?i)\b(?:on|from|by|effective|starting|as\s+of|due|for)\s+(\d{4})-(\d\d)-(\d\d)\b")


def _dated_after(said: str, recorded: datetime | None) -> bool:
    """Does it name a day that had not come when the change was recorded? A day is left for the time zones."""

    for year, month, day in _DATED.findall(said) if recorded else ():
        try:
            if date(int(year), int(month), int(day)) > recorded.date() + timedelta(days=1):  # type: ignore[union-attr]
                return True
        except ValueError:
            continue
    return False


def judge(said: str, names: Iterable[str] = (), status: str = "", recorded: datetime | None = None) -> Occurrence:
    """The label for what is said about ``names``, or about the change as a whole if they do not occur in it. ``recorded`` is when the record says that it was made."""

    names = [name for name in names if name]
    parts = statements(said, names)
    about = [part for part in parts if any(re.search(rf"(?i)(?<![\w\-]){re.escape(name)}(?![\w\-])", said[part.start:part.end]) for name in names)] or parts
    labels = {(None if part.tied or part.label != "COMPLETED" else _spares(said[part.start:part.end], names)) or part.label for part in about}
    label: Label = labels.pop() if len(labels) == 1 else "UNCERTAIN"  # type: ignore[assignment]
    undone = any(part.undone for part in about)
    if label == "COMPLETED" and _dated_after(said, recorded):
        label = "UNCERTAIN" if _statement(hide(said, names))[1] else "NOT_COMPLETED"
    meaning = recorded_status({"status": status}) if status else ""
    if meaning == "UNDONE":
        undone = True
    elif meaning == "NOT_COMPLETED":
        firm = label == "COMPLETED" and _statement(hide(said, names))[1]
        label = "UNCERTAIN" if firm else "NOT_COMPLETED"
    elif meaning == "UNCERTAIN":
        label = "UNCERTAIN" if label == "COMPLETED" else label
    elif meaning == "COMPLETED" and label == "NOT_COMPLETED":
        label = "UNCERTAIN"
    return Occurrence(label, undone)


def occurrence(said: str, names: Iterable[str] = (), status: str = "") -> Label:
    return judge(said, names, status).label


_FROM_NOUN = {"alteration": "alter", "modification": "modify", "removal": "remove", "deletion": "delete", "migration": "migrate", "replacement": "replace", "revocation": "revoke", "rotation": "rotate", "reduction": "reduce", "conversion": "convert",
              "truncation": "truncate", "disablement": "disable", "deactivation": "deactivate", "adjustment": "adjust", "introduction": "introduce", "addition": "add", "renaming": "rename", "retirement": "retire", "clean-up": "clean", "cleanup": "clean"}
_NAMED_EVENT = re.compile(rf"(?i)^(?:(?:{_SUBJECT}\s+)?(?:have\s+|has\s+|had\s+)?{_ADV}*{_CARRIED_OUT}\s+(?:with\s+)?)?{_DET}?(?:{_ADJ}|routine\s+|regular\s+|emergency\s+)*(?:(?P<noun>{_NOUN})\s+of|(?P<doing>{_CHANGING}))\s+")
_ENDS = re.compile(rf"(?i)\s+(?:{_ADV})*{_HAPPENED}{_R}")
_BY_SUBJECT = re.compile(rf"(?i)^(?:(?:{_SUBJECT}\s+(?:have\s+|has\s+|had\s+)?|(?:which|that)\s+){_ADV}*|.*?{_L}(?:that|which)\s+{_ADV}*)(?P<did>{_PAST_RE}|{_THIRD_RE}){_R}\s+")
_IS_DONE = re.compile(rf"(?i)^(?P<thing>{_THING}ø+(?:\s+(?!(?:is|are|was|were|has|have|had|got)\s)\S+){{0,3}}?|(?:(?!(?:is|are|was|were|has|have|had|got)\s)\S+\s+){{0,6}}?\S+)\s+(?:{_WAS}{_ADV}*(?P<done>{_PART_RE})|(?:is|are)\s+(?:now\s+)?(?P<gone>gone)){_R}")


def as_action(text: str, names: Iterable[str] = ()) -> str:
    """What was done in one plain form, for a part that is COMPLETED: "the removal of the index on x went live" and "the index on x was dropped" both
    begin with the verb then, as "drop the index on x" does. Whoever asks what kind of change it was needs to know one form only. The names stay as written.
    """

    text = re.sub(r"(?i)^withdr[ae]w\w*\s", "revoke ", text.strip())
    hidden = hide(text, names)
    if _DONE_ARROW.search(hidden) or re.match(rf"(?i)\W*(?:{_BASE_RE}|{_PAST_RE}){_R}(?!\s+(?:access|permissions?|on\s))", hidden) and not (_DONE_CARRIED.search(hidden) or _APPLIED.search(hidden)):
        return text
    verb, rest = "", ""
    if event := _NAMED_EVENT.match(hidden):
        word = (event["noun"] or event["doing"]).lower()
        verb, rest = _FROM_NOUN.get(word) or _LEMMA.get(word, word), text[event.end():]
        if ended := _ENDS.search(hidden, event.end()):
            rest = text[event.end():ended.start()] + text[ended.end():]
    elif state := _IS_DONE.match(hidden):
        verb = "remove" if state["gone"] else _LEMMA.get(state["done"].lower(), state["done"])
        rest = text[state.start("thing"):state.end("thing")] + text[state.end():]
    elif act := _BY_SUBJECT.match(hidden):
        verb, rest = _LEMMA.get(act["did"].lower(), act["did"]), text[act.end():]
        if verb == "lose":  # who lost it is whom it was taken from
            verb, rest = "revoke", f"{rest} from {text[:act.start('did')].strip()}"
    return f"{'revoke' if verb == 'withdraw' else verb} {rest.strip()}" if verb else text


def completed_parts(said: str, names: Iterable[str] = ()) -> list[str]:
    """The parts of a description that show that something was done and do not say that it was taken back. Each in the form of ``as_action``."""

    names = [name for name in names if name]
    return [as_action(said[part.start:part.end], names) for part in statements(said, names) if part.label == "COMPLETED" and not part.undone and (part.tied or not _spares(said[part.start:part.end], [name for name in names if name]))]


__all__ = ["doubted", "limited", "qualified", "outside", "plain", "Label", "Occurrence", "Part", "as_action", "completed_parts", "hide", "judge", "main_clause", "occurrence", "recorded_status", "statements"]
