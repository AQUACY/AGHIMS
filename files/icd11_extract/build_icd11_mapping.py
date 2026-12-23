"""Build ICD-11 to G-DRG mapping from the August 2026 NHIA tariff manual."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import pdfplumber

PDF_PATH = Path(
    r"C:\Users\Surface\.cursor\projects\c-Users-Surface-Documents-GitHub-AGHIMS"
    r"\attachments\5500ab7f-d7bb-4511-91e0-ecef34761733\NATIONAL_HEALTH_INSURANCE_SCHEME.pdf"
)
OUT_CSV = Path(r"C:\Users\Surface\Documents\GitHub\AGHIMS\files\icd11_drg_mapping.csv")
OUT_CORE_CSV = Path(r"C:\Users\Surface\Documents\GitHub\AGHIMS\files\icd11_core_drg_mapping.csv")
OUT_REPORT = Path(r"C:\Users\Surface\Documents\GitHub\AGHIMS\files\icd11_extract\mapping_report.txt")

ANNEX_B_PAGES = range(85, 112)
ANNEX_C_PAGES = range(115, 193)

DRG_RE = re.compile(r"^(?:00)?([A-Z]{3,4}\d{2}[A-Z0-9]?)$")
DRG_CORE_RE = re.compile(r"^([A-Z]{3,4}\d{2})([A-Z0-9])?$")
ICD11_RE = re.compile(r"^[0-9A-Z]{4}(?:\.[0-9A-Z]{1,6}){0,4}$")
ICD11_EXT_RE = re.compile(r"^X[A-Z0-9]{4,6}$")
ICD10_RE = re.compile(r"^[A-Z][0-9]{2}(?:\.[0-9A-Z]{1,4})?$")
XH_RE = re.compile(r"^XH[0-9A-Z]{4}$")
ICHI_RE = re.compile(r"^[A-Z]{2,4}(?:\.[A-Z0-9]{1,8}){1,5}(?:\(ICHI\))?$")
SCI_RE = re.compile(r"^(\d)E\+(\d+)$", re.I)
LEVEL_RE = re.compile(r"^\d(?:\s*[,.]\s*-?\d+)*$")
MDC_RE = re.compile(r"MDC:\s*(.+)$", re.I)
HEADER_JUNK_RE = re.compile(
    r"(?:\s+DRG(?:\s+Related)?\s+Grouping(?:\s+Procedure\(s\))?(?:\s+Healthcare)?|\s+Procedure\(s\)\s+Healthcare|\s+Related Grouping Healthcare)+$",
    re.I,
)
HEADER_ONLY = {
    "CORE G-",
    "DRG",
    "GROUPING",
    "RELATED GROUPING",
    "PROCEDURE(S)",
    "HEALTHCARE",
    "LEVEL OF",
    "ICD 11 CODE",
    "NAME OF CORE GHANA DIAGNOSIS",
    "NAME OF CORE GHANA DIAGNOSIS RELATED",
}


def clean_text(value) -> str:
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s*Page\s+\d+\s*$", "", text, flags=re.I)
    text = HEADER_JUNK_RE.sub("", text).strip()
    return text.strip()


def normalize_drg(code: str) -> str:
    code = clean_text(code).upper().replace(" ", "")
    code = code.replace("DENTO3", "DENT03")
    if code.startswith("00") and DRG_RE.match(code[2:]):
        code = code[2:]
    return code


def looks_like_drg(code: str) -> bool:
    return bool(DRG_RE.match(normalize_drg(code)))


def normalize_icd(code: str) -> tuple[str, list[str]]:
    notes = []
    raw = clean_text(code)
    value = raw.upper().replace(" ", "")
    if SCI_RE.match(value):
        fixed = SCI_RE.sub(lambda m: f"{m.group(1)}E{m.group(2)}", value)
        notes.append(f"Corrected Excel scientific notation {raw} -> {fixed}")
        value = fixed
    if value.endswith(".") and looks_like_icd(value[:-1], already_normalized=True):
        notes.append(f"Removed trailing period from {value}")
        value = value[:-1]
    replacements = {
        "DAOB": "DA0B",
        "DAOC": "DA0C",
        "FAOZ": "FA0Z",
        "NFOA.6": "NF0A.6",
        "NA82.O": "NA82.0",
        "DB.10.Y": "DB10.Y",
    }
    if value in replacements:
        notes.append(f"Corrected {value} -> {replacements[value]}")
        value = replacements[value]
    return value, notes


def looks_like_icd(code: str, already_normalized: bool = False) -> bool:
    value = code if already_normalized else normalize_icd(code)[0]
    if not value or looks_like_drg(value):
        return False
    if not re.search(r"\d", value) and not value.endswith("(ICHI)"):
        return False
    return bool(
        ICD11_RE.match(value)
        or ICD11_EXT_RE.match(value)
        or ICD10_RE.match(value)
        or XH_RE.match(value)
        or ICHI_RE.match(value)
        or value.endswith("(ICHI)")
    )


def looks_like_level(value: str) -> bool:
    compact = clean_text(value).replace(" ", "")
    return bool(LEVEL_RE.match(compact) or LEVEL_RE.match(clean_text(value)))


def classify_code(code: str) -> str:
    if ICD10_RE.match(code) and not ICD11_RE.match(code):
        return "ICD-10 leftover in source manual"
    if "ICHI" in code or (ICHI_RE.match(code) and not ICD11_RE.match(code)):
        return "ICHI procedure code in source manual"
    if XH_RE.match(code):
        return "ICD-11 histology/morphology code"
    return ""


def extract_annex_b(pdf) -> dict[str, str]:
    mapping: dict[str, str] = {}
    pending_code = None
    pending_desc: list[str] = []

    def flush():
        nonlocal pending_code, pending_desc
        if pending_code:
            desc = clean_text(" ".join(pending_desc))
            if desc:
                mapping[pending_code] = desc
        pending_code = None
        pending_desc = []

    for page_no in ANNEX_B_PAGES:
        text = pdf.pages[page_no - 1].extract_text() or ""
        for raw_line in text.splitlines():
            line = clean_text(raw_line)
            if not line:
                continue
            upper = line.upper()
            if (
                upper.startswith("PAGE ")
                or upper in {"OFFICIAL USE ONLY", "GDRG CODE CORE GHANA DIAGNOSIS RELATED GROUPING"}
                or upper.startswith("NATIONAL HEALTH INSURANCE")
            ):
                continue
            m = re.match(r"^(?:00)?([A-Z]{3,4}\d{2}[A-Z0-9])\s+(.*)$", line)
            if m:
                flush()
                pending_code = m.group(1)
                pending_desc = [m.group(2)]
            elif pending_code:
                if upper.isupper() and len(line) < 45 and not any(ch.isdigit() for ch in line):
                    flush()
                else:
                    pending_desc.append(line)
        flush()
    return mapping


def usable_tables(page) -> list[list[list[str]]]:
    tables = []
    for table in page.extract_tables() or []:
        if not table:
            continue
        cols = max((len(r) for r in table), default=0)
        if cols <= 2:
            continue
        tables.append([[clean_text(c) for c in row] for row in table])
    return tables


def split_code_and_text(cell: str) -> tuple[str, str]:
    parts = cell.split(None, 1)
    if not parts:
        return "", ""
    first = parts[0]
    rest = parts[1] if len(parts) > 1 else ""
    if looks_like_drg(first) or looks_like_icd(first) or looks_like_level(first):
        return first, rest
    return "", cell


def parse_row(cells: list[str]) -> dict | None:
    values = [c for c in cells if c]
    if not values:
        return None
    joined = " ".join(values).upper()
    if (
        "ICD 11 CODE" in joined
        or joined.startswith("CORE G-")
        or joined in HEADER_ONLY
        or all(v.upper() in HEADER_ONLY or v.upper() in {"DRG", "GROUPING"} for v in values)
    ):
        return None
    if any(v.upper().startswith("MDC:") for v in values):
        mdc = next(v for v in values if v.upper().startswith("MDC:"))
        return {"kind": "mdc", "mdc": mdc}

    drg = ""
    icd = ""
    icd_notes: list[str] = []
    level = ""
    name_parts: list[str] = []
    desc_parts: list[str] = []
    seen_icd = False

    for cell in values:
        code, rest = split_code_and_text(cell)
        token = code or cell
        leftover = rest if code else ""

        if looks_like_level(token):
            level = token.replace(".", ",")
            continue
        if not drg and looks_like_drg(token):
            drg = normalize_drg(token)
            if leftover:
                name_parts.append(leftover)
            continue
        if not icd and looks_like_icd(token):
            icd, icd_notes = normalize_icd(token)
            seen_icd = True
            if leftover:
                desc_parts.append(leftover)
            continue
        if seen_icd or icd:
            desc_parts.append(cell)
        elif drg:
            name_parts.append(cell)
        else:
            desc_parts.append(cell)

    name = clean_text(" ".join(name_parts))
    desc = clean_text(" ".join(desc_parts))

    if not drg and not icd:
        text = clean_text(" ".join(values))
        if text:
            return {"kind": "cont", "text": text}
        return None

    return {
        "kind": "row",
        "drg": drg,
        "name": name,
        "icd": icd,
        "desc": desc,
        "level": level,
        "notes": icd_notes,
    }


def page_mdc(page) -> str:
    text = page.extract_text() or ""
    found = ""
    for line in text.splitlines():
        m = MDC_RE.search(clean_text(line))
        if m:
            found = "MDC: " + clean_text(m.group(1))
    return found


def extract_annex_c(pdf) -> tuple[list[dict], list[str]]:
    records = []
    warnings = []
    current_mdc = ""
    current_drg = ""
    current_name = ""
    current_level = ""
    last_record = None

    for page_no in ANNEX_C_PAGES:
        page = pdf.pages[page_no - 1]
        mdc = page_mdc(page)
        if mdc:
            current_mdc = mdc
        tables = usable_tables(page)
        if not tables:
            warnings.append(f"Page {page_no}: no usable table extracted")
            continue
        for table in tables:
            for cells in table:
                parsed = parse_row(cells)
                if not parsed:
                    continue
                if parsed["kind"] == "mdc":
                    current_mdc = parsed["mdc"]
                    continue
                if parsed["kind"] == "cont":
                    text = parsed["text"]
                    upper = text.upper()
                    if (
                        not last_record
                        or not text
                        or "OFFICIAL USE" in upper
                        or upper in HEADER_ONLY
                        or "GROUPING" in upper
                        or upper.startswith("CORE G")
                    ):
                        continue
                    if not last_record["icd11_description"].endswith(text):
                        last_record["icd11_description"] = clean_text(
                            last_record["icd11_description"] + " " + text
                        )
                    continue

                if parsed["drg"]:
                    current_drg = parsed["drg"]
                    if parsed["name"]:
                        current_name = parsed["name"]
                if parsed["level"]:
                    current_level = parsed["level"]
                if not parsed["icd"]:
                    continue
                if not current_drg:
                    warnings.append(f"Page {page_no}: ICD {parsed['icd']} found before any G-DRG")
                    continue

                rec = {
                    "page": page_no,
                    "mdc": current_mdc,
                    "core_drg": current_drg,
                    "core_name": parsed["name"] or current_name,
                    "icd11_code": parsed["icd"],
                    "icd11_description": parsed["desc"],
                    "level": parsed["level"] or current_level,
                    "notes": parsed["notes"],
                }
                records.append(rec)
                last_record = rec
    return records, warnings


def expand_core(core: str, annex_b: dict[str, str]) -> list[str]:
    core = normalize_drg(core)
    if core in annex_b:
        return [core]
    matches = []
    for code in annex_b:
        m = DRG_CORE_RE.match(code)
        if m and m.group(1) == core and m.group(2):
            matches.append(code)
    return sorted(matches) if matches else [core]


def main():
    with pdfplumber.open(str(PDF_PATH)) as pdf:
        annex_b = extract_annex_b(pdf)
        records, warnings = extract_annex_c(pdf)

    seen_core = set()
    core_rows = []
    for rec in records:
        key = (rec["core_drg"], rec["icd11_code"], rec["icd11_description"])
        if key in seen_core:
            continue
        seen_core.add(key)
        core_rows.append(rec)

    expanded = []
    unmatched_cores = set()
    for rec in core_rows:
        full_codes = expand_core(rec["core_drg"], annex_b)
        if full_codes == [rec["core_drg"]] and rec["core_drg"] not in annex_b:
            unmatched_cores.add(rec["core_drg"])
        for full in full_codes:
            remarks = []
            if rec["level"]:
                remarks.append(f"Level of healthcare: {rec['level']}")
            kind = classify_code(rec["icd11_code"])
            if kind:
                remarks.append(kind)
            remarks.extend(rec["notes"])
            expanded.append(
                {
                    "DRG Code": full,
                    "DRG Description": annex_b.get(full) or rec["core_name"],
                    "ICD-11 Code": rec["icd11_code"],
                    "ICD-11 Description": rec["icd11_description"],
                    "Notes": "Mapped from NHIA Tariff and Operational Manual August 2026 Annex C",
                    "Remarks": "; ".join(remarks),
                    "Is Active": "True",
                }
            )

    seen_exp = set()
    final_rows = []
    for row in expanded:
        key = (row["DRG Code"], row["ICD-11 Code"], row["ICD-11 Description"])
        if key in seen_exp:
            continue
        seen_exp.add(key)
        final_rows.append(row)
    final_rows.sort(key=lambda r: (r["DRG Code"], r["ICD-11 Code"], r["ICD-11 Description"]))

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "DRG Code",
                "DRG Description",
                "ICD-11 Code",
                "ICD-11 Description",
                "Notes",
                "Remarks",
                "Is Active",
            ],
        )
        writer.writeheader()
        writer.writerows(final_rows)

    with OUT_CORE_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "Core G-DRG",
                "Core G-DRG Description",
                "ICD-11 Code",
                "ICD-11 Description",
                "MDC",
                "Level of Healthcare",
                "Source Page",
            ],
        )
        writer.writeheader()
        for rec in sorted(core_rows, key=lambda r: (r["core_drg"], r["icd11_code"])):
            writer.writerow(
                {
                    "Core G-DRG": rec["core_drg"],
                    "Core G-DRG Description": rec["core_name"],
                    "ICD-11 Code": rec["icd11_code"],
                    "ICD-11 Description": rec["icd11_description"],
                    "MDC": rec["mdc"],
                    "Level of Healthcare": rec["level"],
                    "Source Page": rec["page"],
                }
            )

    cores = sorted({r["core_drg"] for r in core_rows})
    fulls = sorted({r["DRG Code"] for r in final_rows})
    empty_desc = [r for r in core_rows if not r["icd11_description"]]
    leftover = [r for r in core_rows if classify_code(r["icd11_code"])]
    mapped_stems = {DRG_CORE_RE.match(c).group(1) for c in fulls if DRG_CORE_RE.match(c)}
    unmapped_annex_b = []
    for code, desc in annex_b.items():
        m = DRG_CORE_RE.match(code)
        if not m:
            continue
        if code.startswith(("INVE", "ZOOM", "OPDC", "PODC")):
            continue
        if m.group(1) not in mapped_stems:
            unmapped_annex_b.append(f"{code} {desc}")

    # Spot-check expected ICD-11 rows from the manual
    checks = [
        ("ASUR01", "5A01.0", "Nontoxic diffuse goitre"),
        ("ASUR02", "CB40", "Certain diseases of the respiratory system"),
        ("ASUR03", "CB21.0", "Spontaneous tension pneumothorax"),
        ("DENT01", "DA0Z", "Diseases or disorders of orofacial complex, unspecified"),
        ("DENT03", "DA08.0", "Dental caries"),
        ("MEDI01", "5A00.0", "Congenital hypothyroidism"),
        ("MEDI02", "5A10", "Type 1 diabetes mellitus"),
        ("PAED02", "5A10", "Type 1 diabetes mellitus"),
        ("ONNU01", "2E65", "Carcinoma in situ of breast"),
        ("MEDI10", "5A23", "Diabetic coma"),
        ("MEDI10", "MB20.1", "Coma"),
        ("PSUR26", "XJ4PF", "burns involving less than 10% of body surface"),
        ("ASUR15", "XA5T10", "Rectal vein"),
        ("ORTH02", "PK81.5", "Bone and articular cartilage"),
        ("PAED18C", "1D01", "Infectious meningitis not elsewhere classified"),
    ]
    core_index = {(r["core_drg"], r["icd11_code"]): r["icd11_description"] for r in core_rows}

    report = [
        f"Annex B G-DRG codes: {len(annex_b)}",
        f"Annex C core mapping rows: {len(core_rows)}",
        f"Expanded mapping rows: {len(final_rows)}",
        f"Unique core G-DRGs mapped: {len(cores)}",
        f"Unique full G-DRG codes mapped: {len(fulls)}",
        f"Unique ICD-11 / source codes: {len({r['ICD-11 Code'] for r in final_rows})}",
        f"Rows with empty ICD description: {len(empty_desc)}",
        f"Unmatched core G-DRGs: {sorted(unmatched_cores)}",
        f"Clinical Annex B codes with no Annex C mapping: {len(unmapped_annex_b)}",
        "Unmapped Annex B:",
        *[f"  {x}" for x in unmapped_annex_b],
        f"Source leftover/non-ICD-11 codes: {len(leftover)}",
        *[f"  {r['core_drg']} {r['icd11_code']} {r['icd11_description']}" for r in leftover],
        "Spot checks:",
    ]
    for core, icd, expected in checks:
        actual = core_index.get((core, icd))
        status = "OK" if actual == expected else f"MISSING/DIFF actual={actual!r}"
        report.append(f"  {core} {icd}: {status}")
    report.append("Warnings:")
    report.extend(warnings or ["  none"])
    report.append("Cores mapped: " + ", ".join(cores))
    OUT_REPORT.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report[:20]))
    print("Spot checks:")
    for line in report:
        if line.startswith("  ") and ("OK" in line or "MISSING" in line):
            print(line)
    print(f"Wrote {OUT_CSV}")


if __name__ == "__main__":
    main()
