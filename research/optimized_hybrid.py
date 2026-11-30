import time
import re

from functools import lru_cache
from copy import deepcopy

from hybrid_engine import HybridEngine, display_summary

import enhanced_ranker_v2 as v2
import enhanced_ranker as v1
import ingredient_refinement as refinement


original_classify = v2.classify_enhanced
original_title_match = refinement.title_match


@lru_cache(maxsize=100000)
def cached_title_match(ingredient, title):

    return original_title_match(
        ingredient,
        title
    )


@lru_cache(maxsize=20000)
def cached_classification(title, ingredients):

    return original_classify(
        title,
        list(ingredients)
    )


def optimized_classify(title, ingredients):

    return deepcopy(
        cached_classification(
            title,
            tuple(ingredients)
        )
    )


@lru_cache(maxsize=50000)
def cached_regex(pattern):

    return re.compile(pattern)


@lru_cache(maxsize=100000)
def optimized_title_match(ingredient, title):

    canonical = refinement.refine_ingredient(
        ingredient
    )

    normalized_title = refinement.title_normalize(
        title
    )

    if not canonical:
        return False

    variants = [canonical]

    variants.extend(
        refinement.TITLE_VARIANTS.get(
            canonical,
            []
        )
    )

    for variant in variants:

        normalized_variant = (
            refinement.title_normalize(variant)
        )

        pattern = (
            r"\b"
            + re.escape(normalized_variant)
            + r"(?:s|es)?\b"
        )

        if cached_regex(pattern).search(
            normalized_title
        ):

            return True

    return False


class OptimizedHybridEngine(HybridEngine):

    def __init__(self):

        super().__init__()

        print(
            "Optimized classification cache initialized."
        )


    def recommend(self, ingredients, top_k=5):

        previous_classifier = v2.classify_enhanced
        previous_title_match = v2.title_match

        try:

            v2.classify_enhanced = optimized_classify

            v2.title_match = optimized_title_match

            return super().recommend(
                ingredients,
                top_k
            )

        finally:

            v2.classify_enhanced = previous_classifier

            v2.title_match = previous_title_match


def display_cache_statistics():

    print("\n" + "=" * 60)
    print("OPTIMIZATION CACHE STATISTICS")
    print("=" * 60)

    caches = [
        ("Recipe classification", cached_classification),
        ("Title matching", optimized_title_match),
        ("Compiled regex", cached_regex)
    ]

    for name, function in caches:

        info = function.cache_info()

        total = info.hits + info.misses

        hit_rate = (
            info.hits / total * 100
            if total else 0
        )

        print("\nCache:", name)
        print("Hits:", info.hits)
        print("Misses:", info.misses)
        print("Current size:", info.currsize)
        print("Hit rate:", f"{hit_rate:.2f}%")


if __name__ == "__main__":

    print("=" * 60)
    print("OPTIMIZED HYBRID RECOMMENDATION ENGINE")
    print("=" * 60)

    engine = OptimizedHybridEngine()

    user_input = input(
        "\nEnter available ingredients: "
    )

    ingredients = [
        ingredient.strip()
        for ingredient in user_input.split(",")
        if ingredient.strip()
    ]

    start = time.perf_counter()

    results, statistics = engine.recommend(
        ingredients,
        top_k=5
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    v1.display_results(results)

    display_summary(
        results,
        statistics,
        elapsed
    )

    print("\n" + "=" * 60)
    print("REPEATED QUERY PERFORMANCE")
    print("=" * 60)

    for trial in range(1, 4):

        start = time.perf_counter()

        repeated_results, _ = engine.recommend(
            ingredients,
            top_k=5
        )

        repeated_elapsed = (
            time.perf_counter() - start
        ) * 1000

        identical = (
            results == repeated_results
        )

        print(
            f"Trial {trial}: "
            f"{repeated_elapsed:.2f} ms | "
            f"Identical results: {identical}"
        )

    display_cache_statistics()

    print("\nOptimized hybrid recommendation completed.")