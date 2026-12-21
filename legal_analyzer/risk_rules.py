"""Rule catalogue: clause-level risk patterns and document-level missing-protection checks.

Every rule carries a plain-English explanation and a suggested negotiation point so the
output is actionable, not just a label. Rules can have *mitigators*: balancing language
in the same clause (e.g. "either party", a notice period) that lowers the severity by one
level instead of silencing the finding.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Pattern, Tuple


def _c(*patterns: str) -> Tuple[Pattern[str], ...]:
    return tuple(re.compile(p, re.IGNORECASE | re.DOTALL) for p in patterns)


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    category: str
    severity: str
    patterns: Tuple[Pattern[str], ...]
    explanation: str
    recommendation: str
    mitigators: Tuple[Pattern[str], ...] = ()
    skip_if_stronger: bool = False  # drop this finding if the clause already has a high/critical one
    requires: Optional[Pattern[str]] = None  # the clause must also match this for the rule to apply


@dataclass(frozen=True)
class MissingCheck:
    id: str
    title: str
    severity: str
    pattern: Pattern[str]
    explanation: str
    recommendation: str


RULES: Tuple[Rule, ...] = (
    Rule(
        id="unlimited_liability",
        title="Unlimited liability",
        category="Liability",
        severity="critical",
        patterns=_c(
            r"unlimited\s+liabilit",
            r"liab(?:le|ility)\s+for\s+(?:any\s+and\s+)?all\s+(?:losses|damages|claims|costs)",
            r"without\s+(?:any\s+)?(?:limit|limitation|cap)\s+(?:on|to|as\s+to)\s+(?:its|their|the)?\s*liabilit",
        ),
        explanation="One party is exposed to losses with no ceiling, which can far exceed the value of the contract.",
        recommendation="Ask for a mutual liability cap, typically tied to fees paid in the last 12 months.",
        mitigators=_c(r"(?:shall|will)\s+not\s+exceed", r"\bcapped\s+at\b", r"limited\s+to\s+(?:the\s+)?(?:fees|amounts?|sums?)"),
    ),
    Rule(
        id="personal_guarantee",
        title="Personal guarantee / joint and several liability",
        category="Liability",
        severity="high",
        patterns=_c(r"personal(?:ly)?\s+guarant", r"jointly\s+and\s+severally\s+(?:liable|responsible)"),
        explanation="Individuals, not just the company, can be pursued for the obligations in this agreement.",
        recommendation="Remove the personal guarantee or limit it to a fixed amount and time period.",
    ),
    Rule(
        id="broad_indemnity",
        title="Broad one-sided indemnity",
        category="Liability",
        severity="high",
        patterns=_c(
            r"indemnif(?:y|ication)[^.]{0,200}?(?:any\s+and\s+all|all)\s+(?:claims|losses|damages|liabilit|costs|expenses)",
            r"hold\s+harmless[^.]{0,120}?(?:any\s+and\s+all|all)\s+(?:claims|losses|damages|liabilit|costs)",
        ),
        explanation="You may have to cover the other side's losses and legal costs, even for things you did not cause.",
        recommendation="Make the indemnity mutual, limit it to third-party claims caused by your breach or negligence, and cap it.",
        mitigators=_c(
            r"\bmutual(?:ly)?\b",
            r"each\s+party\s+(?:shall|will|agrees\s+to)\s+indemnif",
            r"to\s+the\s+extent\s+(?:caused|arising|resulting)",
            r"either\s+party",
        ),
    ),
    Rule(
        id="unilateral_termination",
        title="One-sided termination right",
        category="Termination",
        severity="high",
        patterns=_c(
            r"(?:may|can|shall\s+have\s+the\s+right\s+to|reserves?\s+the\s+right\s+to)\s+terminate[^.]{0,120}?"
            r"(?:at\s+any\s+time|for\s+any\s+reason|for\s+convenience|without\s+(?:cause|reason|notice)|sole\s+discretion)",
            r"terminat\w+[^.]{0,80}?at\s+its\s+(?:sole|absolute)\s+discretion",
        ),
        explanation="One party can end the agreement whenever it likes while the other may be locked in.",
        recommendation="Make termination for convenience mutual with a reasonable written notice period (e.g. 30 days).",
        mitigators=_c(
            r"either\s+party",
            r"each\s+party",
            r"\bmutual(?:ly)?\b",
            r"(?:thirty|sixty|ninety|\d{2,3})\s*(?:\(\d+\)\s*)?(?:calendar\s+|business\s+)?days['’]?\s+(?:prior\s+)?written\s+notice",
        ),
    ),
    Rule(
        id="unilateral_modification",
        title="Terms or prices can be changed unilaterally",
        category="Amendments",
        severity="high",
        patterns=_c(
            r"(?:may|can|reserves?\s+the\s+right\s+to)\s+(?:modify|amend|change|update|revise|vary)[^.]{0,140}?"
            r"(?:at\s+any\s+time|from\s+time\s+to\s+time|(?:sole|absolute)\s+discretion|without\s+(?:prior\s+)?(?:written\s+)?notice)",
        ),
        explanation="The other party can rewrite the deal after you have signed, including prices and obligations.",
        recommendation="Require written agreement of both parties for changes, or at least 30 days' notice with a right to exit.",
        mitigators=_c(
            r"(?:written\s+)?(?:agreement|consent)\s+of\s+(?:both|the\s+other)",
            r"mutually\s+agreed",
            r"(?:thirty|sixty|ninety|\d{2,3})\s*(?:\(\d+\)\s*)?days['’]?\s+(?:prior\s+)?(?:written\s+)?notice",
        ),
    ),
    Rule(
        id="non_compete",
        title="Non-compete / restrictive covenant",
        category="Restrictions",
        severity="high",
        patterns=_c(
            r"non-?\s?compet",
            r"shall\s+not[^.]{0,60}?(?:compete|engage\s+in\s+(?:any\s+)?(?:competing|similar|competitive)\s+business)",
            r"restrictive\s+covenant",
        ),
        explanation="Limits who you can work with or which markets you can serve, sometimes long after the contract ends.",
        recommendation="Narrow the scope, geography and duration, or remove it. Enforceability varies a lot by jurisdiction.",
    ),
    Rule(
        id="non_solicit",
        title="Non-solicitation of staff or customers",
        category="Restrictions",
        severity="medium",
        patterns=_c(r"non-?\s?solicit", r"(?:shall\s+not|not\s+to|agrees\s+not\s+to)[^.]{0,120}?solicit"),
        explanation="Restricts hiring or approaching the other party's employees or customers.",
        recommendation="Limit to a short period (6-12 months), make it mutual, and exclude general job advertisements.",
    ),
    Rule(
        id="exclusivity",
        title="Exclusivity obligation",
        category="Restrictions",
        severity="medium",
        patterns=_c(
            r"exclusive(?:ly)?\s+(?:supplier|provider|vendor|dealer|distributor|basis)",
            r"shall\s+(?:not\s+)?(?:purchase|procure|obtain|source)[^.]{0,60}?(?:solely|exclusively|only)\s+from",
            r"sole\s+and\s+exclusive\s+(?:supplier|provider|vendor)",
        ),
        explanation="You may be unable to use alternative suppliers or customers, reducing your leverage.",
        recommendation="Remove exclusivity, or tie it to minimum commitments from the other side and a clear end date.",
    ),
    Rule(
        id="auto_renewal",
        title="Automatic renewal",
        category="Term",
        severity="medium",
        patterns=_c(
            r"automatic(?:ally)?\s+renew",
            r"auto-?\s?renew",
            r"\bevergreen\b",
            r"renew\w*\s+for\s+(?:successive|additional|consecutive)\s+[^.]{0,40}?(?:term|period|year)",
        ),
        explanation="The contract rolls over on its own and you may miss a narrow cancellation window.",
        recommendation="Add a reminder duty before renewal, a short opt-out window, and the right to cancel renewal terms with 30 days' notice.",
        mitigators=_c(r"notice\s+of\s+non-?renewal", r"unless\s+either\s+party\s+(?:gives|provides|notifies)", r"opt[\s-]?out"),
    ),
    Rule(
        id="ip_assignment",
        title="Broad intellectual-property assignment",
        category="Intellectual property",
        severity="medium",
        patterns=_c(
            r"(?:hereby\s+)?assigns?[^.]{0,80}?all\s+(?:of\s+its\s+)?(?:right,?\s+title,?\s+and\s+interest|rights?)\s+(?:in|to)",
            r"work(?:s)?\s+made\s+for\s+hire",
            r"all\s+(?:intellectual\s+property|deliverables)[^.]{0,80}?shall\s+(?:belong|vest|be\s+owned)",
        ),
        explanation="Ownership of what you create (or already own) may transfer to the other party.",
        recommendation="Limit the assignment to deliverables created specifically for this contract and keep your background IP.",
    ),
    Rule(
        id="broad_license",
        title="Perpetual / irrevocable licence",
        category="Intellectual property",
        severity="medium",
        patterns=_c(
            r"perpetual,?\s+(?:and\s+)?irrevocable[^.]{0,100}?licen[sc]",
            r"irrevocabl[ey][^.]{0,60}?licen[sc]e[^.]{0,80}?(?:any\s+purpose|all\s+purposes|worldwide)",
            r"licen[sc]e\s+to\s+use[^.]{0,80}?for\s+any\s+purpose",
        ),
        explanation="Rights you grant cannot be taken back and may be used for purposes you did not expect.",
        recommendation="Restrict the licence to what is needed to deliver the service, with a term and a termination right.",
    ),
    Rule(
        id="arbitration",
        title="Mandatory binding arbitration",
        category="Disputes",
        severity="medium",
        patterns=_c(
            r"binding\s+arbitration",
            r"(?:resolved|settled|determined|referred)\s+(?:finally\s+)?(?:by|to)\s+(?:binding\s+)?arbitration",
        ),
        explanation="Disputes go to a private arbitrator instead of court, with limited appeal rights and sometimes high fees.",
        recommendation="Check the seat, rules and cost split. Make sure the seat is reasonable for both sides.",
    ),
    Rule(
        id="rights_waiver",
        title="Waiver of legal rights (class action / jury trial)",
        category="Disputes",
        severity="medium",
        patterns=_c(
            r"waives?[^.]{0,80}?(?:class\s+action|jury\s+trial|right\s+to\s+(?:a\s+)?jury)",
            r"waives?\s+(?:any\s+and\s+all|all|any)\s+(?:rights?|claims?|remed(?:y|ies))",
            r"participate\s+in\s+(?:a\s+)?class\s+action",
        ),
        explanation="You give up rights you would normally have if something goes wrong.",
        recommendation="Strike the waiver or make it mutual and limited to specific, clearly stated rights.",
    ),
    Rule(
        id="perpetual_confidentiality",
        title="Confidentiality with no end date",
        category="Confidentiality",
        severity="medium",
        patterns=_c(
            r"confidential[^.]{0,200}?(?:in\s+perpetuity|perpetual(?:ly)?|indefinite(?:ly)?)",
            r"(?:in\s+perpetuity|indefinitely)[^.]{0,100}?confidential",
            # "These obligations continue indefinitely..." sits in a sentence after the word "confidential".
            r"(?:obligations?|duties|restrictions?)[^.]{0,80}?(?:continue|survive|remain|apply)[^.]{0,60}?"
            r"(?:indefinite(?:ly)?|in\s+perpetuity|perpetual(?:ly)?)",
        ),
        explanation="Secrecy duties that never expire are hard to manage and can become a compliance burden.",
        recommendation="Cap confidentiality at 2-5 years after termination, keeping trade secrets protected as long as they remain secret.",
        requires=re.compile(r"confidential", re.IGNORECASE),
    ),
    Rule(
        id="penalty_clauses",
        title="Penalties / early-termination fees",
        category="Payment",
        severity="medium",
        patterns=_c(
            r"liquidated\s+damages",
            r"\bpenalt(?:y|ies)\b(?!\s+of\s+perjury)",
            r"early\s+termination\s+(?:fee|charge|penalty|payment)",
        ),
        explanation="Pre-set charges may be out of proportion to any real loss.",
        recommendation="Ask for a genuine pre-estimate of loss, a lower cap, or removal of the fee if the other side is at fault.",
    ),
    Rule(
        id="payment_terms",
        title="Harsh payment terms",
        category="Payment",
        severity="medium",
        patterns=_c(
            r"non-?\s?refundable",
            r"(?:interest|late\s+(?:fee|charge|payment\s+(?:fee|charge)))[^.]{0,80}?\d+(?:\.\d+)?\s*%\s*(?:per|a|each|every)\s+month",
        ),
        explanation="Non-refundable fees or steep late-payment interest (a monthly rate compounds to a high annual rate).",
        recommendation="Negotiate refunds for undelivered services and a late-payment rate in line with statutory limits.",
    ),
    Rule(
        id="warranty_disclaimer",
        title="Warranties disclaimed (\"as is\")",
        category="Warranties",
        severity="medium",
        patterns=_c(
            r"[\"“”']?as[\s-]is[\"“”']?\s+(?:and\s+)?[\"“”']?(?:as[\s-]available|basis|condition|where[\s-]is)",
            r"disclaims?\s+(?:any\s+and\s+)?all\s+(?:express(?:ed)?\s+(?:or|and)\s+implied\s+)?warrant",
            r"no\s+warrant(?:y|ies)\s+(?:of\s+any\s+kind|whatsoever)",
        ),
        explanation="You get no promise that the product or service works or is fit for your purpose.",
        recommendation="Ask for baseline warranties (conformance to specification, workmanlike performance) and a remedy if they fail.",
    ),
    Rule(
        id="assignment_without_consent",
        title="Assignment without consent",
        category="Assignment",
        severity="medium",
        patterns=_c(
            r"(?:may|shall\s+be\s+entitled\s+to|is\s+entitled\s+to|has\s+the\s+right\s+to)\s+(?:freely\s+)?assign[^.]{0,120}?"
            r"without\s+(?:the\s+)?(?:[A-Za-z'’]+\s+){0,2}?(?:prior\s+)?(?:written\s+)?consent",
            r"freely\s+assign",
        ),
        explanation="Your counterparty could pass the contract to a company you did not choose.",
        recommendation="Require written consent for assignment by either party, with an exception for mergers if needed.",
        mitigators=_c(r"either\s+party", r"each\s+party", r"\bmutual(?:ly)?\b"),
    ),
    Rule(
        id="data_sharing",
        title="Personal data shared with third parties",
        category="Data & privacy",
        severity="medium",
        patterns=_c(
            r"(?:sell|share|disclose|transfer)[^.]{0,80}?(?:personal\s+(?:data|information)|user\s+data|customer\s+data)"
            r"[^.]{0,80}?(?:third[\s-]part|affiliates|partners)",
            r"(?:personal|customer)\s+(?:data|information)[^.]{0,80}?(?:sold|shared|disclosed)[^.]{0,40}?third[\s-]part",
        ),
        explanation="Customer or personal data may be passed on, which can create privacy-law exposure for you.",
        recommendation="Limit sharing to what is needed to deliver the service, require consent, and add data-protection terms.",
        mitigators=_c(
            r"with\s+(?:your|the\s+(?:customer|user|client)['’]?s?)\s+(?:prior\s+)?(?:written\s+)?consent",
            r"gdpr|data\s+protection\s+(?:law|act)|dpdp",
        ),
    ),
    Rule(
        id="exclusive_jurisdiction",
        title="Exclusive court jurisdiction",
        category="Disputes",
        severity="low",
        patterns=_c(r"exclusive\s+(?:jurisdiction|venue)"),
        explanation="You may have to litigate in a distant or inconvenient court.",
        recommendation="Check that the chosen courts are practical for you, or ask for the defendant's home courts.",
    ),
    Rule(
        id="broad_discretion",
        title="Wide discretion language",
        category="Vagueness",
        severity="low",
        patterns=_c(r"sole\s+(?:and\s+absolute\s+)?discretion", r"absolute\s+discretion", r"as\s+(?:it|we|the\s+company)\s+(?:sees|deems)\s+fit"),
        explanation="Decisions are left entirely to one party with no objective standard.",
        recommendation="Replace with 'reasonable discretion' or add objective criteria.",
        skip_if_stronger=True,
    ),
)


MISSING_CHECKS: Tuple[MissingCheck, ...] = (
    MissingCheck(
        id="missing_limitation_of_liability",
        title="No limitation-of-liability clause found",
        severity="medium",
        pattern=re.compile(
            r"limitation\s+of\s+liabilit"
            r"|(?:liabilit\w*|damages)[^.]{0,120}?(?:shall\s+not\s+exceed|(?<!un)limited\s+to|capped)"
            r"|consequential|indirect\s+damages",
            re.IGNORECASE | re.DOTALL,
        ),
        explanation="Without a cap or an exclusion of indirect losses, your exposure under the contract is open-ended.",
        recommendation="Add a mutual cap on liability and exclude indirect and consequential damages.",
    ),
    MissingCheck(
        id="missing_governing_law",
        title="No governing-law clause found",
        severity="medium",
        pattern=re.compile(r"governed\s+by|governing\s+law|laws\s+of", re.IGNORECASE),
        explanation="It is unclear which country's or state's law applies if there is a dispute.",
        recommendation="State the governing law explicitly.",
    ),
    MissingCheck(
        id="missing_termination",
        title="No termination clause found",
        severity="medium",
        pattern=re.compile(r"terminat", re.IGNORECASE),
        explanation="The contract does not say how either party can exit.",
        recommendation="Add termination rights for breach and for convenience, with notice periods.",
    ),
    MissingCheck(
        id="missing_dispute_resolution",
        title="No dispute-resolution clause found",
        severity="low",
        pattern=re.compile(r"arbitrat|mediat|jurisdiction|\bcourts?\b|\bdispute", re.IGNORECASE),
        explanation="There is no agreed process or forum for resolving disagreements.",
        recommendation="Add an escalation path (negotiation, mediation) and a forum for disputes.",
    ),
    MissingCheck(
        id="missing_force_majeure",
        title="No force-majeure clause found",
        severity="low",
        pattern=re.compile(
            r"force\s+majeure|acts?\s+of\s+god|beyond\s+(?:its|their|the|either\s+party['’]s)\s+reasonable\s+control",
            re.IGNORECASE,
        ),
        explanation="Neither side is protected if events outside their control prevent performance.",
        recommendation="Add a force-majeure clause covering natural disasters, government action and similar events.",
    ),
    MissingCheck(
        id="missing_confidentiality",
        title="No confidentiality clause found",
        severity="low",
        pattern=re.compile(r"confidential", re.IGNORECASE),
        explanation="Information shared between the parties is not contractually protected.",
        recommendation="Add mutual confidentiality obligations with a defined term.",
    ),
)
