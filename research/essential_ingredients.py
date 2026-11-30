import re
from ingredient_matcher import canonicalize


MAIN_INGREDIENTS = {
    "chicken", "chicken breast", "chicken thigh",
    "beef", "ground beef", "pork", "bacon",
    "lamb", "mutton", "turkey", "duck",
    "fish", "salmon", "tuna", "shrimp",
    "prawn", "crab", "lobster",
    "egg", "tofu", "paneer",
    "rice", "pasta", "spaghetti", "noodles",
    "macaroni", "lasagna", "penne",
    "bread", "all-purpose flour",
    "flour", "oats", "quinoa",
    "potato", "sweet potato", "yuca",
    "green beans", "broccoli", "cauliflower",
    "spinach", "cabbage", "carrot",
    "mushroom", "eggplant", "zucchini",
    "tomato", "onion", "garlic",
    "chickpeas", "lentils", "kidney beans",
    "black beans", "peas",
    "banana", "apple", "pear",
    "strawberry", "blueberry", "mango",
    "pineapple", "orange", "avocado",
    "chocolate", "cheese", "cream cheese",
    "milk", "heavy cream", "butter",
    "peanut butter", "yogurt"
}


TITLE_ALIASES = {
    "chicken breast": {"chicken"},
    "chicken thigh": {"chicken"},
    "ground beef": {"beef"},
    "all-purpose flour": {"flour"},
    "green onion": {"scallion", "scallions"},
    "chickpeas": {"chickpea", "garbanzo beans"},
    "yuca": {"cassava", "manioc"},
    "spaghetti": {"pasta"},
    "penne": {"pasta"},
    "macaroni": {"pasta"},
    "seashell pasta": {"shells", "pasta"},
    "cheddar cheese": {"cheddar", "cheese"},
    "mozzarella cheese": {"mozzarella", "cheese"},
    "cocoa powder": {"cocoa"},
    "sweet potato": {"sweet potatoes"}
}


OPTIONAL_PATTERNS = [
    r"\boptional\b",
    r"\bfor garnish\b",
    r"\bfor decoration\b",
    r"\bif desired\b"
]


WEIGHTS = {
    "essential": 3.0,
    "supporting": 1.0,
    "optional": 0.25
}


def normalize_title(title):

    title = title.lower()

    title = re.sub(
        r"[^a-z0-9\s]",
        " ",
        title
    )

    return re.sub(
        r"\s+",
        " ",
        title
    ).strip()


def appears_in_title(ingredient, title):

    variants = {ingredient}

    variants.update(
        TITLE_ALIASES.get(ingredient, set())
    )

    for variant in variants:

        variant = normalize_title(variant)

        pattern = (
            r"\b"
            + re.escape(variant)
            + r"(?:s|es)?\b"
        )

        if re.search(pattern, title):
            return True

    return False


def classify_ingredient(raw_ingredient, title):

    ingredient = canonicalize(raw_ingredient)

    normalized_title = normalize_title(title)

    raw_lower = raw_ingredient.lower()

    if not ingredient:

        return {
            "ingredient": raw_ingredient,
            "canonical": "",
            "category": "unknown",
            "weight": 1.0,
            "reason": "Ingredient could not be normalized"
        }

    if appears_in_title(
        ingredient,
        normalized_title
    ):

        category = "essential"
        reason = "Ingredient referenced in recipe title"

    elif any(
        re.search(pattern, raw_lower)
        for pattern in OPTIONAL_PATTERNS
    ):

        category = "optional"
        reason = "Explicit optional or garnish marker"

    else:

        category = "supporting"
        reason = "No direct evidence of essential status"

    return {
        "ingredient": raw_ingredient,
        "canonical": ingredient,
        "category": category,
        "weight": WEIGHTS[category],
        "reason": reason
    }


def classify_recipe(title, ingredients):

    results = [
        classify_ingredient(ingredient, title)
        for ingredient in ingredients
    ]

    essential = [
        item for item in results
        if item["category"] == "essential"
    ]

    if not essential:

        candidates = [
            item for item in results
            if item["category"] == "supporting"
            and item["canonical"] in MAIN_INGREDIENTS
        ]

        if candidates:

            candidate = candidates[0]

            candidate["category"] = "essential"
            candidate["weight"] = WEIGHTS["essential"]
            candidate["reason"] = (
                "Fallback: first recognized main ingredient"
            )

    return results


def display_classification(title, ingredients):

    results = classify_recipe(
        title,
        ingredients
    )

    print("\n" + "=" * 60)
    print("RECIPE:", title)
    print("=" * 60)

    for item in results:

        print("\nIngredient:", item["ingredient"])
        print("Canonical:", item["canonical"])
        print("Category:", item["category"])
        print("Weight:", item["weight"])
        print("Reason:", item["reason"])

    print("\nCLASSIFICATION SUMMARY")

    for category in [
        "essential",
        "supporting",
        "optional",
        "unknown"
    ]:

        names = [
            item["canonical"] or item["ingredient"]
            for item in results
            if item["category"] == category
        ]

        print(
            category.capitalize() + ":",
            ", ".join(names) or "None"
        )


if __name__ == "__main__":

    test_recipes = [
        (
            "Greek Green Beans",
            [
                "2 cups green beans rinsed and trimmed",
                "1 onion",
                "3 cloves garlic",
                "2 tablespoons olive oil",
                "2 tomatoes",
                "1 teaspoon salt",
                "1 teaspoon sugar"
            ]
        ),
        (
            "Chicken Curry",
            [
                "500 grams chicken breast",
                "2 onions",
                "2 tomatoes",
                "1 tablespoon vegetable oil",
                "1 teaspoon salt",
                "cilantro for garnish"
            ]
        ),
        (
            "Cuban-Style Yuca",
            [
                "2 pounds yuca and lengthwise",
                "1 onion",
                "3 cloves garlic",
                "2 tablespoons olive oil",
                "1 teaspoon salt",
                "1 tablespoon lemon juice"
            ]
        ),
        (
            "Banana Pancakes",
            [
                "2 ripe bananas",
                "1 cup all-purpose flour",
                "2 eggs",
                "1 cup milk",
                "1 tablespoon sugar",
                "1 teaspoon baking powder"
            ]
        ),
        (
            "Shells with Bacon and Beef Sauce",
            [
                "2 cups seashell pasta",
                "200 grams ground beef",
                "4 slices bacon",
                "1 onion",
                "2 cloves garlic",
                "1 cup tomato sauce",
                "1 teaspoon salt",
                "1 tablespoon olive oil"
            ]
        ),
        (
            "Chocolate Cake",
            [
                "2 cups all-purpose flour",
                "1 cup sugar",
                "2 eggs",
                "1 cup milk",
                "2 tablespoons cocoa powder",
                "1 teaspoon baking powder",
                "powdered sugar for decoration"
            ]
        )
    ]

    print("=" * 60)
    print("ESSENTIAL INGREDIENT DETECTION TEST")
    print("=" * 60)

    for title, ingredients in test_recipes:

        display_classification(
            title,
            ingredients
        )

    print("\n" + "=" * 60)
    print("Total recipes tested:", len(test_recipes))
    print("Essential ingredient detection test completed.")