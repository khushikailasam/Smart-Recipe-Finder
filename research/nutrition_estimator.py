import sqlite3
import json
import time

from pathlib import Path

from portion_converter import PortionConverter


ROOT = Path(__file__).resolve().parent.parent

NUTRITION_DB = ROOT / "data" / "nutrition.db"

RECIPE_DB = ROOT / "data" / "recipes.db"

RESULTS_DIR = ROOT / "results"

RESULTS_DIR.mkdir(exist_ok=True)


NUTRIENTS = [
    "calories",
    "protein",
    "carbohydrates",
    "fat",
    "fiber",
    "sodium"
]

UNITS = {
    "calories": "kcal",
    "protein": "g",
    "carbohydrates": "g",
    "fat": "g",
    "fiber": "g",
    "sodium": "mg"
}


class NutritionEstimator:

    def __init__(self):

        self.converter = PortionConverter()

        connection = sqlite3.connect(
            NUTRITION_DB
        )

        connection.row_factory = sqlite3.Row

        try:

            rows = connection.execute("""
                SELECT
                    fdc_id,
                    description,
                    calories,
                    protein,
                    carbohydrates,
                    fat,
                    fiber,
                    sodium
                FROM nutrition_foods
            """).fetchall()

        finally:

            connection.close()

        self.foods = {
            row["fdc_id"]: dict(row)
            for row in rows
        }

        print(
            "Nutrition records loaded:",
            len(self.foods)
        )


    def estimate_ingredient(
        self,
        raw_ingredient
    ):

        conversion = self.converter.convert(
            raw_ingredient
        )

        result = {
            "raw_ingredient": raw_ingredient,
            "ingredient": conversion["ingredient"],
            "fdc_id": conversion["fdc_id"],
            "usda_description": conversion["usda_description"],
            "grams": conversion["grams"],
            "grams_min": conversion["grams_min"],
            "grams_max": conversion["grams_max"],
            "assumptions": conversion["assumptions"],
            "conversion_source": conversion["conversion_source"],
            "status": "unresolved",
            "reason": conversion["reason"],
            "nutrients": {},
            "nutrients_min": {},
            "nutrients_max": {}
        }

        if conversion["conversion_status"] not in {
            "resolved",
            "resolved_range"
        }:

            return result

        food = self.foods.get(
            conversion["fdc_id"]
        )

        if food is None:

            result["reason"] = (
                "USDA nutrition record unavailable"
            )

            return result

        for nutrient in NUTRIENTS:

            value = food.get(nutrient)

            if value is None:

                result["nutrients"][nutrient] = None

                result["nutrients_min"][nutrient] = None

                result["nutrients_max"][nutrient] = None

                continue

            minimum = (
                conversion["grams_min"]
                * value / 100
            )

            maximum = (
                conversion["grams_max"]
                * value / 100
            )

            result["nutrients_min"][nutrient] = minimum

            result["nutrients_max"][nutrient] = maximum

            if conversion["grams"] is not None:

                result["nutrients"][nutrient] = (
                    conversion["grams"]
                    * value / 100
                )

            else:

                result["nutrients"][nutrient] = None

        result["status"] = (
            conversion["conversion_status"]
        )

        result["reason"] = None

        return result


    def estimate_recipe(
        self,
        ingredients,
        servings=None
    ):

        if servings is not None:

            if (
                not isinstance(servings, (int, float))
                or isinstance(servings, bool)
                or servings <= 0
            ):

                raise ValueError(
                    "Servings must be positive"
                )

        details = []

        totals_min = {
            nutrient: 0.0
            for nutrient in NUTRIENTS
        }

        totals_max = {
            nutrient: 0.0
            for nutrient in NUTRIENTS
        }

        nutrient_counts = {
            nutrient: 0
            for nutrient in NUTRIENTS
        }

        unresolved = []

        assumptions = set()

        resolved_count = 0

        range_count = 0

        for ingredient in ingredients:

            result = self.estimate_ingredient(
                ingredient
            )

            details.append(result)

            assumptions.update(
                result["assumptions"]
            )

            if result["status"] == "unresolved":

                unresolved.append({
                    "ingredient": ingredient,
                    "reason": result["reason"]
                })

                continue

            if result["status"] == "resolved":

                resolved_count += 1

            elif result["status"] == "resolved_range":

                range_count += 1

            for nutrient in NUTRIENTS:

                minimum = result[
                    "nutrients_min"
                ].get(nutrient)

                maximum = result[
                    "nutrients_max"
                ].get(nutrient)

                if (
                    minimum is None
                    or maximum is None
                ):

                    continue

                totals_min[nutrient] += minimum

                totals_max[nutrient] += maximum

                nutrient_counts[nutrient] += 1

        total_count = len(ingredients)

        covered_count = (
            resolved_count + range_count
        )

        coverage = (
            covered_count / total_count
            if total_count else 0.0
        )

        if total_count == 0:

            status = "unavailable"

        elif covered_count == 0:

            status = "unavailable"

        elif unresolved:

            status = "partial_estimate"

        elif range_count:

            status = "complete_range_estimate"

        else:

            status = "complete_estimate"

        totals = {}

        partial_totals = {}

        nutrient_coverage = {}

        nutrient_ranges = {}

        for nutrient in NUTRIENTS:

            count = nutrient_counts[nutrient]

            nutrient_coverage[nutrient] = (
                count / total_count
                if total_count else 0.0
            )

            partial_totals[nutrient] = (
                {
                    "minimum": totals_min[nutrient],
                    "maximum": totals_max[nutrient]
                }
                if count > 0
                else None
            )

            complete = (
                total_count > 0
                and count == total_count
            )

            if complete:

                nutrient_ranges[nutrient] = {
                    "minimum": totals_min[nutrient],
                    "maximum": totals_max[nutrient]
                }

                if range_count == 0:

                    totals[nutrient] = (
                        totals_min[nutrient]
                    )

                else:

                    totals[nutrient] = None

            else:

                nutrient_ranges[nutrient] = None

                totals[nutrient] = None

        per_serving = None

        if servings is not None:

            per_serving = {}

            for nutrient in NUTRIENTS:

                nutrient_range = (
                    nutrient_ranges[nutrient]
                )

                if nutrient_range is None:

                    per_serving[nutrient] = None

                    continue

                per_serving[nutrient] = {
                    "minimum": (
                        nutrient_range["minimum"]
                        / servings
                    ),
                    "maximum": (
                        nutrient_range["maximum"]
                        / servings
                    )
                }

        return {
            "status": status,
            "total_ingredients": total_count,
            "resolved_ingredients": resolved_count,
            "range_ingredients": range_count,
            "unresolved_ingredients": len(unresolved),
            "ingredient_coverage": coverage,
            "nutrient_coverage": nutrient_coverage,
            "totals": totals,
            "nutrient_ranges": nutrient_ranges,
            "partial_totals": partial_totals,
            "servings": servings,
            "per_serving": per_serving,
            "unresolved": unresolved,
            "assumptions": sorted(assumptions),
            "ingredient_details": details
        }


    def estimate_database_recipe(
        self,
        recipe_id
    ):

        connection = sqlite3.connect(
            RECIPE_DB
        )

        connection.row_factory = sqlite3.Row

        try:

            row = connection.execute("""
                SELECT
                    recipe_id,
                    title,
                    ingredients,
                    servings
                FROM recipes
                WHERE recipe_id = ?
            """, (recipe_id,)).fetchone()

        finally:

            connection.close()

        if row is None:

            return None

        ingredients = json.loads(
            row["ingredients"]
        )

        result = self.estimate_recipe(
            ingredients,
            servings=row["servings"]
        )

        result["recipe_id"] = row["recipe_id"]

        result["title"] = row["title"]

        return result


def display_result(title, result):

    print("\n" + "=" * 60)

    print(title)

    print("=" * 60)

    for item in result["ingredient_details"]:

        print(
            "\nIngredient:",
            item["raw_ingredient"]
        )

        print("Status:", item["status"])

        if item["status"] == "unresolved":

            print("Reason:", item["reason"])

            continue

        if item["grams"] is not None:

            print(
                "Weight:",
                f'{item["grams"]:.2f} g'
            )

        else:

            print(
                "Weight range:",
                f'{item["grams_min"]:.2f}'
                f' - {item["grams_max"]:.2f} g'
            )

        minimum = item["nutrients_min"].get(
            "calories"
        )

        maximum = item["nutrients_max"].get(
            "calories"
        )

        if minimum is not None:

            if item["status"] == "resolved_range":

                print(
                    "Calories:",
                    f"{minimum:.2f} - {maximum:.2f} kcal"
                )

            else:

                print(
                    "Calories:",
                    f"{minimum:.2f} kcal"
                )

    print("\n" + "-" * 60)

    print("RECIPE NUTRITION SUMMARY")

    print("-" * 60)

    print("Status:", result["status"])

    print(
        "Total ingredients:",
        result["total_ingredients"]
    )

    print(
        "Resolved ingredients:",
        result["resolved_ingredients"]
    )

    print(
        "Range ingredients:",
        result["range_ingredients"]
    )

    print(
        "Unresolved ingredients:",
        result["unresolved_ingredients"]
    )

    print(
        "Ingredient coverage:",
        f'{result["ingredient_coverage"] * 100:.2f}%'
    )

    print("\nWhole recipe nutrition:")

    for nutrient in NUTRIENTS:

        values = result[
            "nutrient_ranges"
        ][nutrient]

        unit = UNITS[nutrient]

        if values is None:

            partial = result[
                "partial_totals"
            ][nutrient]

            if partial is None:

                print(
                    f"{nutrient.capitalize()}: unavailable"
                )

            else:

                print(
                    f"{nutrient.capitalize()}: "
                    "incomplete estimate"
                )

                print(
                    "  Known contribution:",
                    f'{partial["minimum"]:.2f}'
                    f' - {partial["maximum"]:.2f} {unit}'
                )

            continue

        minimum = values["minimum"]

        maximum = values["maximum"]

        if abs(maximum - minimum) < 1e-9:

            print(
                f"{nutrient.capitalize()}: "
                f"{minimum:.2f} {unit}"
            )

        else:

            print(
                f"{nutrient.capitalize()}: "
                f"{minimum:.2f} - {maximum:.2f} {unit}"
            )

    if result["per_serving"] is not None:

        print(
            "\nPer-serving nutrition:",
            result["servings"],
            "servings"
        )

        for nutrient, values in result[
            "per_serving"
        ].items():

            if values is None:

                print(
                    f"{nutrient}: unavailable"
                )

                continue

            print(
                f"{nutrient}: "
                f'{values["minimum"]:.2f}'
                f' - {values["maximum"]:.2f}'
                f' {UNITS[nutrient]}'
            )

    if result["unresolved"]:

        print("\nUnresolved ingredients:")

        for item in result["unresolved"]:

            print(
                item["ingredient"],
                "|",
                item["reason"]
            )

    if result["assumptions"]:

        print("\nNutrition assumptions:")

        for assumption in result["assumptions"]:

            print("-", assumption)


if __name__ == "__main__":

    start = time.perf_counter()

    print("=" * 60)

    print("RECIPE NUTRITION ESTIMATION ENGINE")

    print("=" * 60)

    estimator = NutritionEstimator()

    tests = [
        {
            "title": "Tomato and Onion Mixture",
            "ingredients": [
                "200 g tomato",
                "100 g onion",
                "10 g garlic",
                "15 g olive oil",
                "2 g salt"
            ],
            "servings": 2
        },
        {
            "title": "Chicken and Vegetables",
            "ingredients": [
                "200 g chicken breast",
                "150 g potato",
                "100 g carrot",
                "2 tablespoons olive oil",
                "3 cloves garlic"
            ],
            "servings": 2
        },
        {
            "title": "Basic Pancake Mixture",
            "ingredients": [
                "1 cup all-purpose flour",
                "1 cup milk",
                "2 large eggs",
                "2 tablespoons sugar",
                "1 tablespoon unsalted butter"
            ],
            "servings": 4
        },
        {
            "title": "Recipe with Quantity Ranges",
            "ingredients": [
                "100-150 g chicken breast",
                "2-3 tablespoons olive oil",
                "100 g tomato"
            ],
            "servings": 2
        },
        {
            "title": "Recipe with Missing Information",
            "ingredients": [
                "200 g tomato",
                "1 tablespoon olive oil",
                "salt to taste",
                "1 cup unknown ingredient"
            ],
            "servings": None
        }
    ]

    all_results = []

    for test in tests:

        result = estimator.estimate_recipe(
            test["ingredients"],
            servings=test["servings"]
        )

        result["title"] = test["title"]

        display_result(
            test["title"],
            result
        )

        all_results.append(result)

    assert abs(
        all_results[0]["totals"]["calories"]
        - 223.5
    ) < 1e-6

    assert (
        all_results[3]["status"]
        == "complete_range_estimate"
    )

    assert (
        all_results[4]["totals"]["calories"]
        is None
    )

    print("\n" + "=" * 60)

    print("CONTROLLED CALCULATION CHECKS: PASSED")

    print("=" * 60)

    print("\nTESTING ACTUAL DATABASE RECIPES")

    for recipe_id in [1, 2, 3, 4, 5]:

        result = estimator.estimate_database_recipe(
            recipe_id
        )

        if result is None:

            continue

        display_result(
            result["title"],
            result
        )

        all_results.append(result)

    output_file = (
        RESULTS_DIR
        / "nutrition_estimation_tests.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            all_results,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    print("\n" + "=" * 60)

    print("FINAL NUTRITION ESTIMATION SUMMARY")

    print("=" * 60)

    counts = {}

    for result in all_results:

        status = result["status"]

        counts[status] = (
            counts.get(status, 0) + 1
        )

    print(
        "Total recipes evaluated:",
        len(all_results)
    )

    for status, count in counts.items():

        print(
            f"{status:30s}: {count}"
        )

    average_coverage = sum(
        result["ingredient_coverage"]
        for result in all_results
    ) / len(all_results)

    print(
        "Average ingredient coverage:",
        f"{average_coverage * 100:.2f}%"
    )

    print(
        "Execution time:",
        f"{time.perf_counter() - start:.2f} seconds"
    )

    print("\nResults saved to:", output_file)

    print("\nNutrition estimation testing completed.")