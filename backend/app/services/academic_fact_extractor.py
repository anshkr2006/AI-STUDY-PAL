"""Structured Academic Fact Extractor for Offline Question Generation V2 (Phase 8I.3A).

Extracts grounded, verifiable academic facts with clean Subject-Predicate-Object
structure, proper article boundaries, unambiguous cause-effect direction,
and semantic category classification. Never invents facts.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
from typing import Sequence

from app.services.evidence_selector import (
    is_usable_answer_sentence,
    select_explanatory_evidence,
)

_PRONOUN_START_RE = re.compile(r"^(?:it|this|that|they|these|those|he|she)\b", re.IGNORECASE)
_DANGLING_END_RE = re.compile(r"\b(?:it|this|that|they|the|a|an|is|are|was|were|to|of|for|with|and|or)\s*\.?$", re.IGNORECASE)


def clean_extracted_concept(raw: str) -> str:
    """Strip leading articles ONLY as standalone whole words, preserving words like Agile/Atomicity."""
    s = re.sub(r"\s+", " ", (raw or "")).strip(" :.,;-")
    # Match standalone article followed by whitespace (case-insensitive)
    s = re.sub(r"^(?:a|an|the)\s+", "", s, flags=re.IGNORECASE).strip()
    return s


def infer_semantic_category(text: str, section_heading: str | None = None) -> str:
    """Assign a coarse semantic category for compatible distractor selection (word-boundary safe)."""
    combined = f"{section_heading or ''} {text}".lower()
    if re.search(r"\b(?:fcfs|sjf|round robin|scheduling|priority scheduling)\b", combined):
        return "scheduling_algorithm"
    if re.search(r"\b(?:atomicity|consistency|isolation|durability|acid)\b", combined):
        return "acid_property"
    if re.search(r"\b(?:1nf|2nf|3nf|bcnf|normal form|normalization)\b", combined):
        return "normal_form"
    if re.search(r"\b(?:avl|hash table|binary search tree|stack|queue|linked list|heap|merge sort|quick sort)\b", combined):
        return "data_structure_or_algo"
    if re.search(r"\b(?:tcp|udp|arp|http|ipv4|subnet|handshake|protocol)\b", combined):
        return "network_protocol"
    if re.search(r"\b(?:sram|dram|paging|segmentation|virtual memory|tlb|thrashing|mutex|semaphore|deadlock|banker)\b", combined):
        return "os_memory_sync"
    if re.search(r"\b(?:agile|waterfall|unit testing|integration testing|regression testing)\b", combined):
        return "software_engineering"
    if re.search(r"\b(?:newton|ohm|kirchhoff|thermodynamics|interference|wave)\b", combined):
        return "physics_circuits"
    if re.search(r"\b(?:elasticity|marginal|profit|demand)\b", combined):
        return "economics"
    if re.search(r"\b(?:eigenvalue|matrix|bayes|laplace|ode|master theorem)\b", combined):
        return "mathematics"
    return "general_concept"


@dataclass
class AcademicFact:
    """Structured representation of a single verifiable academic fact from notes."""

    fact_id: str
    base_fact_id: str
    topic_name: str
    concept: str
    fact_kind: str  # definition | comparison | cause_effect | condition | formula | property
    semantic_category: str = "general_concept"
    predicate_verb: str = ""
    definition: str = ""
    related_entities: tuple[str, ...] = ()
    properties: tuple[str, ...] = ()
    relationships: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    cause: str = ""
    consequence: str = ""
    formula: str = ""
    variables: tuple[str, ...] = ()
    numerical_values: tuple[str, ...] = ()
    units: tuple[str, ...] = ()
    document_title: str = "Notes"
    page_number: int = 1
    page_end: int = 1
    source_pages: tuple[int, ...] = (1,)
    section_heading: str | None = None
    supporting_evidence: str = ""


# Standalone article with mandatory whitespace boundary; case-sensitive concept start or acronym
_DEF_COPULA_RE = re.compile(
    r"^(?:(?:A|An|The)\s+)?([A-Z][A-Za-z0-9\-\(\)\/\s]{1,48}?)\s+"
    r"(is\s+(?:a|an|the)|refers\s+to|stands\s+for|means|represents)\s+(.+)$"
)
_DEF_ACTION_RE = re.compile(
    r"^(?:(?:A|An|The)\s+)?([A-Z][A-Za-z0-9\-\(\)\/\s]{1,48}?)\s+"
    r"(enforces?|guarantees?|ensures?|eliminates?|removes?|divides?|maps?|converts?|assigns?|selects?|schedules?|computes?|maintains?|separates?|measures?|maximizes?)\s+(.+)$"
)

_COMPARE_RE = re.compile(
    r"^(.+?)\s*,?\s*(?:whereas|while|unlike|compared\s+to)\s+(.+)$",
    re.IGNORECASE,
)

_BECAUSE_FRONT_RE = re.compile(r"^Because\s+(.+?),\s+(.+)$", re.IGNORECASE)
_BECAUSE_MID_RE = re.compile(r"^(.+?)\s+(?:because|since)\s+(.+)$", re.IGNORECASE)
_WHEN_RE = re.compile(r"^When\s+(.+?),\s+(.+)$", re.IGNORECASE)
_CAUSE_VERB_RE = re.compile(
    r"^(.+?)\s+(causes?|leads\s+to|results\s+in|prevents?|eliminates?|reduces?|ensures?|guarantees?|enables?)\s+(.+)$",
    re.IGNORECASE,
)

_CONDITION_LIST_RE = re.compile(
    r"^(.+?)\s+(?:requires?|needs?|maintains?|consists\s+of|has)\s+(?:four|three|two|\d+|the\s+following)?\s*(?:simultaneous\s+)?(?:conditions?|properties|phases?|steps?|components?|matrices)\s*:\s*(.+)$",
    re.IGNORECASE,
)

_FORMULA_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9_{}\(\)\[\]\s\*\+\-\/\^']{0,35}\s*=\s*[A-Za-z0-9_{}\(\)\[\]\s\*\+\-\/\^'\.%]{2,60})"
)

_UNIT_RE = re.compile(
    r"\b(?:ms|us|ns|s|Hz|kHz|MHz|GHz|V|A|mA|Ohm|Ohms|N|kg|J|W|KB|MB|GB|bits?|bytes?)\b",
    re.IGNORECASE,
)


def _make_fact_id(topic: str, kind: str, sentence: str) -> str:
    raw = f"{topic.lower()}|{kind}|{' '.join(sentence.lower().split())}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _make_base_id(sentence: str) -> str:
    return hashlib.sha256(" ".join(sentence.lower().split()).encode("utf-8")).hexdigest()[:16]


def _split_evidence_sentences(text: str) -> list[str]:
    from app.services.nlp_service import _split_sentences_safe

    out: list[str] = []
    for s in _split_sentences_safe(text or ""):
        clean = re.sub(r"\s+", " ", s).strip()
        if is_usable_answer_sentence(clean):
            out.append(clean)
    return out


def _resolve_leading_pronoun(clause: str, subject: str | None) -> str:
    c = clause.strip()
    if subject and _PRONOUN_START_RE.match(c):
        return _PRONOUN_START_RE.sub(subject, c, count=1)
    return c


def _is_valid_clause(clause: str) -> bool:
    c = clause.strip().rstrip(".")
    if len(c.split()) < 3 or len(c) < 14:
        return False
    if _PRONOUN_START_RE.match(c) or _DANGLING_END_RE.search(c):
        return False
    return True


def extract_facts_from_pages(
    topic_name: str,
    document_pages: Sequence[dict[str, object]],
    *,
    max_evidence: int = 8,
) -> tuple[list[AcademicFact], list[str]]:
    """Extract structured AcademicFact items from topic-relevant direct explanatory evidence."""
    evidence_list = select_explanatory_evidence(
        topic_name=topic_name,
        document_pages=document_pages,
        max_results=max_evidence,
        max_sentences=8,
        min_relevance=0.14,
    )
    if not evidence_list:
        return [], []

    facts: list[AcademicFact] = []
    seen_ids: set[str] = set()
    domain_terms: list[str] = []
    seen_terms: set[str] = set()

    def add_fact(f: AcademicFact) -> None:
        if f.fact_id not in seen_ids:
            seen_ids.add(f.fact_id)
            facts.append(f)

    for ev in evidence_list:
        if ev.get("evidence_role") == "supporting_comparative":
            continue
        excerpt = str(ev.get("excerpt") or "")
        doc_title = str(ev.get("document_title") or "Notes")
        page_num = int(ev.get("page_number") or 1)
        page_end = int(ev.get("page_end") or page_num)
        src_pages = tuple(int(x) for x in (ev.get("source_pages") or [page_num]))
        sec_heading = ev.get("section_heading")
        sem_cat = infer_semantic_category(excerpt, sec_heading)

        for tok in re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{2,}\b", excerpt):
            if tok.lower() not in seen_terms:
                seen_terms.add(tok.lower())
                domain_terms.append(tok)

        sentences = _split_evidence_sentences(excerpt)
        for sent in sentences:
            base_id = _make_base_id(sent)
            units = tuple(dict.fromkeys(_UNIT_RE.findall(sent)))
            nums = tuple(dict.fromkeys(re.findall(r"\b\d+(?:\.\d+)?\b", sent)))
            f_match = _FORMULA_RE.search(sent)
            formula_str = f_match.group(1).strip(" .;,") if f_match else ""

            # 1. Condition / multi-item list fact
            cond_m = _CONDITION_LIST_RE.match(sent)
            if cond_m:
                subj = clean_extracted_concept(cond_m.group(1))
                # Trim trailing "state that X" wrapper if present
                subj = re.sub(r"^.+?\bstate\s+that\s+", "", subj, flags=re.IGNORECASE).strip()
                items_raw = re.split(r",\s*(?:and\s+)?|\band\b", cond_m.group(2).rstrip("."))
                items = tuple(i.strip(" .;") for i in items_raw if len(i.strip(" .;")) >= 3)
                if len(items) >= 2 and subj:
                    add_fact(
                        AcademicFact(
                            fact_id=_make_fact_id(topic_name, "condition", sent),
                            base_fact_id=base_id,
                            topic_name=topic_name,
                            concept=subj,
                            fact_kind="condition",
                            semantic_category=sem_cat,
                            conditions=items,
                            properties=items,
                            document_title=doc_title,
                            page_number=page_num,
                            page_end=page_end,
                            source_pages=src_pages,
                            section_heading=sec_heading,
                            supporting_evidence=sent,
                        )
                    )

            # 2. Comparison fact ("X ..., whereas Y ...")
            cmp_m = _COMPARE_RE.match(sent)
            if cmp_m:
                left = cmp_m.group(1).strip()
                right = cmp_m.group(2).strip().rstrip(".")
                l_ent = clean_extracted_concept(" ".join(left.split()[:2])) if left else topic_name
                r_ent = clean_extracted_concept(" ".join(right.split()[:2])) if right else ""
                if len(l_ent) < 2 or l_ent.lower() in ("a", "an", "the"):
                    l_ent = topic_name
                if len(r_ent) < 2 or r_ent.lower() in ("a", "an", "the"):
                    r_ent = ""
                add_fact(
                    AcademicFact(
                        fact_id=_make_fact_id(topic_name, "comparison", sent),
                        base_fact_id=base_id,
                        topic_name=topic_name,
                        concept=f"{l_ent} vs {r_ent}".strip() if r_ent else l_ent,
                        fact_kind="comparison",
                        semantic_category=sem_cat,
                        related_entities=(l_ent, r_ent),
                        relationships=(left, right),
                        document_title=doc_title,
                        page_number=page_num,
                        page_end=page_end,
                        source_pages=src_pages,
                        section_heading=sec_heading,
                        supporting_evidence=sent,
                    )
                )

            # 3. Formula fact
            if formula_str and len(formula_str) >= 7:
                vars_found = tuple(dict.fromkeys(re.findall(r"\b[A-Za-z][A-Za-z0-9_]{0,6}\b", formula_str)))
                add_fact(
                    AcademicFact(
                        fact_id=_make_fact_id(topic_name, "formula", sent),
                        base_fact_id=base_id,
                        topic_name=topic_name,
                        concept=str(sec_heading or topic_name),
                        fact_kind="formula",
                        semantic_category=sem_cat,
                        formula=formula_str,
                        variables=vars_found,
                        numerical_values=nums,
                        units=units,
                        document_title=doc_title,
                        page_number=page_num,
                        page_end=page_end,
                        source_pages=src_pages,
                        section_heading=sec_heading,
                        supporting_evidence=sent,
                    )
                )

            # 4. Cause & effect fact (handle leading "Because X, Y" BEFORE mid-sentence verbs!)
            cause_str = ""
            conseq_str = ""
            if (m_bf := _BECAUSE_FRONT_RE.match(sent)):
                cause_str = m_bf.group(1).strip()
                antecedent = cause_str.split()[0] if cause_str and cause_str[0].isupper() else (sec_heading or topic_name)
                conseq_str = _resolve_leading_pronoun(m_bf.group(2).strip().rstrip("."), antecedent)
            elif (m_bm := _BECAUSE_MID_RE.match(sent)):
                conseq_str = m_bm.group(1).strip()
                cause_str = m_bm.group(2).strip().rstrip(".")
            elif (m_wh := _WHEN_RE.match(sent)):
                cause_str = m_wh.group(1).strip()
                conseq_str = _resolve_leading_pronoun(m_wh.group(2).strip().rstrip("."), sec_heading or topic_name)
            elif (m_cv := _CAUSE_VERB_RE.match(sent)):
                subj_part = clean_extracted_concept(m_cv.group(1))
                verb_part = m_cv.group(2).strip().lower()
                obj_part = m_cv.group(3).strip().rstrip(".")
                if subj_part and obj_part:
                    cause_str = subj_part
                    conseq_str = f"{subj_part} {verb_part} {obj_part}"

            if cause_str and conseq_str and _is_valid_clause(cause_str) and _is_valid_clause(conseq_str):
                add_fact(
                    AcademicFact(
                        fact_id=_make_fact_id(topic_name, "cause_effect", sent),
                        base_fact_id=base_id,
                        topic_name=topic_name,
                        concept=str(sec_heading or topic_name),
                        fact_kind="cause_effect",
                        semantic_category=sem_cat,
                        cause=cause_str,
                        consequence=conseq_str,
                        document_title=doc_title,
                        page_number=page_num,
                        page_end=page_end,
                        source_pages=src_pages,
                        section_heading=sec_heading,
                        supporting_evidence=sent,
                    )
                )

            # 5. Definition / Action-predicate fact (with strict word-boundary article stripping!)
            matched_def = False
            for d_pat in (_DEF_COPULA_RE, _DEF_ACTION_RE):
                dm = d_pat.match(sent)
                if dm:
                    concept = clean_extracted_concept(dm.group(1))
                    verb = re.sub(r"\s+", " ", dm.group(2).strip())
                    defn = dm.group(3).strip().rstrip(".")
                    if (
                        2 <= len(concept) <= 50
                        and not _PRONOUN_START_RE.match(concept)
                        and len(defn) >= 15
                        and not _DANGLING_END_RE.search(defn)
                    ):
                        add_fact(
                            AcademicFact(
                                fact_id=_make_fact_id(topic_name, "definition", sent),
                                base_fact_id=base_id,
                                topic_name=topic_name,
                                concept=concept,
                                fact_kind="definition",
                                semantic_category=infer_semantic_category(sent, sec_heading),
                                predicate_verb=verb,
                                definition=defn,
                                numerical_values=nums,
                                units=units,
                                document_title=doc_title,
                                page_number=page_num,
                                page_end=page_end,
                                source_pages=src_pages,
                                section_heading=sec_heading,
                                supporting_evidence=sent,
                            )
                        )
                        matched_def = True
                        break
            if not matched_def:
                add_fact(
                    AcademicFact(
                        fact_id=_make_fact_id(topic_name, "property", sent),
                        base_fact_id=base_id,
                        topic_name=topic_name,
                        concept=str(sec_heading or topic_name),
                        fact_kind="property",
                        semantic_category=sem_cat,
                        properties=(sent,),
                        numerical_values=nums,
                        units=units,
                        document_title=doc_title,
                        page_number=page_num,
                        page_end=page_end,
                        source_pages=src_pages,
                        section_heading=sec_heading,
                        supporting_evidence=sent,
                    )
                )

    return facts, domain_terms
