from ingredient_matcher import (
    canonicalize,
    match_ingredient
)


SUBSTITUTIONS = {
    "lemon juice": {
        "lime juice": (
            0.90,
            "Provides similar acidity with a different flavor"
        )
    },

    "lime juice": {
        "lemon juice": (
            0.90,
            "Provides similar citrus acidity"
        )
    },

    "olive oil": {
        "vegetable oil": (
            0.85,
            "Alternative cooking oil for suitable recipes"
        ),
        "canola oil": (
            0.85,
            "Neutral cooking oil alternative"
        ),
        "butter": (
            0.75,
            "Possible cooking fat alternative; contains dairy"
        )
    },

    "vegetable oil": {
        "canola oil": (
            0.95,
            "Similar neutral cooking oil"
        ),
        "sunflower oil": (
            0.90,
            "Alternative neutral cooking oil"
        ),
        "olive oil": (
            0.85,
            "Alternative oil with a stronger flavor"
        )
    },

    "butter": {
        "margarine": (
            0.80,
            "Possible alternative depending on composition"
        )
    },

    "sour cream": {
        "greek yogurt": (
            0.85,
            "Similar creamy texture and acidity"
        ),
        "plain yogurt": (
            0.75,
            "Similar acidity but thinner consistency"
        )
    },

    "greek yogurt": {
        "plain yogurt": (
            0.80,
            "Similar flavor but thinner consistency"
        )
    },

    "heavy cream": {
        "half-and-half": (
            0.70,
            "Lower-fat alternative for some sauces and soups"
        )
    },

    "parsley": {
        "cilantro": (
            0.70,
            "Alternative fresh herb with a different flavor"
        )
    },

    "cilantro": {
        "parsley": (
            0.70,
            "Alternative fresh herb with a milder flavor"
        )
    },

    "tofu": {
        "paneer": (
            0.75,
            "Similar firm texture; contains dairy and is not vegan"
        )
    },

    "paneer": {
        "tofu": (
            0.80,
            "Plant-based alternative with a similar shape"
        )
    },

    "spaghetti": {
        "penne": (
            0.90,
            "Alternative pasta shape"
        ),
        "macaroni": (
            0.85,
            "Alternative pasta shape"
        )
    },

    "penne": {
        "spaghetti": (
            0.90,
            "Alternative pasta shape"
        ),
        "macaroni": (
            0.90,
            "Alternative short pasta shape"
        )
    },

    "seashell pasta": {
        "penne": (
            0.90,
            "Alternative short pasta"
        ),
        "macaroni": (
            0.90,
            "Alternative short pasta"
        )
    },

    "green onion": {
        "chives": (
            0.75,
            "Similar mild onion flavor"
        )
    },

    "shallot": {
        "onion": (
            0.80,
            "Similar flavor with different intensity"
        )
    },

    "white wine vinegar": {
        "apple cider vinegar": (
            0.85,
            "Alternative acidic ingredient"
        )
    },

    "apple cider vinegar": {
        "white wine vinegar": (
            0.85,
            "Alternative vinegar with similar acidity"
        )
    },

    "walnuts": {
        "pecans": (
            0.85,
            "Similar nut texture; both are tree nuts"
        )
    },

    "pecans": {
        "walnuts": (
            0.85,
            "Similar nut texture; both are tree nuts"
        )
    }
}


def find_substitution(
    required,
    available_ingredients
):

    required = canonicalize(required)

    available = {
        canonicalize(item)
        for item in available_ingredients
        if item
    }

    available.discard("")

    if not required:

        return {
            "required": required,
            "available": None,
            "match_type": "missing",
            "score": 0.0,
            "reason": "Unrecognized required ingredient"
        }

    if required in available:

        return {
            "required": required,
            "available": required,
            "match_type": "exact",
            "score": 1.0,
            "reason": "Required ingredient is available"
        }

    candidates = []

    for item in sorted(available):

        result = match_ingredient(
            item,
            required
        )

        if result["match_type"] == "compatible_variant":

            candidates.append({
                "required": required,
                "available": item,
                "match_type": "compatible_variant",
                "score": result["score"],
                "reason": (
                    "Related ingredient variant; "
                    "recipe-specific checks required"
                )
            })

    alternatives = SUBSTITUTIONS.get(
        required,
        {}
    )

    for item in sorted(available):

        if item in alternatives:

            score, reason = alternatives[item]

            candidates.append({
                "required": required,
                "available": item,
                "match_type": "substitution",
                "score": score,
                "reason": reason
            })

    if candidates:

        candidates.sort(
            key=lambda item: (
                -item["score"],
                item["available"]
            )
        )

        return candidates[0]

    return {
        "required": required,
        "available": None,
        "match_type": "missing",
        "score": 0.0,
        "reason": "No approved alternative found"
    }


if __name__ == "__main__":

    test_cases = [
        ("lemon juice", ["lime juice"]),
        ("lime juice", ["lemon juice"]),
        ("olive oil", ["vegetable oil"]),
        ("olive oil", ["olive oil", "butter"]),
        ("sour cream", ["greek yogurt"]),
        ("parsley", ["cilantro"]),
        ("tofu", ["paneer"]),
        ("paneer", ["tofu"]),
        ("spaghetti", ["penne"]),
        ("seashell pasta", ["macaroni"]),
        ("heavy cream", ["half-and-half"]),
        ("butter", ["unsalted butter"]),
        ("salt", ["kosher salt"]),
        ("chicken", ["onion", "garlic"]),
        ("beef", ["tomato", "rice"]),
        ("garlic", ["garlic powder"]),
        ("milk", ["coconut milk"]),
        ("rice", ["rice vinegar"]),
        ("potato", ["sweet potato"]),
        ("tomato", ["tomato"])
    ]

    counts = {
        "exact": 0,
        "compatible_variant": 0,
        "substitution": 0,
        "missing": 0
    }

    print("=" * 60)
    print("INGREDIENT SUBSTITUTION ENGINE TEST")
    print("=" * 60)

    for required, available in test_cases:

        result = find_substitution(
            required,
            available
        )

        counts[result["match_type"]] += 1

        print("\nRequired:", required)

        print(
            "Available:",
            ", ".join(available)
        )

        print(
            "Selected ingredient:",
            result["available"] or "None"
        )

        print(
            "Match type:",
            result["match_type"]
        )

        print("Score:", result["score"])

        print("Reason:", result["reason"])

    print("\n" + "=" * 60)
    print("SUBSTITUTION TEST SUMMARY")
    print("=" * 60)

    print("Total test cases:", len(test_cases))

    print("Exact matches:", counts["exact"])

    print(
        "Compatible variants:",
        counts["compatible_variant"]
    )

    print(
        "Substitutions found:",
        counts["substitution"]
    )

    print(
        "Missing ingredients:",
        counts["missing"]
    )

    print("\nSubstitution engine test completed.")