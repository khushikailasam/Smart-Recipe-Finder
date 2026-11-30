import re
from functools import lru_cache
from ingredient_matcher import canonicalize


REFINED_ALIASES = {
    "zucchinis": "zucchini",
    "fettuccini": "fettuccine",
    "fettuccini pasta": "fettuccine",
    "fettuccine pasta": "fettuccine",
    "dry fettuccine pasta": "fettuccine",
    "dried fettuccine pasta": "fettuccine",
    "dry spaghetti": "spaghetti",
    "dried spaghetti": "spaghetti",
    "dry penne pasta": "penne",
    "sweet potatoes": "sweet potato",
    "italian sausage links": "italian sausage",
    "hot italian sausage links": "hot italian sausage",
    "links hot italian sausage links": "hot italian sausage",
    "links italian sausage links": "italian sausage",
    "cucumbers": "cucumber",
    "eggplants": "eggplant",
    "chicken thighs": "chicken thigh",
    "chicken breasts": "chicken breast"
}


@lru_cache(maxsize=100000)
def refine_ingredient(raw):

    text = canonicalize(raw)

    if not text:
        return ""

    patterns = [
        r"\bjulienned\b",
        r"\bthinly sliced\b",
        r"\broughly chopped\b",
        r"\bcut lengthwise\b",
        r"\brinsed\b",
        r"\btrimmed\b",
        r"\bdrained\b",
        r"\bseeded\b",
        r"\bdeseeded\b",
        r"\bdeveined\b",
        r"^pinch\s+(?:of\s+)?",
        r"^links?\s+",
        r"\blinks?$"
    ]

    for pattern in patterns:
        text = re.sub(pattern, " ", text)

    text = re.sub(r"\s+", " ", text).strip()

    text = REFINED_ALIASES.get(text, text)

    return text


def title_normalize(title):

    title = title.lower()

    title = re.sub(
        r"[^a-z0-9\s]",
        " ",
        title
    )

    title = re.sub(
        r"\bfettuccini\b",
        "fettuccine",
        title
    )

    title = re.sub(
        r"\bzucchinis\b",
        "zucchini",
        title
    )

    return " ".join(title.split())


TITLE_VARIANTS = {
    "fettuccine": {"fettuccine"},
    "hot italian sausage": {"italian sausage"},
    "italian sausage": {"italian sausage"},
    "chicken breast": {"chicken"},
    "chicken thigh": {"chicken"},
    "ground beef": {"beef"},
    "seashell pasta": {"shells"},
    "cocoa powder": {"chocolate"},
    "unsweetened cocoa powder": {"chocolate"},
    "all-purpose flour": {"flour"},
    "green beans": {"green beans"},
    "sweet potato": {"sweet potato", "sweet potatoes"},
    "zucchini": {"zucchini"},
    "yuca": {"yuca", "cassava"}
}


def title_match(ingredient, title):

    ingredient = refine_ingredient(ingredient)
    title = title_normalize(title)

    if not ingredient:
        return False

    variants = {ingredient}

    variants.update(
        TITLE_VARIANTS.get(ingredient, set())
    )

    for variant in variants:

        variant = title_normalize(variant)

        pattern = (
            r"\b"
            + re.escape(variant)
            + r"(?:s|es)?\b"
        )

        if re.search(pattern, title):
            return True

    return False


if __name__ == "__main__":

    tests = [
        ("zucchini julienned", "zucchini"),
        ("zucchinis", "zucchini"),
        ("dry fettuccine pasta", "fettuccine"),
        ("fettuccini pasta", "fettuccine"),
        (
            "links hot italian sausage links",
            "hot italian sausage"
        ),
        ("pinch cayenne pepper", "cayenne pepper"),
        ("sweet potatoes", "sweet potato"),
        ("cucumbers", "cucumber"),
        ("green beans rinsed and trimmed", "green beans"),
        ("garlic powder", "garlic powder"),
        ("tomato sauce", "tomato sauce"),
        ("coconut milk", "coconut milk"),
        ("rice vinegar", "rice vinegar"),
        ("dried tomatoes", "dried tomatoes"),
        ("sweet potato", "sweet potato")
    ]

    passed = 0

    print("=" * 60)
    print("INGREDIENT REFINEMENT TEST")
    print("=" * 60)

    for raw, expected in tests:

        result = refine_ingredient(raw)

        success = result == expected

        passed += success

        print("\nOriginal:", raw)
        print("Refined:", result)
        print("Expected:", expected)
        print("Passed:", success)

    print("\n" + "=" * 60)
    print("REFINEMENT SUMMARY")
    print("=" * 60)

    print("Total tests:", len(tests))
    print("Passed:", passed)
    print("Failed:", len(tests) - passed)

    title_tests = [
        (
            "dry fettuccine pasta",
            "Fettuccini with Zucchini"
        ),
        (
            "zucchini julienned",
            "Fettuccini with Zucchini"
        ),
        (
            "links hot italian sausage links",
            "Evelyn's Spicy Italian Sausage and Zucchini"
        ),
        (
            "zucchinis",
            "Evelyn's Spicy Italian Sausage and Zucchini"
        ),
        (
            "cocoa powder",
            "Chocolate Cake"
        )
    ]

    print("\n" + "=" * 60)
    print("TITLE MATCHING TEST")
    print("=" * 60)

    for ingredient, title in title_tests:

        print("\nRecipe:", title)
        print("Ingredient:", ingredient)
        print("Title match:", title_match(ingredient, title))

    print("\nRefinement test completed.")