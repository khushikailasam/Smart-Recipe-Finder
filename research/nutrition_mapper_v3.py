import re

from pathlib import Path
from functools import lru_cache

from nutrition_mapper import NutritionMapper
from nutrition_mapper_v2 import (
    NutritionMapperV2,
    evaluate_coverage
)

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"

FINAL_MAPPINGS = {
    "water": 174158,
    "vegetable oil": 172370,
    "baking powder": 172803,
    "baking soda": 175040,
    "ground cumin": 170923,
    "sour cream": 171257,
    "mayonnaise": 171009,
    "soy sauce": 174277,
    "cayenne pepper": 170932,
    "ginger": 169231,
    "garlic powder": 171325,
    "parmesan cheese": 170848,
    "grated parmesan cheese": 171247,
    "cornstarch": 169698,
    "powdered sugar": 169656,
    "fresh thyme": 173470,
    "dried thyme": 170938,
    "canola oil": 172336,
    "egg yolk": 172184,
    "worcestershire sauce": 171610,
    "shallot": 170499,
    "ground nutmeg": 171326,
    "red wine vinegar": 172240,
    "chives": 169994,
    "red bell pepper": 170108,
    "chicken broth": 174536,
    "chicken breast": 171077,
    "orange juice": 169098,
    "lemon zest": 167749,
    "walnuts": 170187,
    "chili powder": 171319,
    "balsamic vinegar": 172241,
    "buttermilk": 170874,
    "bay leaves": 170917,
    "ground ginger": 170926,
    "breadcrumbs": 174928
}

FINAL_ALIASES = {
    "confectioners' sugar": "powdered sugar",
    "confectioners sugar": "powdered sugar",
    "icing sugar": "powdered sugar",
    "corn starch": "cornstarch",
    "parmesan": "parmesan cheese",
    "shallots": "shallot",
    "egg yolks": "egg yolk",
    "cumin": "ground cumin",
    "fresh ginger": "ginger",
    "ginger root": "ginger",
    "boneless skinless chicken breast": "chicken breast",
    "skinless boneless chicken breast": "chicken breast",
    "chicken breasts": "chicken breast",
    "red bell peppers": "red bell pepper",
    "red pepper flakes": "cayenne pepper",
    "crushed red pepper flakes": "cayenne pepper",
    "bay leaf": "bay leaves",
    "bread crumbs": "breadcrumbs",
    "dry breadcrumbs": "breadcrumbs",
    "plain breadcrumbs": "breadcrumbs",
    "kosher salt": "salt",
    "sea salt": "salt",
    "red onion": "onion",
    "red onions": "onion"
}

FINAL_ASSUMPTIONS = {
    "water": "Uses generic bottled water composition",
    "vegetable oil": "Assumes refined soybean oil",
    "baking powder": "Assumes double-acting sodium aluminum sulfate formulation",
    "ground cumin": "Uses cumin seed nutrient composition",
    "sour cream": "Assumes regular cultured sour cream",
    "mayonnaise": "Assumes regular full-fat mayonnaise",
    "soy sauce": "Assumes regular soy and wheat shoyu",
    "ginger": "Assumes raw ginger root",
    "parmesan cheese": "Assumes hard Parmesan",
    "egg yolk": "Assumes fresh raw egg yolk",
    "chicken breast": "Assumes raw boneless skinless breast meat",
    "chicken broth": "Assumes ready-to-serve chicken broth",
    "orange juice": "Assumes raw orange juice",
    "lemon zest": "Uses raw lemon peel as a proxy",
    "walnuts": "Assumes English walnuts",
    "buttermilk": "Assumes cultured low-fat buttermilk",
    "breadcrumbs": "Assumes plain dry grated breadcrumbs",
    "kosher salt": "Uses table salt composition per gram; volume conversion differs",
    "sea salt": "Uses table salt composition per gram; volume conversion differs",
    "red onion": "Uses generic raw onion composition",
    "red onions": "Uses generic raw onion composition",
    "red pepper flakes": "Uses dried cayenne pepper as a proxy",
    "crushed red pepper flakes": "Uses dried cayenne pepper as a proxy"
}


class NutritionMapperV3(NutritionMapperV2):

    def __init__(self):

        super().__init__()

        for ingredient, food_id in FINAL_MAPPINGS.items():

            if food_id not in self.foods:

                raise ValueError(
                    f"Missing USDA record: {food_id}"
                )

            self.mapping[ingredient] = food_id

            self.unresolved.pop(
                ingredient,
                None
            )

        print(
            "Final direct mappings:",
            len(self.mapping)
        )

        print(
            "Remaining unresolved mappings:",
            len(self.unresolved)
        )

    @lru_cache(maxsize=50000)
    def lookup(self, ingredient):

        original = re.sub(
            r"\s+",
            " ",
            ingredient.lower().strip()
        )

        canonical = FINAL_ALIASES.get(
            original,
            original
        )

        result = super().lookup(canonical)

        if result is None:

            return None

        result = dict(result)

        result["original_ingredient"] = ingredient

        result["assumption"] = (
            FINAL_ASSUMPTIONS.get(original)
            or FINAL_ASSUMPTIONS.get(canonical)
            or result.get("assumption")
        )

        if original != canonical:

            result["mapping_type"] = (
                "controlled_alias"
            )

        return result


if __name__ == "__main__":

    print("=" * 60)
    print("FINAL COMMON INGREDIENT NUTRITION MAPPER")
    print("=" * 60)

    original = NutritionMapper()

    expanded = NutritionMapperV3()

    tests = [
        "water",
        "kosher salt",
        "sea salt",
        "vegetable oil",
        "milk",
        "baking powder",
        "baking soda",
        "red onion",
        "ground cumin",
        "sour cream",
        "mayonnaise",
        "soy sauce",
        "cayenne pepper",
        "ginger",
        "garlic powder",
        "parmesan cheese",
        "cornstarch",
        "confectioners' sugar",
        "canola oil",
        "egg yolks",
        "worcestershire sauce",
        "shallots",
        "chicken breast",
        "chicken broth",
        "breadcrumbs",
        "walnuts",
        "buttermilk",
        "bay leaves",
        "ground ginger",
        "fresh thyme",
        "dried thyme",
        "thyme",
        "salt and pepper",
        "unknown ingredient"
    ]

    mapped = 0

    print("\n" + "=" * 60)
    print("FINAL MAPPING TEST")
    print("=" * 60)

    for ingredient in tests:

        result = expanded.lookup(ingredient)

        print("\nIngredient:", ingredient)

        if result is None:

            print("Status: UNMAPPED")

            continue

        mapped += 1

        print("Status: MAPPED")
        print("FDC ID:", result["fdc_id"])
        print("Description:", result["description"])
        print("Calories:", result["calories"])
        print("Protein:", result["protein"])
        print("Carbohydrates:", result["carbohydrates"])
        print("Fat:", result["fat"])
        print("Mapping type:", result["mapping_type"])
        print("Assumption:", result["assumption"])

    print("\n" + "=" * 60)
    print("FINAL MAPPING TEST SUMMARY")
    print("=" * 60)

    print("Total test ingredients:", len(tests))

    print("Mapped:", mapped)

    print("Unmapped:", len(tests) - mapped)

    print(
        "Test mapping coverage:",
        f"{mapped / len(tests) * 100:.2f}%"
    )

    RESULTS_DIR.mkdir(exist_ok=True)

    source = (
        RESULTS_DIR
        / "nutrition_mapping_v2_coverage.csv"
    )

    destination = (
        RESULTS_DIR
        / "nutrition_mapping_v3_coverage.csv"
    )

    backup = (
        source.read_bytes()
        if source.exists()
        else None
    )

    try:

        evaluate_coverage(original, expanded)

        source.replace(destination)

    finally:

        if backup is not None:

            source.write_bytes(backup)

    print("\n" + "=" * 60)
    print("RESEARCH FILE VERIFICATION")
    print("=" * 60)

    print(
        "V2 evaluation file preserved:",
        source.exists()
        and backup is not None
        and source.read_bytes() == backup
    )

    print(
        "V3 evaluation file created:",
        destination.exists()
    )

    print("\nFinal coverage file:", destination)

    print("\nFinal nutrition mapping completed.")