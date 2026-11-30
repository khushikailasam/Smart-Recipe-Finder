import re
from functools import lru_cache
from ingredient_normalizer import normalize_ingredient


ALIASES = {
    "tomatoes": "tomato",
    "onions": "onion",
    "potatoes": "potato",
    "sweet potatoes": "sweet potato",
    "carrots": "carrot",
    "mushrooms": "mushroom",
    "eggs": "egg",
    "pears": "pear",
    "apples": "apple",
    "bananas": "banana",
    "strawberries": "strawberry",
    "cucumbers": "cucumber",
    "lemons": "lemon",
    "limes": "lime",
    "bell peppers": "bell pepper",
    "green onions": "green onion",
    "scallions": "green onion",
    "spring onions": "green onion",
    "scallion": "green onion",
    "spring onion": "green onion",
    "garbanzo beans": "chickpeas",
    "garbanzo bean": "chickpeas",
    "chickpea": "chickpeas",
    "aubergine": "eggplant",
    "courgette": "zucchini",
    "capsicum": "bell pepper",
    "coriander leaves": "cilantro",
    "cassava": "yuca",
    "manioc": "yuca",
    "ground black pepper": "black pepper",
    "black pepper ground": "black pepper",
    "extra virgin olive oil": "extra-virgin olive oil",
    "evoo": "extra-virgin olive oil",
    "all purpose flour": "all-purpose flour",
    "plain flour": "all-purpose flour",
    "icing sugar": "powdered sugar",
    "confectioners sugar": "powdered sugar"
}


PREPARATION_PATTERNS = [
    r"\band\s+cut\b.*$",
    r"\bcut\s+(?:in|into)\b.*$",
    r"\band\s+lengthwise\b.*$",
    r"\brinsed\s+and\s+trimmed\b",
    r"\brinsed\s+and\s+drained\b",
    r"\bwashed\s+and\s+drained\b",
    r"\bwashed\s+and\s+trimmed\b",
    r"\bdrained\s+and\s+rinsed\b",
    r"\bseeds\s+removed\b",
    r"\bstems\s+removed\b",
    r"\bdivided\b",
    r"\broom temperature\b",
    r"\b\d+\s+\d+\s+palmful\b",
    r"\b\d+\s+palmful\b"
]


COMPATIBLE_VARIANTS = {
    "olive oil": {
        "extra-virgin olive oil",
        "virgin olive oil"
    },
    "salt": {
        "kosher salt",
        "sea salt",
        "table salt"
    },
    "sugar": {
        "white sugar",
        "granulated sugar"
    },
    "butter": {
        "unsalted butter",
        "salted butter"
    }
}


@lru_cache(maxsize=100000)
def canonicalize(ingredient):

    if not isinstance(ingredient, str):
        return ""

    text = normalize_ingredient(ingredient)

    text = re.sub(
        r"^(?:bags?|boxes?|containers?)\s+",
        "",
        text
    )

    for pattern in PREPARATION_PATTERNS:

        text = re.sub(
            pattern,
            " ",
            text
        )

    text = re.sub(
        r"^(?:ripe|overripe)\s+",
        "",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    return ALIASES.get(text, text)


def match_ingredient(available, required):

    available = canonicalize(available)
    required = canonicalize(required)

    if not available or not required:

        return {
            "matched": False,
            "match_type": "none",
            "score": 0.0
        }

    if available == required:

        return {
            "matched": True,
            "match_type": "canonical_exact",
            "score": 1.0
        }

    for base, variants in COMPATIBLE_VARIANTS.items():

        family = variants | {base}

        if available in family and required in family:

            return {
                "matched": False,
                "match_type": "compatible_variant",
                "score": 0.85
            }

    return {
        "matched": False,
        "match_type": "none",
        "score": 0.0
    }


if __name__ == "__main__":

    test_cases = [
        ("olive oil", "extra-virgin olive oil"),
        ("mushroom", "mushrooms"),
        ("black pepper", "ground black pepper"),
        ("pear", "4 ripe pears"),
        ("green beans", "green beans rinsed and trimmed"),
        ("chickpeas", "garbanzo beans"),
        ("yuca", "yuca and lengthwise"),
        ("potato", "sweet potato"),
        ("garlic", "garlic powder"),
        ("onion", "green onion"),
        ("butter", "unsalted butter"),
        ("salt", "kosher salt"),
        ("sugar", "granulated sugar"),
        ("chicken", "beef"),
        ("milk", "coconut milk"),
        ("tomato", "tomato sauce"),
        ("rice", "rice vinegar"),
        ("cassava", "yuca"),
        ("all-purpose flour", "plain flour"),
        ("paprika", "paprika 1 2 palmful")
    ]

    exact = 0
    compatible = 0
    unmatched = 0

    print("=" * 60)
    print("ENHANCED INGREDIENT MATCHING TEST")
    print("=" * 60)

    for available, required in test_cases:

        result = match_ingredient(
            available,
            required
        )

        print("\nAvailable:", available)
        print("Required:", required)

        print(
            "Canonical available:",
            canonicalize(available)
        )

        print(
            "Canonical required:",
            canonicalize(required)
        )

        print("Match type:", result["match_type"])
        print("Score:", result["score"])

        if result["match_type"] == "canonical_exact":
            exact += 1

        elif result["match_type"] == "compatible_variant":
            compatible += 1

        else:
            unmatched += 1

    print("\n" + "=" * 60)
    print("MATCHING TEST SUMMARY")
    print("=" * 60)

    print("Total test cases:", len(test_cases))
    print("Canonical exact matches:", exact)
    print("Compatible variants:", compatible)
    print("Unmatched pairs:", unmatched)

    print("\nIngredient matching test completed.")