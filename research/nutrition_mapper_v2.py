import sqlite3
import csv
import re

from pathlib import Path
from functools import lru_cache
from nutrition_mapper import NutritionMapper, normalize_name

ROOT = Path(__file__).resolve().parent.parent

RECIPE_DB = ROOT / "data" / "recipes.db"
RESULTS_DIR = ROOT / "results"

RESULTS_DIR.mkdir(exist_ok=True)

ADDITIONAL_MAPPINGS = {
    "apple": 171688,
    "cooked rice": 169757,
    "cheddar cheese": 173414,
    "sweet potato": 168482,
    "tomato paste": 170459
}

ADDITIONAL_ALIASES = {
    "extra-virgin olive oil": "olive oil",
    "extra virgin olive oil": "olive oil",
    "virgin olive oil": "olive oil",
    "milk": "whole milk",
    "butter softened": "butter",
    "butter melted": "butter",
    "softened butter": "butter",
    "melted butter": "butter",
    "pure vanilla extract": "vanilla extract",
    "white granulated sugar": "sugar",
    "fresh garlic": "garlic",
    "fresh lemon juice": "lemon juice",
    "fresh lime juice": "lime juice",
    "fresh parsley": "parsley",
    "fresh cilantro": "cilantro",
    "parmesan": "parmesan cheese",
    "shallots": "shallot",
    "egg yolks": "egg yolk"
}

ADDITIONAL_ASSUMPTIONS = {
    "apple": "Assumes raw apple with skin",
    "cooked rice": "Assumes cooked white long-grain rice without salt",
    "cheddar cheese": "Assumes regular full-fat cheddar",
    "sweet potato": "Assumes raw sweet potato",
    "tomato paste": "Assumes canned tomato paste without added salt",
    "milk": "Assumes whole milk",
    "extra-virgin olive oil": "Uses generic olive oil nutrient values",
    "extra virgin olive oil": "Uses generic olive oil nutrient values",
    "virgin olive oil": "Uses generic olive oil nutrient values"
}

SEARCH_PATTERNS = {
    "water": ["Water,%"],
    "kosher salt": ["Salt,%"],
    "vegetable oil": ["Oil, vegetable%", "Oil, soybean%"],
    "baking powder": ["Leavening agents, baking powder%"],
    "baking soda": ["Leavening agents, baking soda%"],
    "red onion": ["Onions, red%"],
    "ground cumin": ["Spices, cumin%"],
    "sour cream": ["Cream, sour%"],
    "mayonnaise": ["Salad dressing, mayonnaise%"],
    "soy sauce": ["Soy sauce%"],
    "dijon mustard": ["Mustard,%"],
    "cayenne pepper": ["Spices, pepper, red%"],
    "ginger": ["Ginger root, raw%"],
    "garlic powder": ["Spices, garlic powder%"],
    "parmesan cheese": ["Cheese, parmesan%"],
    "cornstarch": ["Cornstarch%"],
    "confectioners' sugar": ["Sugars, powdered%"],
    "thyme": ["Thyme, fresh%", "Spices, thyme%"],
    "canola oil": ["Oil, canola%"],
    "egg yolk": ["Egg, yolk, raw%"],
    "worcestershire sauce": ["Sauce, worcestershire%"],
    "shallot": ["Shallots, raw%"],
    "ground nutmeg": ["Spices, nutmeg%"],
    "red wine vinegar": ["Vinegar, red wine%"],
    "chives": ["Chives, raw%"],
    "red bell pepper": ["Peppers, sweet, red, raw%"],
    "chicken broth": ["Soup, chicken broth%"],
    "chicken breast": ["%breast%meat only%raw%"],
    "orange juice": ["Orange juice, raw%"],
    "lemon zest": ["Lemon peel, raw%"],
    "walnuts": ["Nuts, walnuts%"],
    "chili powder": ["Spices, chili powder%"],
    "balsamic vinegar": ["Vinegar, balsamic%"],
    "buttermilk": ["Milk, buttermilk%"],
    "bay leaves": ["Spices, bay leaf%"],
    "ground ginger": ["Spices, ginger, ground%"],
    "breadcrumbs": ["%bread%crumb%"]
}


class NutritionMapperV2(NutritionMapper):

    def __init__(self):

        super().__init__()

        for ingredient, food_id in ADDITIONAL_MAPPINGS.items():

            if food_id not in self.foods:

                raise ValueError(
                    f"Missing USDA record: {food_id}"
                )

            self.mapping[ingredient] = food_id

            self.unresolved.pop(ingredient, None)

        print(
            "Expanded direct mappings:",
            len(self.mapping)
        )

    @lru_cache(maxsize=50000)
    def lookup(self, ingredient):

        original = re.sub(
            r"\s+",
            " ",
            ingredient.lower().strip()
        )

        canonical = ADDITIONAL_ALIASES.get(
            original,
            original
        )

        canonical = normalize_name(canonical)

        result = super().lookup(canonical)

        if result is None:

            return None

        result = dict(result)

        result["original_ingredient"] = ingredient

        result["assumption"] = (
            ADDITIONAL_ASSUMPTIONS.get(original)
            or ADDITIONAL_ASSUMPTIONS.get(canonical)
            or result.get("assumption")
        )

        result["mapping_type"] = (
            "controlled_alias"
            if original != canonical
            else "direct_mapping"
        )

        return result


def evaluate_coverage(original, expanded):

    connection = sqlite3.connect(RECIPE_DB)

    rows = connection.execute("""
        SELECT
            canonical_ingredient,
            COUNT(*) AS frequency
        FROM refined_ingredients
        WHERE canonical_ingredient IS NOT NULL
          AND canonical_ingredient != ''
        GROUP BY canonical_ingredient
        ORDER BY frequency DESC
    """).fetchall()

    connection.close()

    total_unique = len(rows)

    total_occurrences = sum(
        frequency for _, frequency in rows
    )

    old_unique = 0
    new_unique = 0

    old_occurrences = 0
    new_occurrences = 0

    output = []

    for ingredient, frequency in rows:

        old_result = original.lookup(ingredient)

        new_result = expanded.lookup(ingredient)

        if old_result is not None:

            old_unique += 1
            old_occurrences += frequency

        if new_result is not None:

            new_unique += 1
            new_occurrences += frequency

        output.append({
            "ingredient": ingredient,
            "frequency": frequency,
            "original_mapped": old_result is not None,
            "expanded_mapped": new_result is not None,
            "fdc_id": (
                new_result["fdc_id"]
                if new_result else ""
            )
        })

    old_coverage = (
        old_occurrences / total_occurrences * 100
    )

    new_coverage = (
        new_occurrences / total_occurrences * 100
    )

    print("\n" + "=" * 60)
    print("MAPPING COVERAGE COMPARISON")
    print("=" * 60)

    print("Total unique ingredients:", total_unique)
    print("Total occurrences:", total_occurrences)

    print("\nOriginal mapped names:", old_unique)
    print("Expanded mapped names:", new_unique)

    print("Original mapped occurrences:", old_occurrences)
    print("Expanded mapped occurrences:", new_occurrences)

    print(
        "Additional mapped occurrences:",
        new_occurrences - old_occurrences
    )

    print(
        "Original coverage:",
        f"{old_coverage:.2f}%"
    )

    print(
        "Expanded coverage:",
        f"{new_coverage:.2f}%"
    )

    print(
        "Coverage improvement:",
        f"{new_coverage - old_coverage:.2f} percentage points"
    )

    output_file = (
        RESULTS_DIR / "nutrition_mapping_v2_coverage.csv"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(output[0].keys())
        )

        writer.writeheader()
        writer.writerows(output)

    print("\nCoverage results saved to:", output_file)


def inspect_candidates(mapper):

    connection = sqlite3.connect(
        ROOT / "data" / "nutrition.db"
    )

    connection.row_factory = sqlite3.Row

    output = []

    print("\n" + "=" * 60)
    print("ADDITIONAL USDA MAPPING CANDIDATES")
    print("=" * 60)

    for ingredient, patterns in SEARCH_PATTERNS.items():

        if mapper.lookup(ingredient) is not None:

            continue

        matches = {}

        for pattern in patterns:

            rows = connection.execute("""
                SELECT
                    fdc_id,
                    description,
                    calories,
                    protein,
                    carbohydrates,
                    fat
                FROM nutrition_foods
                WHERE description LIKE ?
                ORDER BY description
            """, (pattern,)).fetchall()

            for row in rows:

                matches[row["fdc_id"]] = dict(row)

        print("\nIngredient:", ingredient)
        print("Candidates:", len(matches))

        for row in matches.values():

            print(
                row["fdc_id"],
                "|",
                row["description"],
                "|",
                row["calories"],
                "kcal"
            )

            output.append({
                "ingredient": ingredient,
                **row
            })

    connection.close()

    output_file = (
        RESULTS_DIR / "usda_mapping_candidates.csv"
    )

    if output:

        with open(
            output_file,
            "w",
            encoding="utf-8",
            newline=""
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=list(output[0].keys())
            )

            writer.writeheader()
            writer.writerows(output)

        print("\nCandidates saved to:", output_file)


if __name__ == "__main__":

    print("=" * 60)
    print("EXPANDED NUTRITION MAPPING ENGINE")
    print("=" * 60)

    original = NutritionMapper()

    expanded = NutritionMapperV2()

    print("\n" + "=" * 60)
    print("EXPANDED MAPPING TEST")
    print("=" * 60)

    tests = [
        "apple",
        "cooked rice",
        "cheddar cheese",
        "sweet potato",
        "tomato paste",
        "milk",
        "extra-virgin olive oil",
        "butter softened",
        "butter melted",
        "pure vanilla extract",
        "chicken breast",
        "salt and pepper",
        "unknown ingredient"
    ]

    for ingredient in tests:

        result = expanded.lookup(ingredient)

        print("\nIngredient:", ingredient)

        if result is None:

            print("Status: UNMAPPED")
            continue

        print("Status: MAPPED")
        print("FDC ID:", result["fdc_id"])
        print("Description:", result["description"])
        print("Calories:", result["calories"])
        print("Mapping type:", result["mapping_type"])
        print("Assumption:", result["assumption"])

    evaluate_coverage(original, expanded)

    inspect_candidates(expanded)

    print("\nExpanded nutrition mapping completed.")