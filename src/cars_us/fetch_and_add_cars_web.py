# #!/usr/bin/env python3
# """
# fetch_and_add_cars_web.py
# Pulls real car models from NHTSA vPIC and adds them to cars_db.json
# with the same structure your game expects (size → type → maker → model, plus other attrs).
#
# Usage examples:
#   # fetch common US-market makes across years, auto-infer attributes, write to DB
#   python fetch_and_add_cars_web.py --makes Toyota,Honda,Ford,Chevrolet,Nissan,Hyundai,Kia,Subaru --years 2016-2025 --limit 250 --print-summary
#
#   # fetch everything for just Toyota + Honda (faster)
#   python fetch_and_add_cars_web.py --makes Toyota,Honda --years 2018-2025
#
#   # if you wire up an AI provider (optional), let it refine attributes when unsure
#   python fetch_and_add_cars_web.py --makes Tesla,Hyundai,Kia --years 2021-2025 --use-ai
#
# Notes:
# - Uses the NHTSA vPIC endpoint GetModelsForMakeYear (public, no key).
# - Attribute inference uses curated rules + heuristics; optional AI post-process can refine.
# """
#
# import argparse, json, os, sys, time, re
# from typing import Any, Dict, List, Optional, Tuple, Set
# import requests
#
# DB_FILE = os.path.join(os.path.dirname(__file__), "cars_db.json")
#
# VPIC_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMakeYear/make/{make}/modelyear/{year}?format=json"
#
# # ------------------------------- CLI -------------------------------
#
# def parse_years(s: str) -> List[int]:
#     s = s.strip()
#     if "-" in s:
#         a, b = s.split("-", 1)
#         a, b = int(a), int(b)
#         lo, hi = min(a, b), max(a, b)
#         return [y for y in range(lo, hi + 1)]
#     return [int(x) for x in s.split(",") if x.strip().isdigit()]
#
# def unique_keep_order(xs: List[str]) -> List[str]:
#     seen, out = set(), []
#     for x in xs:
#         k = x.strip()
#         if not k: continue
#         lk = k.lower()
#         if lk in seen: continue
#         seen.add(lk); out.append(k)
#     return out
#
# # -------------------------- DB helpers -----------------------------
#
# def load_db() -> List[Dict[str, Any]]:
#     if not os.path.exists(DB_FILE):
#         return []
#     with open(DB_FILE, "r", encoding="utf-8") as f:
#         return json.load(f)
#
# def save_db(db: List[Dict[str, Any]]) -> None:
#     with open(DB_FILE, "w", encoding="utf-8") as f:
#         json.dump(db, f, indent=2, ensure_ascii=False)
#
# def key_of(rec: Dict[str, Any]) -> Tuple[str, str]:
#     return rec["make"].lower(), rec["model"].lower()
#
# def merge_records(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
#     out = dict(old)
#     for k in ["body","size","fuel","drive","rows","luxury","pickup_size"]:
#         v = new.get(k, None)
#         if v not in (None, "", []):
#             out[k] = v
#     return out
#
# # --------------------- vPIC fetch (web) ----------------------------
#
# def fetch_models_for_make_year(make: str, year: int, timeout: float = 20.0) -> List[str]:
#     """
#     Returns model names for a make+year from the NHTSA vPIC API (JSON).
#     """
#     url = VPIC_URL.format(make=requests.utils.quote(make), year=year)
#     r = requests.get(url, timeout=timeout)
#     r.raise_for_status()
#     data = r.json()
#     out = []
#     for row in data.get("Results", []):
#         m = (row.get("Model_Name") or "").strip()
#         if m:
#             out.append(m)
#     return out
#
# # ---------------- Attribute inference (rules) ----------------------
#
# LUXURY_MAKES = {
#     "acura","alfa romeo","audi","bmw","cadillac","genesis","infiniti","jaguar","land rover",
#     "lexus","lincoln","maserati","mercedes-benz","porsche","volvo"
# }
#
# # Popular model-to-attributes guides (lowercased keys)
# HARD_BODY = {
#     # SUVs (compact)
#     "rav4":"suv","cr-v":"suv","forester":"suv","rogue":"suv","cx-5":"suv","model y":"suv",
#     # SUVs (midsize)
#     "highlander":"suv","explorer":"suv","telluride":"suv","pilot":"suv","grand cherokee":"suv","wrangler":"suv","4runner":"suv","atlas":"suv","outback":"wagon",
#     # SUVs (fullsize)
#     "tahoe":"suv","expedition":"suv","suburban":"suv",
#     # Pickups
#     "f-150":"pickup","silverado 1500":"pickup","sierra 1500":"pickup","ram 1500":"pickup","tundra":"pickup",
#     "ranger":"pickup","tacoma":"pickup","colorado":"pickup","frontier":"pickup","maverick":"pickup",
#     # Minivans
#     "sienna":"minivan","odyssey":"minivan","pacifica":"minivan","carnival":"minivan",
#     # Sedans (midsize)
#     "camry":"sedan","accord":"sedan","altima":"sedan","sonata":"sedan","k5":"sedan","legacy":"sedan",
#     # Sedans (compact)
#     "corolla":"sedan","civic":"sedan","elantra":"sedan","sentra":"sedan","mazda 3":"sedan","3 series":"sedan","a4":"sedan","c-class":"sedan","es":"sedan",
#     # EV sedans
#     "model 3":"sedan","ioniq 6":"sedan",
#     # Sports
#     "mustang":"sports","corvette":"sports","mx-5 miata":"sports","gr86":"sports","brz":"sports","supra":"sports","911":"sports","challenger":"sports","charger":"sedan"
# }
#
# HARD_SIZE = {
#     # compact suvs
#     "rav4":"compact","cr-v":"compact","forester":"compact","rogue":"compact","cx-5":"compact","model y":"compact","outback":"midsize",
#     # midsize suvs
#     "highlander":"midsize","explorer":"midsize","telluride":"midsize","pilot":"midsize","grand cherokee":"midsize","wrangler":"midsize","4runner":"midsize","atlas":"midsize",
#     # fullsize suvs
#     "tahoe":"fullsize","expedition":"fullsize","suburban":"fullsize",
#     # pickups
#     "f-150":"fullsize","silverado 1500":"fullsize","sierra 1500":"fullsize","ram 1500":"fullsize","tundra":"fullsize",
#     "ranger":"midsize","tacoma":"midsize","colorado":"midsize","frontier":"midsize","maverick":"compact",
#     # sedans
#     "camry":"midsize","accord":"midsize","altima":"midsize","sonata":"midsize","k5":"midsize","legacy":"midsize",
#     "corolla":"compact","civic":"compact","sentra":"compact","elantra":"compact","mazda 3":"compact","3 series":"compact","a4":"compact","c-class":"compact","es":"midsize",
#     "model 3":"compact","ioniq 6":"midsize",
#     # sports
#     "mustang":"midsize","corvette":"midsize","mx-5 miata":"subcompact","gr86":"subcompact","brz":"subcompact","supra":"midsize","911":"midsize"
# }
#
# PICKUP_SIZE_BY_MODEL = {
#     "f-150":"fullsize","silverado 1500":"fullsize","sierra 1500":"fullsize","ram 1500":"fullsize","tundra":"fullsize",
#     "ranger":"midsize","tacoma":"midsize","colorado":"midsize","frontier":"midsize","maverick":"subcompact"
# }
#
# THREE_ROW_MODELS = {
#     "highlander","explorer","telluride","pilot","tahoe","expedition","suburban","model x"
# }
#
# EV_MODELS = {
#     "model 3","model y","model x","ioniq 5","ioniq 6","ev6","ev9","mustang mach-e","bolt ev","leaf","air","r1t","r1s"
# }
#
# HYBRID_HINTS = {"hybrid","phev","prime"}
#
# def looks_like_ev(make: str, model: str) -> bool:
#     if make.lower() == "tesla": return True
#     ml = model.lower()
#     return any(tok in ml for tok in EV_MODELS) or "ev" in ml and not re.search(r"\bev\b.*\d", ml) is None
#
# def looks_like_hybrid(model: str) -> bool:
#     ml = model.lower()
#     return any(tok in ml for tok in HYBRID_HINTS)
#
# def infer_body(model: str) -> Optional[str]:
#     return HARD_BODY.get(model.lower())
#
# def infer_size(model: str) -> Optional[str]:
#     return HARD_SIZE.get(model.lower())
#
# def infer_pickup_size(model: str) -> Optional[str]:
#     return PICKUP_SIZE_BY_MODEL.get(model.lower())
#
# def default_drive(body: Optional[str], make: str, model: str) -> Optional[str]:
#     ml = model.lower()
#     if body == "pickup": return "rwd"
#     if body == "suv":
#         # Many compact/midsize SUVs are AWD-centric
#         return "awd"
#     if body == "sports": return "rwd"
#     if make.lower() in {"bmw","mercedes-benz"}: return "rwd"
#     if "quattro" in ml: return "awd"
#     if "awd" in ml: return "awd"
#     return "fwd"
#
# def infer_rows(body: Optional[str], model: str) -> Optional[int]:
#     if model.lower() in THREE_ROW_MODELS: return 3
#     if body in {"minivan","suv"}:
#         # default 2; promoted to 3 via list above
#         return 2
#     return 2
#
# def is_luxury_make(make: str) -> Optional[bool]:
#     return make.lower() in LUXURY_MAKES
#
# def classify(make: str, model: str) -> Dict[str, Any]:
#     make_t = make.strip().title()
#     model_t = model.strip()
#     body = infer_body(model_t)
#     size = infer_size(model_t)
#     # Fuel
#     if looks_like_ev(make_t, model_t):
#         fuel = "ev"
#     elif looks_like_hybrid(model_t):
#         fuel = "hybrid"
#     else:
#         fuel = "ice"
#     # Drive + rows
#     drive = default_drive(body, make_t, model_t)
#     rows = infer_rows(body, model_t)
#     luxury = is_luxury_make(make_t)
#     pickup_size = infer_pickup_size(model_t) if body == "pickup" else None
#
#     return {
#         "make": make_t,
#         "model": model_t,
#         "body": body,
#         "size": size,
#         "fuel": fuel.upper(),     # game normalizes but we can store uppercase for ICE and EV; Hybrid will be 'HYBRID'
#         "drive": drive.upper() if drive else None,
#         "rows": rows,
#         "luxury": luxury,
#         "pickup_size": pickup_size
#     }
#
# # ---------------- Optional AI refinement ---------------------------
# # This is OFF by default. If you pass --use-ai and implement the provider below,
# # the script can call an LLM to refine fields it couldn't infer (e.g., unknown body/size).
# #
# # To wire OpenAI or any "OpenAI-compatible" server, implement `ai_refine()` to call your client.
# # Leave as no-op if you don't want network calls beyond vPIC.
#
# def ai_refine(attrs: Dict[str, Any], provider: Optional[str] = None) -> Dict[str, Any]:
#     """
#     Placeholder hook: if provider is configured, call your LLM to refine fields that are None.
#     Otherwise, return attrs unchanged.
#     """
#     # Example shape to fill (pseudo-code):
#     # if provider == "openai":
#     #     from openai import OpenAI
#     #     cli = OpenAI()
#     #     prompt = f"Fill missing fields (body/size/fuel/drive/rows/luxury/pickup_size) for: {attrs}. Return JSON."
#     #     resp = cli.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}])
#     #     try:
#     #         refined = json.loads(resp.choices[0].message.content)
#     #         for k in ["body","size","fuel","drive","rows","luxury","pickup_size"]:
#     #             if attrs.get(k) in (None,"") and refined.get(k) not in (None,""):
#     #                 attrs[k] = refined[k]
#     #     except Exception:
#     #         pass
#     return attrs
#
# # ------------------------------- MAIN ------------------------------
#
# def main():
#     ap = argparse.ArgumentParser()
#     ap.add_argument("--makes", type=str, default="Toyota,Honda,Ford,Chevrolet,Nissan,Hyundai,Kia,Subaru,Tesla,Jeep,BMW,Mercedes-Benz,Audi,Volkswagen,Volvo,Mazda,GMC,Ram,Dodge,Chrysler,Lexus,Acura,Infiniti,Cadillac,Lincoln,Porsche,Jaguar,Land Rover,Genesis",
#                     help="Comma-separated list of makes to fetch.")
#     ap.add_argument("--years", type=str, default="2016-2025", help="Year range or list, e.g. 2015-2025 or 2018,2020,2022.")
#     ap.add_argument("--limit", type=int, default=0, help="Max number of new cars to add (0 = no cap).")
#     ap.add_argument("--sleep", type=float, default=0.15, help="Delay between API calls (avoid rate limits).")
#     ap.add_argument("--use-ai", action="store_true", help="Call ai_refine() hook to improve missing attributes.")
#     ap.add_argument("--print-summary", action="store_true", help="Print DB size and sample at the end.")
#     args = ap.parse_args()
#
#     makes = unique_keep_order([m.strip() for m in args.makes.split(",")])
#     years = parse_years(args.years)
#     if not makes or not years:
#         print("[error] Provide at least one make and one year.")
#         sys.exit(1)
#
#     db = load_db()
#     existing = { key_of(r) for r in db }
#
#     added = updated = 0
#     quota = args.limit if args.limit > 0 else float("inf")
#
#     for y in years:
#         for make in makes:
#             try:
#                 models = fetch_models_for_make_year(make, y)
#             except Exception as e:
#                 print(f"[warn] fetch failed for {make} {y}: {e}")
#                 continue
#
#             for model in models:
#                 if quota <= 0:
#                     break
#
#                 # Build the record and refine if desired
#                 rec = classify(make, model)
#
#                 # If many attrs are missing, try AI hook (optional)
#                 if args.use_ai:
#                     rec = ai_refine(rec, provider=os.environ.get("AI_PROVIDER"))
#
#                 k = key_of(rec)
#                 if k in existing:
#                     # try to merge if we can improve fields
#                     idx = next(i for i, r in enumerate(db) if key_of(r) == k)
#                     merged = merge_records(db[idx], rec)
#                     if merged != db[idx]:
#                         db[idx] = merged
#                         updated += 1
#                 else:
#                     db.append(rec)
#                     existing.add(k)
#                     added += 1
#
#                 quota -= 1
#                 if quota <= 0:
#                     break
#
#             time.sleep(args.sleep)
#         if quota <= 0: break
#
#     save_db(db)
#     print(f"Done. Added: {added}, Updated: {updated}. DB size: {len(db)}")
#
#     if args.print_summary and db:
#         print("\nSample records:")
#         for rec in db[: min(8, len(db))]:
#             print(f"  - {rec['make']} {rec['model']} [{rec.get('body')},{rec.get('size')},{rec.get('fuel')},{rec.get('drive')}, rows={rec.get('rows')}, luxury={rec.get('luxury')}, pickup_size={rec.get('pickup_size')}]")
#
# if __name__ == "__main__":
#     main()


#!/usr/bin/env python3
"""
fetch_and_add_cars_web.py
Pulls real car models from NHTSA vPIC and adds them to cars_db.json
with the same structure your game expects.

Dedup policy:
- Strictly SKIPS cars that already exist (default), using a robust canonical key:
  make/model lowercased with punctuation/whitespace removed, so 'F150' == 'F-150'.
- If you pass --update-existing, the script MERGES new attributes into existing rows.

Usage examples:
  python fetch_and_add_cars_web.py --makes Toyota,Honda --years 2018-2025 --print-summary
  python fetch_and_add_cars_web.py --makes BMW,Mercedes-Benz,Audi --years 2016-2025 --limit 200 --print-summary
  python fetch_and_add_cars_web.py --makes Ford --years 2015-2025 --update-existing --print-summary
"""

import argparse, json, os, sys, time, re
from typing import Any, Dict, List, Optional, Tuple
import requests

DB_FILE = os.path.join(os.path.dirname(__file__), "cars_db.json")

VPIC_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMakeYear/make/{make}/modelyear/{year}?format=json"

# ------------------------------- CLI -------------------------------

def parse_years(s: str) -> List[int]:
    s = s.strip()
    if "-" in s:
        a, b = s.split("-", 1)
        a, b = int(a), int(b)
        lo, hi = min(a, b), max(a, b)
        return [y for y in range(lo, hi + 1)]
    return [int(x) for x in s.split(",") if x.strip().isdigit()]

def unique_keep_order(xs: List[str]) -> List[str]:
    seen, out = set(), []
    for x in xs:
        k = x.strip()
        if not k: continue
        lk = k.lower()
        if lk in seen: continue
        seen.add(lk); out.append(k)
    return out

# -------------------------- DB helpers -----------------------------

def load_db() -> List[Dict[str, Any]]:
    if not os.path.exists(DB_FILE):
        return []
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(db: List[Dict[str, Any]]) -> None:
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2, ensure_ascii=False)

# canonical key helpers (for robust dedupe)
MAKE_SPECIAL = {
    "bmw": "BMW", "gmc": "GMC", "ram": "Ram", "mini": "MINI"
}
MAKE_ALIASES = {
    "mercedes benz": "Mercedes-Benz",
    "vw": "Volkswagen",
    "landrover": "Land Rover",
    "chevy": "Chevrolet"
}

def _canon_vis(s: str) -> str:
    """Readable canonicalized string for storage (nice casing)."""
    base = " ".join(s.strip().split())
    low = base.lower().replace("-", " ").replace(".", "").replace("&", "and")
    low = re.sub(r"\s+", " ", low)
    if low in MAKE_ALIASES:
        return MAKE_ALIASES[low]
    if low in MAKE_SPECIAL:
        return MAKE_SPECIAL[low]
    # Title case fallback
    return base.title()

def _canon_key(s: str) -> str:
    """Key used for dedupe: lowercase alphanumerics only."""
    return re.sub(r"[^a-z0-9]+", "", s.lower())

def key_of(rec: Dict[str, Any]) -> Tuple[str, str]:
    return _canon_key(rec["make"]), _canon_key(rec["model"])

def merge_records(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(old)
    for k in ["body","size","fuel","drive","rows","luxury","pickup_size"]:
        v = new.get(k, None)
        if v not in (None, "", []):
            out[k] = v
    return out

# --------------------- vPIC fetch (web) ----------------------------

def fetch_models_for_make_year(make: str, year: int, timeout: float = 20.0) -> List[str]:
    """Returns model names for a make+year from the NHTSA vPIC API (JSON)."""
    url = VPIC_URL.format(make=requests.utils.quote(make), year=year)
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    out = []
    for row in data.get("Results", []):
        m = (row.get("Model_Name") or "").strip()
        if m:
            out.append(m)
    return out

# ---------------- Attribute inference (rules) ----------------------

LUXURY_MAKES = {
    "acura","alfa romeo","audi","bmw","cadillac","genesis","infiniti","jaguar","land rover",
    "lexus","lincoln","maserati","mercedes-benz","porsche","volvo"
}

HARD_BODY = {
    "rav4":"suv","cr-v":"suv","forester":"suv","rogue":"suv","cx-5":"suv","model y":"suv",
    "highlander":"suv","explorer":"suv","telluride":"suv","pilot":"suv","grand cherokee":"suv","wrangler":"suv","4runner":"suv","atlas":"suv","outback":"wagon",
    "tahoe":"suv","expedition":"suv","suburban":"suv",
    "f-150":"pickup","silverado 1500":"pickup","sierra 1500":"pickup","ram 1500":"pickup","tundra":"pickup",
    "ranger":"pickup","tacoma":"pickup","colorado":"pickup","frontier":"pickup","maverick":"pickup",
    "sienna":"minivan","odyssey":"minivan","pacifica":"minivan","carnival":"minivan",
    "camry":"sedan","accord":"sedan","altima":"sedan","sonata":"sedan","k5":"sedan","legacy":"sedan",
    "corolla":"sedan","civic":"sedan","elantra":"sedan","sentra":"sedan","mazda 3":"sedan","3 series":"sedan","a4":"sedan","c-class":"sedan","es":"sedan",
    "model 3":"sedan","ioniq 6":"sedan",
    "mustang":"sports","corvette":"sports","mx-5 miata":"sports","gr86":"sports","brz":"sports","supra":"sports","911":"sports","challenger":"sports","charger":"sedan"
}

HARD_SIZE = {
    "rav4":"compact","cr-v":"compact","forester":"compact","rogue":"compact","cx-5":"compact","model y":"compact","outback":"midsize",
    "highlander":"midsize","explorer":"midsize","telluride":"midsize","pilot":"midsize","grand cherokee":"midsize","wrangler":"midsize","4runner":"midsize","atlas":"midsize",
    "tahoe":"fullsize","expedition":"fullsize","suburban":"fullsize",
    "f-150":"fullsize","silverado 1500":"fullsize","sierra 1500":"fullsize","ram 1500":"fullsize","tundra":"fullsize",
    "ranger":"midsize","tacoma":"midsize","colorado":"midsize","frontier":"midsize","maverick":"compact",
    "camry":"midsize","accord":"midsize","altima":"midsize","sonata":"midsize","k5":"midsize","legacy":"midsize",
    "corolla":"compact","civic":"compact","sentra":"compact","elantra":"compact","mazda 3":"compact","3 series":"compact","a4":"compact","c-class":"compact","es":"midsize",
    "model 3":"compact","ioniq 6":"midsize",
    "mustang":"midsize","corvette":"midsize","mx-5 miata":"subcompact","gr86":"subcompact","brz":"subcompact","supra":"midsize","911":"midsize"
}

PICKUP_SIZE_BY_MODEL = {
    "f-150":"fullsize","silverado 1500":"fullsize","sierra 1500":"fullsize","ram 1500":"fullsize","tundra":"fullsize",
    "ranger":"midsize","tacoma":"midsize","colorado":"midsize","frontier":"midsize","maverick":"subcompact"
}

THREE_ROW_MODELS = {"highlander","explorer","telluride","pilot","tahoe","expedition","suburban","model x"}
EV_MODELS = {"model 3","model y","model x","ioniq 5","ioniq 6","ev6","ev9","mustang mach-e","bolt ev","leaf","air","r1t","r1s"}
HYBRID_HINTS = {"hybrid","phev","prime"}

def looks_like_ev(make: str, model: str) -> bool:
    if make.lower() == "tesla": return True
    ml = model.lower()
    return (ml in EV_MODELS) or (" ev" in " " + ml)  # quick-and-safe hint

def looks_like_hybrid(model: str) -> bool:
    ml = model.lower()
    return any(tok in ml for tok in HYBRID_HINTS)

def infer_body(model: str) -> Optional[str]:
    return HARD_BODY.get(model.lower())

def infer_size(model: str) -> Optional[str]:
    return HARD_SIZE.get(model.lower())

def infer_pickup_size(model: str) -> Optional[str]:
    return PICKUP_SIZE_BY_MODEL.get(model.lower())

def default_drive(body: Optional[str], make: str, model: str) -> Optional[str]:
    ml = model.lower()
    if body == "pickup": return "rwd"
    if body == "suv": return "awd"
    if body == "sports": return "rwd"
    if make.lower() in {"bmw","mercedes-benz"}: return "rwd"
    if "quattro" in ml: return "awd"
    if "awd" in ml: return "awd"
    return "fwd"

def infer_rows(body: Optional[str], model: str) -> Optional[int]:
    if model.lower() in THREE_ROW_MODELS: return 3
    if body in {"minivan","suv"}: return 2
    return 2

def is_luxury_make(make: str) -> Optional[bool]:
    return make.lower() in LUXURY_MAKES

def classify(make: str, model: str) -> Dict[str, Any]:
    make_vis = _canon_vis(make)
    model_vis = " ".join(model.strip().split())
    body = infer_body(model_vis)
    size = infer_size(model_vis)
    # Fuel
    if looks_like_ev(make_vis, model_vis):
        fuel = "EV"
    elif looks_like_hybrid(model_vis):
        fuel = "Hybrid"
    else:
        fuel = "ICE"
    drive = (default_drive(body, make_vis, model_vis) or "").upper() or None
    rows = infer_rows(body, model_vis)
    luxury = is_luxury_make(make_vis)
    pickup_size = infer_pickup_size(model_vis) if body == "pickup" else None
    return {
        "make": make_vis,
        "model": model_vis,
        "body": body,
        "size": size,
        "fuel": fuel,          # 'ICE' / 'Hybrid' / 'EV'
        "drive": drive,        # FWD/RWD/AWD/4WD or None
        "rows": rows,          # 2/3 or None
        "luxury": luxury,      # True/False or None
        "pickup_size": pickup_size
    }

# ---------------- Optional AI refinement (stub) --------------------

def ai_refine(attrs: Dict[str, Any], provider: Optional[str] = None) -> Dict[str, Any]:
    # Place your LLM call here if desired; otherwise return attrs unchanged.
    return attrs

# ------------------------------- MAIN ------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--makes", type=str, default="Toyota,Honda,Ford,Chevrolet,Nissan,Hyundai,Kia,Subaru,Tesla,Jeep,BMW,Mercedes-Benz,Audi,Volkswagen,Volvo,Mazda,GMC,Ram,Dodge,Chrysler,Lexus,Acura,Infiniti,Cadillac,Lincoln,Porsche,Jaguar,Land Rover,Genesis",
                    help="Comma-separated list of makes to fetch.")
    ap.add_argument("--years", type=str, default="2016-2025", help="Year range or list, e.g. 2015-2025 or 2018,2020,2022.")
    ap.add_argument("--limit", type=int, default=0, help="Max number of new cars to add (0 = no cap).")
    ap.add_argument("--sleep", type=float, default=0.15, help="Delay between API calls (avoid rate limits).")
    ap.add_argument("--use-ai", action="store_true", help="Call ai_refine() hook to improve missing attributes.")
    ap.add_argument("--update-existing", action="store_true", help="Merge new attributes into existing rows instead of skipping.")
    ap.add_argument("--print-summary", action="store_true", help="Print DB size and sample at the end.")
    args = ap.parse_args()

    makes = unique_keep_order([m.strip() for m in args.makes.split(",")])
    years = parse_years(args.years)
    if not makes or not years:
        print("[error] Provide at least one make and one year.")
        sys.exit(1)

    db = load_db()

    # Build a fast index with canonical keys so we skip dupes reliably
    index: Dict[Tuple[str, str], int] = {}
    for i, r in enumerate(db):
        index[key_of(r)] = i

    added = updated = skipped = 0
    quota = args.limit if args.limit > 0 else float("inf")

    for y in years:
        for make in makes:
            try:
                models = fetch_models_for_make_year(make, y)
            except Exception as e:
                print(f"[warn] fetch failed for {make} {y}: {e}")
                continue

            for model in models:
                if quota <= 0:
                    break

                rec = classify(make, model)
                if args.use_ai:
                    rec = ai_refine(rec, provider=os.environ.get("AI_PROVIDER"))

                k = key_of(rec)
                if k in index:
                    # Already have this make+model (canonical) -> skip or update
                    if args.update_existing:
                        i = index[k]
                        merged = merge_records(db[i], rec)
                        if merged != db[i]:
                            db[i] = merged
                            updated += 1
                        else:
                            skipped += 1
                    else:
                        skipped += 1
                else:
                    db.append(rec)
                    index[k] = len(db) - 1
                    added += 1
                    quota -= 1
                    if quota <= 0:
                        break

            time.sleep(args.sleep)
        if quota <= 0:
            break

    save_db(db)
    print(f"Done. Added: {added}, Updated: {updated}, Skipped: {skipped}. DB size: {len(db)}")

    if args.print_summary and db:
        print("\nSample records:")
        for rec in db[: min(8, len(db))]:
            print(f"  - {rec['make']} {rec['model']} [{rec.get('body')},{rec.get('size')},{rec.get('fuel')},{rec.get('drive')}, rows={rec.get('rows')}, luxury={rec.get('luxury')}, pickup_size={rec.get('pickup_size')}]")

if __name__ == "__main__":
    main()
