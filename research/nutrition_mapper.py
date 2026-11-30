import sqlite3
import re

from pathlib import Path
from functools import lru_cache

ROOT = Path(__file__).resolve().parent.parent

DB_FILE = ROOT / "data" / "nutrition.db"

VERIFIED_MAPPINGS = {
    "tomato": 170457,
    "onion": 170000,
    "garlic": 169230,
    "olive oil": 171413,
    "salt": 173468,
    "table salt": 173468,
    "egg": 171287,
    "whole egg": 171287,
    "unsalted butter": 173430,
    "whole milk": 171265
}

DESCRIPTION_MAPPINGS = {
    "potato": "Potatoes, flesh and skin, raw",
    "carrot": "Carrots, raw",
    "banana": "Bananas, raw",
    "apple": "Apples, raw, with skin",
    "cucumber": "Cucumber, with peel, raw",
    "spinach": "Spinach, raw",
    "broccoli": "Broccoli, raw",
    "zucchini": "Squash, summer, zucchini, includes skin, raw",
    "lemon juice": "Lemon juice, raw",
    "lime juice": "Lime juice, raw",
    "sugar": "Sugars, granulated",
    "granulated sugar": "Sugars, granulated",
    "brown sugar": "Sugars, brown",
    "butter": "Butter, salted",
    "black pepper": "Spices, pepper, black",
    "ground cinnamon": "Spices, cinnamon, ground",
    "paprika": "Spices, paprika",
    "dried oregano": "Spices, oregano, dried",
    "water": "Water, tap, drinking",
    "honey": "Honey",
    "all-purpose flour": "Wheat flour, white, all-purpose, enriched, bleached",
    "chicken breast": "Chicken, broilers or fryers, breast, meat only, raw",
    "rice": "Rice, white, long-grain, regular, raw, unenriched",
    "cooked rice": "Rice, white, long-grain, regular, cooked, unenriched",
    "cheddar cheese": "Cheese, cheddar",
    "mozzarella cheese": "Cheese, mozzarella, whole milk",
    "heavy cream": "Cream, fluid, heavy whipping",
    "vanilla extract": "Vanilla extract",
    "lemon": "Lemons, raw, without peel",
    "lime": "Limes, raw",
    "green beans": "Beans, snap, green, raw",
    "sweet potato": "Sweet potato, raw, unprepared",
    "cauliflower": "Cauliflower, raw",
    "mushroom": "Mushrooms, white, raw",
    "green onion": "Onions, spring or scallions (includes tops and bulb), raw",
    "parsley": "Parsley, fresh",
    "cilantro": "Coriander (cilantro) leaves, raw",
    "tomato paste": "Tomato products, canned, paste, without salt added",
    "sun-dried tomato": "Tomatoes, sun-dried",
    "breadcrumbs": "Bread crumbs, dry, grated, plain"
}

ALIASES = {
    "tomatoes": "tomato",
    "onions": "onion",
    "garlic cloves": "garlic",
    "eggs": "egg",
    "potatoes": "potato",
    "carrots": "carrot",
    "bananas": "banana",
    "apples": "apple",
    "cucumbers": "cucumber",
    "mushrooms": "mushroom",
    "lemons": "lemon",
    "limes": "lime",
    "sweet potatoes": "sweet potato",
    "scallions": "green onion",
    "spring onions": "green onion",
    "white sugar": "sugar",
    "all purpose flour": "all-purpose flour",
    "ground black pepper": "black pepper",
    "sun-dried tomatoes": "sun-dried tomato",
    "bread crumbs": "breadcrumbs"
}

ASSUMPTIONS = {
    "tomato": "Assumes raw red tomato",
    "onion": "Assumes raw onion",
    "garlic": "Assumes raw garlic",
    "egg": "Assumes raw whole chicken egg",
    "whole egg": "Assumes raw whole chicken egg",
    "salt": "Assumes table salt",
    "butter": "Assumes salted butter",
    "rice": "Assumes uncooked white long-grain rice",
    "chicken breast": "Assumes raw skinless breast meat",
    "mushroom": "Assumes raw white mushroom",
    "all-purpose flour": "Assumes enriched bleached wheat flour",
    "breadcrumbs": "Assumes plain dry breadcrumbs",
    "water": "Assumes drinking tap water"
}


def normalize_name(name):

    name = name.lower().strip()

    name = re.sub(r"\s+", " ", name)

    return ALIASES.get(name, name)


class NutritionMapper:

    def __init__(self):

        if not DB_FILE.exists():

            raise FileNotFoundError(DB_FILE)

        connection = sqlite3.connect(DB_FILE)

        connection.row_factory = sqlite3.Row

        try:

            rows = connection.execute("""
                SELECT *
                FROM nutrition_foods
            """).fetchall()

            self.foods = {
                row["fdc_id"]: dict(row)
                for row in rows
            }

        finally:

            connection.close()

        self.description_lookup = {}

        for food in self.foods.values():

            description = (
                food["description"].lower().strip()
            )

            self.description_lookup.setdefault(
                description, []
            ).append(food["fdc_id"])

        self.mapping = {}

        self.unresolved = {}

        for name, food_id in VERIFIED_MAPPINGS.items():

            if food_id in self.foods:

                self.mapping[name] = food_id

            else:

                self.unresolved[name] = str(food_id)

        for name, description in DESCRIPTION_MAPPINGS.items():

            ids = self.description_lookup.get(
                description.lower().strip(),
                []
            )

            if len(ids) == 1:

                self.mapping[name] = ids[0]

            else:

                self.unresolved[name] = description

        print("USDA foods loaded:", len(self.foods))

        print(
            "Controlled mappings:",
            len(self.mapping)
        )

        print(
            "Unresolved mappings:",
            len(self.unresolved)
        )


    @lru_cache(maxsize=10000)
    def lookup(self, ingredient):

        canonical = normalize_name(ingredient)

        food_id = self.mapping.get(canonical)

        if food_id is None:

            return None

        food = self.foods[food_id]

        return {
            "ingredient": canonical,
            "fdc_id": food_id,
            "description": food["description"],
            "calories": food["calories"],
            "protein": food["protein"],
            "carbohydrates": food["carbohydrates"],
            "fat": food["fat"],
            "fiber": food["fiber"],
            "sodium": food["sodium"],
            "assumption": ASSUMPTIONS.get(canonical),
            "source": "USDA SR Legacy"
        }


    def calculate_nutrition(self, ingredient, grams):

        if grams < 0:

            raise ValueError(
                "Ingredient mass cannot be negative"
            )

        food = self.lookup(ingredient)

        if food is None:

            return None

        factor = grams / 100

        result = {
            "ingredient": ingredient,
            "grams": grams,
            "fdc_id": food["fdc_id"],
            "description": food["description"],
            "assumption": food["assumption"]
        }

        nutrients = [
            "calories",
            "protein",
            "carbohydrates",
            "fat",
            "fiber",
            "sodium"
        ]

        for nutrient in nutrients:

            value = food[nutrient]

            result[nutrient] = (
                value * factor
                if value is not None
                else None
            )

        return result


if __name__ == "__main__":

    print("=" * 60)
    print("INGREDIENT TO USDA NUTRITION MAPPING")
    print("=" * 60)

    mapper = NutritionMapper()

    print("\n" + "=" * 60)
    print("CONTROLLED INGREDIENT MAPPING TEST")
    print("=" * 60)

    tests = [
        "tomato",
        "onion",
        "garlic",
        "olive oil",
        "salt",
        "egg",
        "butter",
        "unsalted butter",
        "whole milk",
        "rice",
        "cooked rice",
        "chicken breast",
        "potato",
        "carrot",
        "banana",
        "apple",
        "spinach",
        "broccoli",
        "sugar",
        "all-purpose flour",
        "black pepper",
        "lemon juice",
        "cheddar cheese",
        "heavy cream",
        "breadcrumbs",
        "unknown ingredient",
        "garlic bread",
        "tomato ketchup"
    ]

    mapped = 0

    for ingredient in tests:

        result = mapper.lookup(ingredient)

        print("\nIngredient:", ingredient)

        if result is None:

            print("Status: UNMAPPED")

            continue

        mapped += 1

        print("Status: MAPPED")
        print("FDC ID:", result["fdc_id"])
        print("USDA food:", result["description"])
        print("Calories:", result["calories"])
        print("Protein:", result["protein"])
        print("Carbohydrates:", result["carbohydrates"])
        print("Fat:", result["fat"])

        if result["assumption"]:

            print("Assumption:", result["assumption"])

    print("\n" + "=" * 60)
    print("UNRESOLVED DESCRIPTION MAPPINGS")
    print("=" * 60)

    for name, description in mapper.unresolved.items():

        print(name, "->", description)

    print("\n" + "=" * 60)
    print("GRAM-BASED NUTRITION CALCULATION TEST")
    print("=" * 60)

    recipe = [
        ("tomato", 200),
        ("onion", 100),
        ("garlic", 10),
        ("olive oil", 15),
        ("salt", 2)
    ]

    totals = {
        "calories": 0,
        "protein": 0,
        "carbohydrates": 0,
        "fat": 0
    }

    missing = []

    for ingredient, grams in recipe:

        result = mapper.calculate_nutrition(
            ingredient,
            grams
        )

        if result is None:

            missing.append(ingredient)

            continue

        print(
            f"{ingredient:15s} | "
            f"{grams:6.1f} g | "
            f"{result['calories']:8.2f} kcal"
        )

        for nutrient in totals:

            value = result[nutrient]

            if value is None:

                totals[nutrient] = None

            elif totals[nutrient] is not None:

                totals[nutrient] += value

    print("\nUnmapped ingredients:", missing)

    print(
        "\nTotal recipe nutrition:"
        if not missing
        else "\nPartial nutrition only:"
    )

    for nutrient, value in totals.items():

        print(
            nutrient.title(),
            f"{value:.2f}"
            if value is not None
            else "Unavailable"
        )

    print("\n" + "=" * 60)
    print("FINAL MAPPING SUMMARY")
    print("=" * 60)

    print("Total USDA foods:", len(mapper.foods))
    print("Controlled mappings:", len(mapper.mapping))
    print("Unresolved mappings:", len(mapper.unresolved))
    print("Test ingredients:", len(tests))
    print("Mapped test ingredients:", mapped)
    print("Unmapped test ingredients:", len(tests) - mapped)

    print("\nNutrition mapping test completed.")