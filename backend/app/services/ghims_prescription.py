"""Parse GHIMS / ClaimIT unparsed prescription text.

Dose, frequency, and duration on the import screen are a staff check.
ClaimIT reads the unparsed line. STAT doses are one day. Tricky schedules
such as ``48mg, 0, 12, 24hr x 1 day`` stay in unparsed with the structured
fields left blank.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional


_DOSE_UNIT = (
    r"mg|mcg|µg|ug|g|mls|ml|l|iu|units?|%|mmol|tabs?|caps?|puffs?|drops?"
)
_DOSE_RE = re.compile(
    rf"^(\d+(?:\.\d+)?)(?:\s*({_DOSE_UNIT}))?\b",
    re.IGNORECASE,
)
_DURATION_TAIL_RE = re.compile(
    r"(?:[x×]\s*|\bfor\s+)?"
    r"(\d+(?:\.\d+)?)\s*"
    r"(days?|weeks?|months?|hours?|hrs?)\s*$",
    re.IGNORECASE,
)
_STAT_RE = re.compile(r"\b(stat|start)\b", re.IGNORECASE)
_ROUTE_OR_FREQ_RE = re.compile(
    r"\b("
    r"stat|start|once|daily|od|bd|bds|bid|tds|tid|qid|qds|prn|"
    r"hourly|mane|nocte|oral|iv|im|sc|topical|pessary"
    r")\b",
    re.IGNORECASE,
)
_CLOCK_SCHEDULE_RE = re.compile(
    r"\d+\s*,\s*\d+|\b\d+\s*hr\b",
    re.IGNORECASE,
)


def _compact(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip())


def _normalize_duration_unit(amount: str, unit: str) -> str:
    unit_l = unit.lower()
    if unit_l.startswith("day"):
        return f"{amount} days"
    if unit_l.startswith("week"):
        return f"{amount} weeks" if not unit_l.endswith("s") else f"{amount} {unit_l}"
    if unit_l.startswith("month"):
        return f"{amount} months" if not unit_l.endswith("s") else f"{amount} {unit_l}"
    if unit_l in ("hr", "hrs", "hour", "hours"):
        return f"{amount} hours" if amount != "1" else "1 hour"
    return f"{amount} {unit}"


def _extract_duration(text: str) -> tuple[str, str]:
    match = _DURATION_TAIL_RE.search(text)
    if not match:
        return text.strip(" ,"), ""
    duration = _normalize_duration_unit(match.group(1), match.group(2))
    remainder = text[: match.start()].strip(" ,")
    remainder = re.sub(r"[x×]\s*$", "", remainder, flags=re.IGNORECASE).strip(" ,")
    return remainder, duration


def _extract_dose(text: str) -> tuple[str, str]:
    raw = text.strip()
    match = _DOSE_RE.match(raw)
    if not match:
        return "", raw
    dose = raw[match.start() : match.end()].strip()
    rest = raw[match.end() :].strip(" ,")
    return dose, rest


def is_tricky_unparsed(text: str) -> bool:
    compact = _compact(text)
    if not compact:
        return False
    if compact.count(",") >= 2:
        return True
    _dose, rest = _extract_dose(compact)
    body, _duration = _extract_duration(rest if _dose else compact)
    if "," in body:
        return True
    if _CLOCK_SCHEDULE_RE.search(body) and not _ROUTE_OR_FREQ_RE.search(body):
        return True
    return False


def is_freetext_dose(text: str) -> bool:
    """True when unparsed does not start with a numeric dose, e.g. 'ii tid prn' or 'apply'."""
    compact = _compact(text)
    if not compact:
        return False
    dose, _rest = _extract_dose(compact)
    return not dose


def is_exception_unparsed(text: str) -> bool:
    """ClaimIT free-text / exception prescriptions that should stay in unparsed."""
    return is_tricky_unparsed(text) or is_freetext_dose(text)


def unparsed_is_ready(text: str) -> bool:
    """Any non-empty unparsed line can go to ClaimIT. ClaimIT reports format errors."""
    return bool(_compact(text))


def normalize_unparsed_prescription(text: str) -> str:
    """Make GHIMS unparsed readable: comma after dose, STAT implies 1 day."""
    compact = _compact(text)
    if not compact:
        return ""
    if is_exception_unparsed(compact):
        return compact

    dose, rest = _extract_dose(compact)
    if not dose:
        return compact

    body, duration = _extract_duration(rest if rest else compact)
    if rest and body == compact:
        body, duration = _extract_duration(compact)
        if body.startswith(dose):
            body = body[len(dose) :].strip(" ,")

    frequency = body.strip(" ,")
    if _STAT_RE.search(compact) and not duration:
        duration = "1 days"
        if not frequency:
            frequency = "STAT"
        elif not _STAT_RE.search(frequency):
            frequency = f"{frequency} STAT".strip()

    if frequency and duration:
        return f"{dose}, {frequency} X {duration}"
    if frequency:
        return f"{dose}, {frequency}"
    if duration:
        return f"{dose} X {duration}"
    return dose


def parse_unparsed_prescription(text: str) -> Dict[str, Any]:
    original = _compact(text)
    normalized = normalize_unparsed_prescription(original)
    tricky = is_exception_unparsed(original) or is_exception_unparsed(normalized)
    result = {
        "dose": "",
        "frequency": "",
        "duration": "",
        "unparsed": normalized or original,
        "tricky": tricky,
        "ready": unparsed_is_ready(normalized or original),
    }
    if not original or tricky:
        return result

    dose, rest = _extract_dose(normalized or original)
    body, duration = _extract_duration(rest)
    frequency = body.strip(" ,")
    if _STAT_RE.search(normalized or original):
        if not frequency:
            frequency = "STAT"
        if not duration:
            duration = "1 days"
    result["dose"] = dose
    result["frequency"] = frequency
    result["duration"] = duration
    return result


def build_unparsed_from_fields(dose: str, frequency: str, duration: str) -> str:
    dose = _compact(dose)
    frequency = _compact(frequency)
    duration = _compact(duration)
    if duration:
        day_based = re.match(r"^(\d+(?:\.\d+)?)\s*day(?:s)?$", duration, flags=re.IGNORECASE)
        if day_based:
            duration = f"{day_based.group(1)} days"
        elif re.match(r"^(\d+(?:\.\d+)?)$", duration):
            duration = f"{duration} days"
    if dose and frequency and duration:
        return f"{dose}, {frequency} X {duration}"
    if dose and frequency:
        return f"{dose}, {frequency}"
    if dose and duration:
        return f"{dose} X {duration}"
    return dose or frequency or duration


def hydrate_prescription(prescription: Optional[dict]) -> dict:
    """Fill structured check fields from unparsed when the schedule is clear."""
    pres = dict(prescription or {})
    dose = _compact(pres.get("dose") or "")
    frequency = _compact(pres.get("frequency") or "")
    duration = _compact(pres.get("duration") or "")
    unparsed = _compact(pres.get("unparsed") or "")

    if not unparsed and (dose or frequency or duration):
        unparsed = build_unparsed_from_fields(dose, frequency, duration)

    parsed = parse_unparsed_prescription(unparsed)
    if parsed["unparsed"]:
        unparsed = parsed["unparsed"]

    if parsed["tricky"]:
        # Keep ClaimIT free text; structured fields stay blank unless staff typed them.
        pres["unparsed"] = _compact(pres.get("unparsed") or "") or unparsed
        pres["dose"] = dose
        pres["frequency"] = frequency
        pres["duration"] = duration
        pres["tricky"] = True
        return pres

    if not dose:
        dose = parsed["dose"]
    if not frequency:
        frequency = parsed["frequency"]
    if not duration:
        duration = parsed["duration"]

    if unparsed and not parsed["tricky"] and dose and frequency and duration:
        # Keep a ClaimIT-friendly comma form after a successful parse.
        unparsed = parsed["unparsed"] or build_unparsed_from_fields(dose, frequency, duration)

    pres["dose"] = dose
    pres["frequency"] = frequency
    pres["duration"] = duration
    pres["unparsed"] = unparsed
    pres["tricky"] = False
    return pres


def prescription_ready_for_finalize(prescription: Optional[dict]) -> bool:
    pres = hydrate_prescription(prescription)
    if unparsed_is_ready(pres.get("unparsed") or ""):
        return True
    return bool(
        _compact(pres.get("dose") or "")
        and _compact(pres.get("frequency") or "")
        and _compact(pres.get("duration") or "")
    )


def export_unparsed_prescription(prescription: Optional[dict]) -> str:
    pres = hydrate_prescription(prescription)
    text = _compact(pres.get("unparsed") or "")
    if not text:
        text = build_unparsed_from_fields(
            pres.get("dose") or "",
            pres.get("frequency") or "",
            pres.get("duration") or "",
        )
    if not text:
        return ""
    if is_exception_unparsed(text):
        return text
    return normalize_unparsed_prescription(text)
