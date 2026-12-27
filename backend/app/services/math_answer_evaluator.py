"""Safe Deterministic Mathematical Answer Evaluator (Phase 8I.4).

Evaluates numerical, fractional, percentage, scientific-notation, unit-aware,
unordered eigenvalue-set, and basic algebraic/formula equivalence answers
without using eval() or exec() on student-controlled text.
"""

from __future__ import annotations

from fractions import Fraction
import math
import re
from typing import Any

_MATH_CUE_RE = re.compile(
    r"(?:=|\bdet\s*\(|\blambda\b|λ|\beigenvalue|\bO\s*\(|\bTheta\s*\(|"
    r"\bcalculate\b|\bcompute\b|\bfind\b|\bsolve\b|\bhow many\b|\busable host)",
    re.IGNORECASE,
)

_NUM_TOKEN_RE = re.compile(
    r"(?<![A-Za-z_])([+-]?\d+(?:\.\d+)?(?:/\d+)?(?:[eE][+-]?\d+)?)\s*(%|ms|us|ns|s|mV|V|mA|A|kOhm|Ohm|Ohms|N|kg|J|W|KB|MB|GB|bits?|bytes?|units?)?",
    re.IGNORECASE,
)

_UNIT_SCALE: dict[str, tuple[str, Fraction]] = {
    "ms": ("s", Fraction(1, 1000)),
    "us": ("s", Fraction(1, 1_000_000)),
    "ns": ("s", Fraction(1, 1_000_000_000)),
    "s": ("s", Fraction(1, 1)),
    "mv": ("v", Fraction(1, 1000)),
    "v": ("v", Fraction(1, 1)),
    "ma": ("a", Fraction(1, 1000)),
    "a": ("a", Fraction(1, 1)),
    "kohm": ("ohm", Fraction(1000, 1)),
    "ohm": ("ohm", Fraction(1, 1)),
    "ohms": ("ohm", Fraction(1, 1)),
    "n": ("n", Fraction(1, 1)),
    "kg": ("kg", Fraction(1, 1)),
    "j": ("j", Fraction(1, 1)),
    "w": ("w", Fraction(1, 1)),
    "kb": ("b", Fraction(1024, 1)),
    "mb": ("b", Fraction(1024 * 1024, 1)),
    "gb": ("b", Fraction(1024 * 1024 * 1024, 1)),
    "byte": ("b", Fraction(1, 1)),
    "bytes": ("b", Fraction(1, 1)),
    "bit": ("bit", Fraction(1, 1)),
    "bits": ("bit", Fraction(1, 1)),
    "unit": ("unit", Fraction(1, 1)),
    "units": ("unit", Fraction(1, 1)),
    "%": ("%", Fraction(1, 1)),
}


def has_math_content(text: str) -> bool:
    """Return True if text contains genuine mathematical/symbolic notation."""
    s = (text or "").strip()
    if not s:
        return False
    return bool(
        re.search(r"[A-Za-z0-9_\)\]]\s*=\s*[A-Za-z0-9_\(\[\+\-\*/\^]", s)
        or re.search(r"\b(?:det|lim|sum|int|O|Theta|Omega)\s*\(", s)
        or re.search(r"(?:\blambda(?:_\d+)?\b|λ|>=|<=|->)", s, re.IGNORECASE)
    )


def _parse_fraction(raw: str) -> Fraction | None:
    s = raw.strip()
    try:
        if "/" in s:
            num_s, den_s = s.split("/", 1)
            den = Fraction(den_s)
            if den == 0:
                return None
            return Fraction(num_s) / den
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        return None


def _extract_scaled_numbers(text: str, *, skip_subscripts: bool = True) -> list[tuple[Fraction, str | None]]:
    """Extract (normalized_value, canonical_unit) pairs safely."""
    cleaned = text or ""
    if skip_subscripts:
        # Remove index labels like lambda_1, lambda_2, P1, P2, P3, /26 CIDR prefix
        cleaned = re.sub(r"_[0-9]+", "", cleaned)
        cleaned = re.sub(r"\b[PQR]\d+\b", "", cleaned)
        # Strip CIDR prefixes like " /26" without stripping fractions like "1/2"
        cleaned = re.sub(r"(?<!\d)/\d{1,2}\b", "", cleaned)

    out: list[tuple[Fraction, str | None]] = []
    for m in _NUM_TOKEN_RE.finditer(cleaned):
        val = _parse_fraction(m.group(1))
        if val is None:
            continue
        raw_unit = (m.group(2) or "").strip().lower()
        if raw_unit and raw_unit in _UNIT_SCALE:
            dim, scale = _UNIT_SCALE[raw_unit]
            if dim == "%":
                out.append((val / 100, "%"))
            else:
                out.append((val * scale, dim))
        else:
            out.append((val, None))
    return out


def _normalize_formula_expr(expr: str) -> str:
    s = (expr or "").lower().strip()
    s = s.replace("λ", "lambda").replace("×", "*").replace("·", "*")
    s = re.sub(r"\s+", "", s)
    return s


def _numbers_match(a: Fraction, b: Fraction, rel_tol: float = 0.01) -> bool:
    if a == b:
        return True
    fa, fb = float(a), float(b)
    return math.isclose(fa, fb, rel_tol=rel_tol, abs_tol=1e-6)


def evaluate_math_answer(
    student_answer: str,
    reference_answer: str,
    question_text: str | None = None,
) -> dict[str, Any] | None:
    """Evaluate a mathematical/numerical answer deterministically when pattern is supported.

    Returns a grading dict or None if the answer is non-mathematical or unsupported.
    """
    stu = (student_answer or "").strip()
    ref = (reference_answer or "").strip()
    q_txt = (question_text or "").strip()

    if not stu or not (_MATH_CUE_RE.search(q_txt) or _MATH_CUE_RE.search(ref)):
        return None
    if not (has_math_content(stu) or re.search(r"\d", stu)):
        return None

    q_ref_low = f"{q_txt} {ref}".lower()

    # 1. Eigenvalue / root set / characteristic equation (unordered numeric set)
    if "eigenvalue" in q_ref_low or "det(" in q_ref_low or "roots" in q_ref_low or "solutions" in q_ref_low:
        # Extract values after "eigenvalues/roots/solutions are/is/=" or from "x = a and x = b"
        ref_tail = re.split(r"(?:eigenvalues?|roots?|solutions?)\s+(?:are|is|=)\s*", ref, flags=re.IGNORECASE)[-1]
        ref_nums = [v for v, _ in _extract_scaled_numbers(ref_tail) if v != 0 or "0" in ref_tail]
        if not ref_nums:
            return None
        # For student, strip "det(...) = 0" before extracting eigenvalue roots
        stu_clean = re.sub(r"det\s*\([^)]*\)\s*=\s*0", "", stu, flags=re.IGNORECASE)
        stu_nums = [v for v, _ in _extract_scaled_numbers(stu_clean)]
        if not stu_nums:
            return None
        ref_set = set(ref_nums)
        stu_set = set(stu_nums)
        matched = sum(1 for rv in ref_set if any(_numbers_match(rv, sv) for sv in stu_set))
        extra_wrong = sum(1 for sv in stu_set if not any(_numbers_match(rv, sv) for rv in ref_set))
        if matched == len(ref_set) and extra_wrong == 0:
            score_10 = 10.0
            clarity = "Strong"
            fb = f"Estimated score (10.0/10 · Strong): All eigenvalues ({', '.join(str(x) for x in sorted(ref_set))}) verified accurately."
        elif matched > 0:
            ratio = max(0.0, (matched - 0.15 * extra_wrong) / len(ref_set))
            score_10 = round(ratio * 10.0, 1)
            clarity = "Developing" if score_10 >= 5.0 else "Needs Review"
            fb = f"Estimated score ({score_10}/10 · {clarity}): Matched {matched} of {len(ref_set)} eigenvalues."
        else:
            score_10 = 0.0
            clarity = "Needs Review"
            fb = "Estimated score (0.0/10 · Needs Review): Computed eigenvalues do not match the reference."
        return {
            "score": score_10,
            "clarity_label": clarity,
            "math_evaluated": True,
            "math_family": "eigenvalues",
            "covered_concepts": [str(x) for x in sorted(ref_set & stu_set)],
            "missing_concepts": [str(x) for x in sorted(ref_set - stu_set)],
            "feedback": fb,
        }

    # 2. Pure formula equivalence (when question asks for a formula without numeric substitution)
    if re.search(r"\b(?:formula|equation|law|express)\b", q_txt, re.IGNORECASE) and "=" in ref and not re.search(r"\d", q_txt):
        ref_eq = re.search(r"([A-Za-z0-9_{}\(\)\*\+\-\/\^ ]+=[A-Za-z0-9_{}\(\)\*\+\-\/\^ ]+)", ref)
        stu_eq = re.search(r"([A-Za-z0-9_{}\(\)\*\+\-\/\^ ]+=[A-Za-z0-9_{}\(\)\*\+\-\/\^ ]+)", stu)
        if ref_eq and stu_eq:
            r_raw_l, r_raw_r = ref_eq.group(1).split("=", 1)
            s_raw_l, s_raw_r = stu_eq.group(1).split("=", 1)
            # If LHS has prose words before a single symbol (e.g. "law states V"), keep the symbol/expr
            if not any(op in r_raw_l for op in ("+", "-", "*", "/", "(", ")")) and len(r_raw_l.split()) > 1:
                r_raw_l = r_raw_l.split()[-1]
            if not any(op in s_raw_l for op in ("+", "-", "*", "/", "(", ")")) and len(s_raw_l.split()) > 1:
                s_raw_l = s_raw_l.split()[-1]
            r_lhs, r_rhs = _normalize_formula_expr(r_raw_l), _normalize_formula_expr(r_raw_r)
            s_lhs, s_rhs = _normalize_formula_expr(s_raw_l), _normalize_formula_expr(s_raw_r)
            # Check exact or swapped LHS=RHS
            if (r_lhs == s_lhs and r_rhs == s_rhs) or (r_lhs == s_rhs and r_rhs == s_lhs):
                return {
                    "score": 10.0,
                    "clarity_label": "Strong",
                    "math_evaluated": True,
                    "math_family": "formula",
                    "covered_concepts": [ref_eq.group(1).strip()],
                    "missing_concepts": [],
                    "feedback": "Estimated score (10.0/10 · Strong): Equivalent mathematical formula verified.",
                }

    # 2b. Symbolic algebraic / polynomial expression comparison (e.g. "3x^2 + 4" vs "x^2 + 4")
    if "=" not in ref and re.search(r"(?:[a-z]\^\d|\d[a-z])", ref, re.IGNORECASE):
        r_expr = _normalize_formula_expr(ref)
        s_expr = _normalize_formula_expr(stu)
        if r_expr == s_expr:
            return {
                "score": 10.0,
                "clarity_label": "Strong",
                "math_evaluated": True,
                "math_family": "symbolic_expression",
                "covered_concepts": [ref],
                "missing_concepts": [],
                "feedback": "Estimated score (10.0/10 · Strong): Symbolic mathematical expression matches the reference.",
            }
        r_terms = re.findall(r"[+-]?(?:\d*[a-z](?:\^\d+)?|\d+)", r_expr)
        s_terms = re.findall(r"[+-]?(?:\d*[a-z](?:\^\d+)?|\d+)", s_expr)
        if r_terms:
            r_norm_terms = [t.lstrip("+") for t in r_terms]
            s_norm_terms = [t.lstrip("+") for t in s_terms]
            matched_terms = sum(1 for t in r_norm_terms if t in s_norm_terms)
            # Require leading/variable terms to match for high credit; constant-only match is capped low
            var_terms = [t for t in r_norm_terms if re.search(r"[a-z]", t)]
            var_matched = sum(1 for t in var_terms if t in s_norm_terms)
            if var_terms and var_matched == 0:
                score_10 = round(min(2.5, (matched_terms / len(r_norm_terms)) * 5.0), 1)
            else:
                score_10 = round((matched_terms / len(r_norm_terms)) * 10.0, 1)
            clarity = "Developing" if score_10 >= 5.0 else "Needs Review"
            return {
                "score": score_10,
                "clarity_label": clarity,
                "math_evaluated": True,
                "math_family": "symbolic_expression",
                "covered_concepts": [t for t in r_norm_terms if t in s_norm_terms],
                "missing_concepts": [t for t in r_norm_terms if t not in s_norm_terms],
                "feedback": f"Estimated score ({score_10}/10 · {clarity}): Symbolic expression differs from reference ({ref}).",
            }

    # 3. Single target numerical answer with optional unit conversion
    ref_vals = _extract_scaled_numbers(ref)
    stu_vals = _extract_scaled_numbers(stu)
    if ref_vals and stu_vals:
        # Target value is typically the final computed number in the reference
        target_val, target_unit = ref_vals[-1]
        # Reject if student gave a completely unrelated text without any math/domain link
        matched_exact = False
        unit_mismatch = False
        for sv, su in stu_vals:
            if _numbers_match(target_val, sv):
                if target_unit and su and target_unit != su and not (target_unit == "%" and su is None):
                    unit_mismatch = True
                else:
                    matched_exact = True
                    break
        if matched_exact:
            return {
                "score": 10.0,
                "clarity_label": "Strong",
                "math_evaluated": True,
                "math_family": "numerical",
                "covered_concepts": [f"{float(target_val):g}"],
                "missing_concepts": [],
                "feedback": "Estimated score (10.0/10 · Strong): Numerical answer verified against reference.",
            }
        if unit_mismatch:
            return {
                "score": 6.0,
                "clarity_label": "Developing",
                "math_evaluated": True,
                "math_family": "numerical",
                "covered_concepts": [f"{float(target_val):g}"],
                "missing_concepts": [f"unit ({target_unit})"],
                "feedback": f"Estimated score (6.0/10 · Developing): Numerical magnitude matches, but unit does not match '{target_unit}'.",
            }
        # If reference has a clear single numeric target and student's numbers are all wrong
        if len(ref_vals) <= 2 and len(stu_vals) <= 2:
            return {
                "score": 0.0,
                "clarity_label": "Needs Review",
                "math_evaluated": True,
                "math_family": "numerical",
                "covered_concepts": [],
                "missing_concepts": [f"{float(target_val):g}"],
                "feedback": "Estimated score (0.0/10 · Needs Review): Numerical value does not match the reference answer.",
            }

    return None
