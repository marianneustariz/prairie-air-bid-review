"""Step 1, intake: read every bid file in an event folder into one standard table.

Plain words: open each Excel or PDF bid, find the supplier, currency, lead time, certificates,
notes and price lines, and turn every price into US dollars per single unit.
Nothing in data/raw/ is changed. When a file can't be read, the bid is marked so the
intake agent (or Dana) can read it by hand and add an override with a quote as evidence.
"""
import json
import re
from pathlib import Path

import pdfplumber
from openpyxl import load_workbook

HEADER_SYNONYMS = {
    "item_code": ["item code", "part #", "part no", "item", "sku"],
    "description": ["description", "desc.", "desc"],
    "qty": ["qty", "quantity"],
    "unit": ["unit", "uom", "unit of measure"],
    "price": ["unit price", "price each", "price", "unit cost"],
    "total": ["line total", "extended", "total", "amount"],
}
META_KEYS = {
    "supplier": ["supplier"],
    "event": ["event id", "event", "ref"],
    "currency": ["currency"],
    "lead_time": ["lead time (days)", "lead time", "delivery"],
    "valid_until": ["bid valid until", "valid until"],
    "certs": ["certifications provided", "certifications", "certs"],
}
PACK_RE = re.compile(r"(case|pack|box|carton|set)\s*(of)?\s*(\d+)", re.I)
PACK_WORD_RE = re.compile(r"\b(case|pack|box|carton|set)\b", re.I)


def _num(v):
    """Turn '64,500.00', 'USD 64,500', 64500 into a float. Blank or unreadable -> None."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("$", "")
    s = re.sub(r"^[A-Z]{3}\s*", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def _match_key(label, table):
    lab = str(label).strip().lower().rstrip(":")
    for key, names in table.items():
        if lab in names:
            return key
    return None


def _split_certs(s):
    if not s or str(s).strip().lower() in {"none listed", "available on request", ""}:
        return []
    return [c.strip() for c in re.split(r"[;,]\s*(?=[A-Z])", str(s)) if c.strip()]


def _lead_days(s):
    m = re.search(r"(\d+)", str(s or ""))
    return int(m.group(1)) if m else None


def read_excel(path):
    wb = load_workbook(path, data_only=True)
    ws = wb.worksheets[0]
    rows = [[c for c in r] for r in ws.iter_rows(values_only=True)]
    text_lines = [" | ".join("" if c is None else str(c) for c in r).strip(" |") for r in rows]
    meta, lines, notes, used = {}, [], [], set()
    header_idx, colmap = None, {}
    for i, r in enumerate(rows):
        cells = [str(c).strip().lower() if c is not None else "" for c in r]
        found = {}
        for j, c in enumerate(cells):
            k = _match_key(c, HEADER_SYNONYMS)
            if k and k not in found:
                found[k] = j
        if {"item_code", "qty", "price"} <= set(found):
            header_idx, colmap = i, found
            used.add(i)
            break
    for i, r in enumerate(rows):
        if i == header_idx:
            continue
        first = r[0] if r else None
        if header_idx is not None and i > header_idx and first not in (None, "") and _match_key(first, META_KEYS) is None \
                and str(first).strip().lower() not in {"notes", "terms"} and ":" not in str(first) \
                and any(colmap.get(k) is not None and colmap[k] < len(r) and r[colmap[k]] not in (None, "") for k in ("qty", "price", "total")):
            get = lambda k: r[colmap[k]] if k in colmap and colmap[k] < len(r) else None
            lines.append({"item_code": str(get("item_code")).strip(), "description": get("description"),
                          "qty": _num(get("qty")), "quoted_unit": str(get("unit") or "each").strip(),
                          "quoted_price": _num(get("price")), "quoted_total": _num(get("total")),
                          "raw_price": get("price"), "raw_total": get("total"),
                          "source_ref": f"{Path(path).name}, sheet '{ws.title}', row {i + 1}"})
            used.add(i)
            continue
        # key / value in two cells (template)
        k = _match_key(first, META_KEYS) if first is not None else None
        if k and len(r) > 1 and r[1] not in (None, ""):
            meta[k] = r[1]
            used.add(i)
            continue
        # "Key: value" in one cell (supplier's own layout)
        if isinstance(first, str) and ":" in first:
            lab, val = first.split(":", 1)
            k = _match_key(lab, META_KEYS)
            if k:
                meta[k] = val.strip()
                used.add(i)
                continue
        if isinstance(first, str) and first.strip().lower() == "notes":
            if len(r) > 1 and r[1]:
                notes.append(str(r[1]))
            used.add(i)
            continue
    for i, r in enumerate(rows):
        if i not in used and header_idx is not None and i > header_idx:
            t = " ".join(str(c) for c in r if c not in (None, ""))
            if t and t.strip().lower() not in {"terms"}:
                notes.append(t)
    return meta, lines, notes, "\n".join(t for t in text_lines if t)


LINE_RE = re.compile(r"Item\s+(\S+):\s*(.+?)\s+-\s+(\d+)\s*x\s*([A-Z]{3})\s*([\d,\.\-]+)\s+per\s+(.+?)\s*=\s*[A-Z]{3}\s*([\d,\.\-]+)")
META_LINE_RE = re.compile(r"^(Supplier|Event|Currency|Lead time|Valid until|Certifications):\s*(.+)$", re.I)


def read_pdf(path):
    meta, lines, notes = {}, [], []
    with pdfplumber.open(path) as pdf:
        text = "\n".join((p.extract_text() or "") for p in pdf.pages)
        tables = []
        for p in pdf.pages:
            tables += p.extract_tables() or []
    raw_lines = [l.strip() for l in text.splitlines() if l.strip()]
    used = set()
    for i, l in enumerate(raw_lines):
        m = META_LINE_RE.match(l)
        if m:
            k = _match_key(m.group(1), META_KEYS)
            if k:
                meta[k] = m.group(2).strip()
                used.add(i)
                # A long certificate list wraps onto the next line(s) of the PDF: join them back.
                j = i + 1
                while k == "certs" and j < len(raw_lines) and not META_LINE_RE.match(raw_lines[j]) \
                        and not raw_lines[j].startswith(("Item", "Notes")) and raw_lines[j][:1].islower():
                    meta[k] += " " + raw_lines[j]
                    used.add(j)
                    j += 1
    # Layout A: grid table
    for t in tables:
        if not t:
            continue
        head = [(_match_key((h or "").replace("\n", " "), HEADER_SYNONYMS)) for h in t[0]]
        if {"item_code", "qty", "price"} <= set(head):
            idx = {k: head.index(k) for k in head if k}
            for rn, r in enumerate(t[1:], start=2):
                get = lambda k: r[idx[k]] if k in idx else None
                lines.append({"item_code": (get("item_code") or "").replace("\n", "").strip(),  # codes wrap inside narrow cells "description": (get("description") or "").replace("\n", " "),
                              "qty": _num(get("qty")), "quoted_unit": (get("unit") or "each").strip(),
                              "quoted_price": _num(get("price")), "quoted_total": _num(get("total")),
                              "raw_price": get("price"), "raw_total": get("total"),
                              "source_ref": f"{Path(path).name}, price table row {rn}"})
                for part in r:
                    for j, l in enumerate(raw_lines):
                        if part and str(part).split("\n")[0][:20] in l:
                            used.add(j)
            for j, l in enumerate(raw_lines):
                if all(h and h.split()[0] in l for h in t[0][:3] if h):
                    used.add(j)
    # Layout B: "Item X: ... - 4 x USD 64,500.00 per each = USD ..."
    if not lines:
        joined = " ".join(raw_lines)
        for m in LINE_RE.finditer(joined):
            lines.append({"item_code": m.group(1), "description": m.group(2), "qty": _num(m.group(3)),
                          "quoted_unit": m.group(6), "quoted_price": _num(m.group(5)), "quoted_total": _num(m.group(7)),
                          "raw_price": m.group(5), "raw_total": m.group(7),
                          "source_ref": f"{Path(path).name}, line 'Item {m.group(1)}'"})
            for j, l in enumerate(raw_lines):
                if l.startswith(f"Item {m.group(1)}") or (j > 0 and raw_lines[j - 1].startswith(f"Item {m.group(1)}") and "=" in l):
                    used.add(j)
    for i, l in enumerate(raw_lines):
        if i not in used and i > 0 and not l.lower().startswith(("quotation", "notes:")) \
                and not re.fullmatch(r"[A-Z]{0,3}\s*[\d,\.\s]+", l):  # a wrapped line total, not a note
            notes.append(l)
    return meta, lines, notes, text


def normalise(bid, rfq, fx):
    """Per-unit US dollars, pack sizes, and parse problems. Returns the bid with 'lines' filled in."""
    problems = []
    cur = str(bid.get("currency") or "").strip().upper()
    if cur not in fx:
        problems.append(f"Currency '{cur or 'blank'}' is missing or unknown")
        rate = None
    else:
        rate = fx[cur]
    for l in bid["lines"]:
        unit = l.get("quoted_unit") or "each"
        m = PACK_RE.search(unit)
        if l.get("pack_size"):
            pack = int(l["pack_size"])
        elif m:
            pack = int(m.group(3))
        elif PACK_WORD_RE.search(unit):
            pack = None
            problems.append(f"{l['item_code']}: quoted per '{unit}' but the pack size is not stated in the price line")
        else:
            pack = 1
        l["pack_size"] = pack
        p, q = l.get("quoted_price"), l.get("qty")
        if pack and rate and p is not None and q is not None:
            l["units_offered"] = q * pack
            l["unit_price_usd"] = round(p * rate / pack, 4)
            calc = p * q
            stated = l.get("quoted_total")
            # Conservative: if the stated total and qty x price disagree, cost the higher one (decisions.md, D4).
            l["line_cost_usd"] = round(max(calc, stated if stated is not None and stated > 0 else calc) * rate, 2)
        else:
            l["units_offered"] = None
            l["unit_price_usd"] = None
            l["line_cost_usd"] = None
    bid["parse_problems"] = bid.get("parse_problems", []) + problems
    return bid


def apply_overrides(bid, overrides, text):
    """Overrides come from the intake agent or Dana. Each must quote the bid file word for word."""
    applied, rejected = [], []
    flat = re.sub(r"\s+", " ", text).lower()
    for o in overrides:
        if o.get("file") != bid["source_file"]:
            continue
        quote = re.sub(r"\s+", " ", str(o.get("evidence_quote", ""))).strip().lower()
        if not quote or quote not in flat:
            rejected.append({**o, "reason": "evidence_quote was not found word for word in the bid file"})
            continue
        if o["field"] == "line":
            v = o["value"]
            bid["lines"] = [l for l in bid["lines"] if l["item_code"] != v["item_code"]]
            bid["lines"].append({"item_code": v["item_code"], "description": v.get("description"), "qty": float(v["qty"]),
                                 "quoted_unit": v.get("unit", "each"), "quoted_price": float(v["unit_price"]),
                                 "quoted_total": float(v["unit_price"]) * float(v["qty"]), "pack_size": v.get("pack_size"),
                                 "source_ref": f"{bid['source_file']}: override by {o.get('by', 'agent')} - \"{o['evidence_quote']}\""})
        elif o["field"] == "pack_size":
            for l in bid["lines"]:
                if l["item_code"] == o["item_code"]:
                    l["pack_size"] = int(o["value"])
                    l["source_ref"] += f"; pack size {o['value']} from \"{o['evidence_quote']}\""
        elif o["field"] in {"currency", "lead_time_days", "valid_until"}:
            bid[o["field"]] = o["value"]
        elif o["field"] == "certs":
            bid["certs"] = list(o["value"])
        else:
            rejected.append({**o, "reason": f"unknown field {o['field']}"})
            continue
        applied.append(o)
    return applied, rejected


def intake_event(event_dir, fx, overrides=None, text_dir=None):
    event_dir = Path(event_dir)
    rfq = json.loads((event_dir / "rfq.json").read_text())
    bids = []
    for f in sorted((event_dir / "bids").iterdir()):
        if f.suffix.lower() not in {".xlsx", ".pdf"}:
            continue
        problems = []
        try:
            meta, lines, notes, text = read_excel(f) if f.suffix.lower() == ".xlsx" else read_pdf(f)
        except Exception as e:  # unreadable file: stop on this bid, not on the event
            meta, lines, notes, text = {}, [], [], ""
            problems.append(f"Could not open file: {e}")
        if text_dir:
            (Path(text_dir) / f"{f.name}.txt").write_text(text)
        supplier_id = f.name.split("_")[0]
        bid = {"bid_id": f"{rfq['event_id']}:{supplier_id}", "event_id": rfq["event_id"], "supplier_id": supplier_id,
               "supplier_name": str(meta.get("supplier") or "").strip() or None, "source_file": f.name,
               "format": f.suffix.lower().lstrip("."), "currency": str(meta.get("currency") or "").strip().upper() or None,
               "lead_time_days": _lead_days(meta.get("lead_time")), "valid_until": str(meta.get("valid_until") or "") or None,
               "certs": _split_certs(meta.get("certs")), "notes": notes, "lines": lines, "parse_problems": problems,
               "full_text": text}
        applied, rejected = apply_overrides(bid, overrides or [], text)
        if not bid["lines"]:
            bid["parse_problems"].append("No price lines could be read from this file")
        if bid["lead_time_days"] is not None:
            bid["lead_time_days"] = int(bid["lead_time_days"])
        bid["overrides_applied"], bid["overrides_rejected"] = applied, rejected
        bids.append(normalise(bid, rfq, fx))
    return rfq, bids
