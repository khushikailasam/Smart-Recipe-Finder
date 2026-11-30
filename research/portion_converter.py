import sqlite3
import re
import math

from pathlib import Path
from functools import lru_cache

from quantity_parser import (
    parse_ingredient,
    MASS_FACTORS
)

from nutrition_mapper_v3 import NutritionMapperV3

ROOT = Path(__file__).resolve().parent.parent

DB_FILE = ROOT / "data" / "nutrition.db"

PORTION_UNITS = {
    "tablespoon": "tbsp",
    "tablespoons": "tbsp",
    "tbsp": "tbsp",
    "teaspoon": "tsp",
    "teaspoons": "tsp",
    "tsp": "tsp",
    "cup": "cup",
    "cups": "cup",
    "clove": "clove",
    "cloves": "clove",
    "slice": "slice",
    "slices": "slice",
    "piece": "piece",
    "pieces": "piece",
    "stick": "stick",
    "sticks": "stick",
    "large": "large",
    "medium": "medium",
    "small": "small",
    "sprig": "sprig",
    "sprigs": "sprig",
    "leaf": "leaf",
    "leaves": "leaf",
    "bunch": "bunch",
    "bunches": "bunch",
    "pinch": "pinch",
    "dash": "dash"
}

VOLUME_FACTORS = {
    "cup": 240.0,
    "tbsp": 15.0,
    "tsp": 5.0,
    "ml": 1.0,
    "l": 1000.0
}

DEFAULT_COUNT_UNITS = {
    "egg": "large",
    "onion": "medium",
    "apple": "medium",
    "banana": "medium",
    "tomato": "medium",
    "carrot": "medium",
    "potato": "medium",
    "garlic": "clove"
}

PREPARATION_TERMS = {
    "chopped",
    "sliced",
    "diced",
    "minced",
    "grated",
    "shredded",
    "crushed",
    "melted",
    "packed",
    "sifted",
    "whole",
    "halves",
    "pieces"
}


def normalize_portion(text):

    text = str(text or "").lower()

    text = re.sub(
        r"\([^)]*\)",
        "",
        text
    )

    text = re.sub(
        r"[,.;]",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def identify_portion_unit(text):

    text = normalize_portion(text)

    for name in sorted(
        PORTION_UNITS,
        key=len,
        reverse=True
    ):

        if re.match(
            rf"^{re.escape(name)}\b",
            text
        ):

            return PORTION_UNITS[name]

    return None


class PortionConverter:

    def __init__(self):

        self.mapper = NutritionMapperV3()

        connection = sqlite3.connect(DB_FILE)

        connection.row_factory = sqlite3.Row

        try:

            rows = connection.execute("""
                SELECT
                    fdc_id,
                    amount,
                    unit_name,
                    portion_description,
                    modifier,
                    gram_weight
                FROM nutrition_portions
            """).fetchall()

        finally:

            connection.close()

        self.portions = {}

        for row in rows:

            row = dict(row)

            self.portions.setdefault(
                row["fdc_id"],
                []
            ).append(row)

        print(
            "Foods with portion records:",
            len(self.portions)
        )

        print(
            "Portion records loaded:",
            len(rows)
        )


    @lru_cache(maxsize=20000)
    def get_portions(self, fdc_id):

        output = []

        for row in self.portions.get(
            fdc_id,
            []
        ):

            description = " ".join(
                str(row[key] or "")
                for key in [
                    "portion_description",
                    "modifier"
                ]
            ).strip()

            if not description:

                description = row["unit_name"]

            description = normalize_portion(
                description
            )

            unit = identify_portion_unit(
                description
            )

            if unit is None:

                continue

            amount = row["amount"]

            grams = row["gram_weight"]

            if amount <= 0 or grams <= 0:

                continue

            if not (
                math.isfinite(amount)
                and math.isfinite(grams)
            ):

                continue

            output.append({
                "unit": unit,
                "description": description,
                "amount": amount,
                "gram_weight": grams,
                "grams_per_unit": grams / amount
            })

        return output


    def select_portion(
        self,
        fdc_id,
        unit,
        preparation
    ):

        candidates = [
            portion
            for portion in self.get_portions(fdc_id)
            if portion["unit"] == unit
        ]

        if not candidates:

            return None, "No matching USDA portion"

        requested = set()

        for phrase in preparation:

            requested.update(
                phrase.lower().split()
            )

        requested &= PREPARATION_TERMS

        scored = []

        for portion in candidates:

            description_words = set(
                portion["description"].split()
            )

            portion_preparation = (
                description_words
                & PREPARATION_TERMS
            )

            if requested:

                if not requested.issubset(
                    description_words
                ):

                    continue

                score = len(
                    requested
                    & description_words
                )

            else:

                score = (
                    1 if not portion_preparation
                    else 0
                )

            scored.append(
                (score, portion)
            )

        if not scored:

            return (
                None,
                "No portion matches preparation"
            )

        best_score = max(
            score for score, _ in scored
        )

        best = [
            portion
            for score, portion in scored
            if score == best_score
        ]

        if (
            not requested
            and best_score == 0
            and unit in VOLUME_FACTORS
        ):

            return (
                None,
                "Preparation-specific portion requires clarification"
            )

        weights = [
            portion["grams_per_unit"]
            for portion in best
        ]

        if max(weights) - min(weights) > 0.01:

            return (
                None,
                "Multiple USDA portion weights are possible"
            )

        return best[0], None


    def convert(self, raw_ingredient):

        parsed = parse_ingredient(
            raw_ingredient
        )

        result = {
            **parsed,
            "fdc_id": None,
            "usda_description": None,
            "grams_min": None,
            "grams_max": None,
            "conversion_source": None,
            "portion_description": None,
            "assumptions": [],
            "conversion_status": "unresolved"
        }

        if parsed["status"] not in {
            "parsed",
            "mass_resolved",
            "quantity_range"
        }:

            return result

        ingredient = parsed["ingredient"]

        preparation = parsed["preparation"]

        unit = parsed["unit"]

        if (
            ingredient == "parmesan cheese"
            and "grated" in preparation
        ):

            ingredient = "grated parmesan cheese"

        food = self.mapper.lookup(
            ingredient
        )

        if food is None:

            result["reason"] = (
                "No controlled USDA mapping"
            )

            return result

        result["fdc_id"] = food["fdc_id"]

        result["usda_description"] = (
            food["description"]
        )

        if food.get("assumption"):

            result["assumptions"].append(
                food["assumption"]
            )

        if unit in MASS_FACTORS:

            factor = MASS_FACTORS[unit]

            result["grams_min"] = (
                parsed["quantity_min"] * factor
            )

            result["grams_max"] = (
                parsed["quantity_max"] * factor
            )

            if parsed["quantity"] is not None:

                result["grams"] = (
                    parsed["quantity"] * factor
                )

            result["conversion_source"] = (
                "Standard mass conversion"
            )

            result["conversion_status"] = (
                "resolved_range"
                if parsed["quantity"] is None
                else "resolved"
            )

            result["reason"] = None

            return result

        if ingredient in {
            "kosher salt",
            "sea salt",
            "red pepper flakes",
            "crushed red pepper flakes"
        }:

            result["reason"] = (
                "Nutritional proxy cannot provide "
                "reliable portion weight"
            )

            return result

        if unit == "count":

            default_unit = DEFAULT_COUNT_UNITS.get(
                food["ingredient"]
            )

            if default_unit is None:

                result["reason"] = (
                    "No verified default count portion"
                )

                return result

            unit = default_unit

            result["assumptions"].append(
                f"Unspecified count assumes {unit} portion"
            )

        portion, reason = self.select_portion(
            food["fdc_id"],
            unit,
            tuple(preparation)
        )

        if portion is not None:

            factor = portion["grams_per_unit"]

            result["conversion_source"] = (
                "USDA portion weight"
            )

            result["portion_description"] = (
                portion["description"]
            )

        elif unit in VOLUME_FACTORS:

            if reason != "No matching USDA portion":

                result["reason"] = reason

                return result

            factor = None

            for reference_unit in [
                "cup",
                "tbsp",
                "tsp"
            ]:

                reference, _ = self.select_portion(
                    food["fdc_id"],
                    reference_unit,
                    tuple(preparation)
                )

                if reference is None:

                    continue

                grams_per_ml = (
                    reference["grams_per_unit"]
                    / VOLUME_FACTORS[reference_unit]
                )

                factor = (
                    grams_per_ml
                    * VOLUME_FACTORS[unit]
                )

                result["conversion_source"] = (
                    "USDA-derived volume conversion"
                )

                result["portion_description"] = (
                    reference["description"]
                )

                result["assumptions"].append(
                    "Uses 240 ml cup, 15 ml tbsp "
                    "and 5 ml tsp convention"
                )

                break

            if factor is None:

                result["reason"] = (
                    "No suitable USDA volume reference"
                )

                return result

        else:

            result["reason"] = reason

            return result

        result["grams_min"] = (
            parsed["quantity_min"] * factor
        )

        result["grams_max"] = (
            parsed["quantity_max"] * factor
        )

        if parsed["quantity"] is not None:

            result["grams"] = (
                parsed["quantity"] * factor
            )

        result["conversion_status"] = (
            "resolved_range"
            if parsed["quantity"] is None
            else "resolved"
        )

        result["reason"] = None

        return result


if __name__ == "__main__":

    print("=" * 60)
    print("USDA PORTION-TO-GRAM CONVERSION")
    print("=" * 60)

    converter = PortionConverter()

    tests = [
        "2 tablespoons olive oil",
        "1 teaspoon olive oil",
        "1 cup olive oil",
        "3 cloves garlic",
        "1 teaspoon garlic",
        "1 medium onion",
        "1 large onion",
        "1 small onion",
        "1 cup chopped onion",
        "1 cup sliced onion",
        "1 cup onion",
        "1/2 cup sugar",
        "1 1/2 cups milk",
        "500 ml whole milk",
        "1.5 cups all-purpose flour",
        "200 g chicken breast",
        "250 grams tomato",
        "1 kg potato",
        "8 oz chicken breast",
        "2 pounds carrots",
        "2 eggs",
        "3 large eggs",
        "1 tablespoon unsalted butter",
        "1/4 cup grated parmesan cheese",
        "2-3 tablespoons olive oil",
        "100-150 grams chicken breast",
        "1 teaspoon kosher salt",
        "5 grams kosher salt",
        "1 pinch salt",
        "salt to taste",
        "1 (14 ounce) can tomatoes",
        "2 tablespoons olive oil or butter",
        "1 cup unknown ingredient"
    ]

    counts = {}

    for index, ingredient in enumerate(
        tests,
        1
    ):

        result = converter.convert(
            ingredient
        )

        status = result["conversion_status"]

        counts[status] = (
            counts.get(status, 0) + 1
        )

        print(
            f"\nTest {index}: {ingredient}"
        )

        print("Ingredient:", result["ingredient"])
        print("FDC ID:", result["fdc_id"])
        print("Quantity:", result["quantity"])
        print("Unit:", result["unit"])

        print(
            "Grams:",
            round(result["grams"], 4)
            if result["grams"] is not None
            else None
        )

        print(
            "Minimum grams:",
            round(result["grams_min"], 4)
            if result["grams_min"] is not None
            else None
        )

        print(
            "Maximum grams:",
            round(result["grams_max"], 4)
            if result["grams_max"] is not None
            else None
        )

        print(
            "USDA portion:",
            result["portion_description"]
        )

        print(
            "Conversion source:",
            result["conversion_source"]
        )

        print(
            "Assumptions:",
            result["assumptions"]
        )

        print("Status:", status)

        print("Reason:", result["reason"])

    print("\n" + "=" * 60)
    print("PORTION CONVERSION TEST SUMMARY")
    print("=" * 60)

    print("Total tests:", len(tests))

    for status, count in counts.items():

        print(
            f"{status:25s}: {count}"
        )

    resolved = counts.get(
        "resolved",
        0
    )

    ranges = counts.get(
        "resolved_range",
        0
    )

    print(
        "\nSingle mass conversion coverage:",
        f"{resolved / len(tests) * 100:.2f}%"
    )

    print(
        "Overall mass conversion coverage:",
        f"{(resolved + ranges) / len(tests) * 100:.2f}%"
    )

    print(
        "\nPortion conversion testing completed."
    )