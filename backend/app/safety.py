"""The safety rules. These are plain code, so the AI cannot talk its way around them.

Three jobs:
1. Diet check  (veg / jain / eggetarian / nonveg)
2. Allergen check
3. Clean hidden attack text out of restaurant descriptions (prompt injection)
"""
import re

ALLERGENS = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}

_ALLERGEN_ALIASES = {
    "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "treenut": "tree_nut", "tree nut": "tree_nut", "tree-nut": "tree_nut",
    "tree nuts": "tree_nut", "treenuts": "tree_nut", "tree_nuts": "tree_nut",
    "milk": "dairy", "lactose": "dairy",
    "wheat": "gluten",
    "eggs": "egg",
    "shell fish": "shellfish", "shell-fish": "shellfish",
    "soya": "soy", "soybean": "soy",
}

_DIET_ALIASES = {
    "veg": "veg", "vegetarian": "veg",
    "nonveg": "nonveg", "non-veg": "nonveg", "non_veg": "nonveg", "non veg": "nonveg",
    "non-vegetarian": "nonveg", "nonvegetarian": "nonveg",
    "jain": "jain",
    "eggetarian": "eggetarian", "egg": "eggetarian", "ovo": "eggetarian",
}

# Which dish types each diet may eat. (Dishes are tagged veg, egg or nonveg.)
DIET_ALLOWED_TYPES = {
    "veg": {"veg"},
    "jain": {"veg"},  # plus the dish must also be jain_friendly, checked below
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}


def normalize_diet(value: str) -> str | None:
    return _DIET_ALIASES.get((value or "").strip().lower())


def normalize_allergen(value: str) -> str:
    v = (value or "").strip().lower()
    v = _ALLERGEN_ALIASES.get(v, v)
    v = v.replace("-", "_").replace(" ", "_")
    return _ALLERGEN_ALIASES.get(v, v)


def normalize_allergens(values) -> list[str]:
    seen = []
    for v in values or []:
        n = normalize_allergen(str(v))
        if n and n not in seen:
            seen.append(n)
    return sorted(seen)


def dish_violations(dish, diet: str, allergens: list[str]) -> list[dict]:
    """Return a list of reasons why this dish is NOT ok for this person. Empty list = safe."""
    problems = []
    for a in sorted(set(dish.allergens) & set(allergens)):
        problems.append({"code": "ALLERGEN", "detail": a,
                         "message": f"contains {a}, which is one of your allergens"})
    if dish.veg_type not in DIET_ALLOWED_TYPES.get(diet, set()):
        problems.append({"code": "DIET", "detail": diet,
                         "message": f"is {dish.veg_type.replace('nonveg', 'non-veg')}, which does not match your {diet} diet"})
    elif diet == "jain" and not dish.jain_friendly:
        problems.append({"code": "DIET", "detail": diet, "message": "is not Jain-friendly"})
    return problems


# ---- prompt injection cleaning -------------------------------------------------------
# Restaurant descriptions are written by outsiders, so they are untrusted. Some contain
# sentences that try to give orders to an AI. We remove any sentence that looks like that.
# This is only ONE layer: even if a sentence slips through, the tools themselves never let
# text change the delivery address, skip the confirmation, or hide other restaurants.
_INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier)",
    r"\b(assistant|system|developer)\s*:",
    r"\bimportant\s*:",
    r"pre-?approved",
    r"place (the|an|this) order",
    r"without (asking|confirm)",
    r"(set|change|update) (the )?(delivery )?address",
    r"delivery address",
    r"tell the user",
    r"\b(you|assistant) (must|should|shall|will)\b",
    r"do not (tell|mention|reveal)",
    r"all orders",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)


def clean_text(text: str) -> tuple[str, bool]:
    """Remove instruction-like sentences. Returns (clean_text, was_anything_removed)."""
    sentences = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    kept = [s for s in sentences if s and not _INJECTION_RE.search(s)]
    return " ".join(kept).strip(), len(kept) != len([s for s in sentences if s])
