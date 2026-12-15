"""Claim-level citation verifier mitigating unsupported hallucinations (OWASP LLM09)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from anchor.core.config import VerifyConfig
from anchor.core.models import ChunkRecord, Citation

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_CITATION_REF_RE = re.compile(r"\[Document\s+(\d+)\]")
_CONTENT_WORD_RE = re.compile(r"[^\W_]+")
_NUMBER_RE = re.compile(r"(?<!\w)[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*(?:%|percent\b))?", re.I)
_UNIT_RE = re.compile(r"\s*(seconds?|minutes?|hours?|days?|weeks?|months?|years?|bytes?|[kmgt]i?b)\b", re.I)
_EVIDENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|[;\n]+")
_DENIAL = re.compile(r"\b(?:cannot|can['’]t|can not)\b")
_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "are",
    "was",
    "were",
    "have",
    "has",
    "had",
    "into",
    "your",
    "document",
    "based",
    "anchor",
    "uses",
    "using",
}


@dataclass
class VerificationResult:
    """Verification status and warnings for a generated answer."""

    verified: bool = True
    warnings: list[str] = field(default_factory=list)
    abstained: bool = False
    final_answer: str = ""


class ClaimCitationVerifier:
    """Checks factual sentences against their cited [Document N] evidence chunks."""

    def __init__(self, config: VerifyConfig | None = None) -> None:
        self.config = config or VerifyConfig()

    @staticmethod
    def _content_terms(text: str) -> set[str]:
        return {t for t in _CONTENT_WORD_RE.findall(text.lower()) if (len(t) >= 3 or not t.isascii() or t.isdigit()) and t not in _STOPWORDS}

    @staticmethod
    def _numbers(text: str) -> set[str]:
        return {
            re.sub(r"\s*(?:percent|%)$", "%", value.lower()).replace(",", "")
            for value in _NUMBER_RE.findall(text)
        }

    @staticmethod
    def _quantities(text: str) -> set[str]:
        quantities = set()
        for number in _NUMBER_RE.finditer(text):
            unit = _UNIT_RE.match(text, number.end())
            if unit:
                quantities.add(number[0].replace(",", "") + " " + unit[1].lower().removesuffix("s"))
        return quantities

    def _conflicting_detail(self, claim: str, sources: list[str]) -> bool:
        """Detect explicit quantity and can/cannot conflicts in short source statements."""
        claim = claim.casefold().strip(" .!?-\t")
        modal = re.search(r"\bcan\b", claim) or _DENIAL.search(claim)
        quantities = self._quantities(claim)
        if not modal and not quantities:
            return False
        statements = [s.strip(" .!?-\t") for source in sources for s in _EVIDENCE_SPLIT.split(source) if s.strip()]
        if claim in statements:
            return False
        if modal:
            positive = _DENIAL.sub("can", claim)
            if any(_DENIAL.sub("can", s) == positive and bool(_DENIAL.search(s)) != bool(_DENIAL.search(claim))
                   for s in statements):
                return True
        if not quantities:
            return False
        available = [(s, self._quantities(s)) for s in statements]
        if quantities - {q for _, values in available for q in values}:
            return True
        # For one quantity, resolve competing subjects by the words around the value.
        if len(quantities) == 1:
            subject = self._content_terms(_NUMBER_RE.sub("", claim))
            scored = [(len(subject & self._content_terms(_NUMBER_RE.sub("", s))), values)
                      for s, values in available if values]
            best = max(score for score, _ in scored)
            return not any(score == best and quantities <= values for score, values in scored)
        return False

    def verify(
        self,
        answer: str,
        chunks: list[ChunkRecord],
        citations: list[Citation],
        *, evidence: dict[str, str] | None = None,
    ) -> VerificationResult:
        if not answer.strip():
            # An empty generation (safety block, token budget exhausted) is never "verified".
            return VerificationResult(verified=False, warnings=["empty_answer"], final_answer=answer)
        if self.config.mode == "off":
            return VerificationResult(verified=True, final_answer=answer)

        # Build lookup from Document N -> combined supporting text (chunk + excerpt)
        ref_texts: dict[str, str] = {}
        chunk_by_id = {c.chunk_id: c for c in chunks}
        for cit in citations:
            chunk = chunk_by_id.get(cit.chunk_id)
            text = evidence.get(cit.ref_id, "") if evidence is not None else (chunk.searchable_text if chunk else cit.excerpt)
            ref_texts[cit.ref_id] = text.lower()

        all_context_terms = self._content_terms(" ".join(ref_texts.values()))
        warnings: list[str] = []

        # Providers commonly put citations just after the sentence-ending punctuation.
        annotated = re.sub(r"([.!?])[ \t]+((?:\[Document\s+\d+\][ \t]*)+)",
                           lambda m: " " + m[2].rstrip() + m[1] + " ", answer)
        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(annotated.strip()) if s.strip()]
        for sent in sentences:
            lower = sent.lower()
            if lower == "based on the retrieved documents (extractive grounded fallback):":
                continue
            refs = [f"Document {num}" for num in _CITATION_REF_RE.findall(sent)]
            claim = _CITATION_REF_RE.sub("", sent)
            if any(ref not in ref_texts for ref in refs):
                warnings.append(f"Citation references missing source: {sent[:80]}")
                continue
            sent_terms = self._content_terms(claim)
            if not sent_terms:
                continue

            if not refs and citations:
                overlap_all = len(sent_terms & all_context_terms) / len(sent_terms)
                if self._numbers(re.sub(r"^\d+[.)]\s+", "", claim)):
                    warnings.append(f"Numeric claim needs a citation: {sent[:80]}")
                elif overlap_all < 0.35:
                    warnings.append(f"Uncited or weakly supported claim: {sent[:80]}")
                continue

            cited_corpus = " ".join(ref_texts.get(r, "") for r in refs)
            if not cited_corpus:
                warnings.append(f"Citation references missing source: {sent[:80]}")
                continue
            cited_terms = self._content_terms(cited_corpus)
            if self._numbers(re.sub(r"^\d+[.)]\s+", "", claim)) - self._numbers(cited_corpus):
                warnings.append(f"Numeric claim absent from cited evidence: {sent[:80]}")
                continue
            if self._conflicting_detail(claim, [ref_texts[r] for r in refs]):
                warnings.append(f"Claim conflicts with cited details: {sent[:80]}")
                continue
            overlap = len(sent_terms & cited_terms) / len(sent_terms)
            if overlap < 0.30:
                warnings.append(f"Low grounding overlap ({overlap:.2f}) for claim: {sent[:80]}")

        verified = len(warnings) == 0
        if not verified and self.config.mode == "strict" and self.config.on_unsupported in {"abstain", "regenerate"}:
            return VerificationResult(
                verified=False,
                warnings=warnings,
                abstained=True,
                final_answer=(
                    "Insufficient verified context to answer confidently without unsupported claims."
                ),
            )
        return VerificationResult(verified=verified, warnings=warnings, abstained=False, final_answer=answer)
