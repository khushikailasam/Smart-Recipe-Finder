
# Smart Recipe Finder

### AI-Powered Hybrid Recipe Recommendation and Intelligent Kitchen Management System

Smart Recipe Finder is an intelligent web-based application that recommends recipes based on available ingredients, nutritional requirements, dietary preferences and cooking constraints.

The system combines exact ingredient matching, Word2Vec embeddings, self-supervised contrastive learning and hybrid ranking to provide practical and personalised recipe recommendations.

---

## Academic Project Details

| Particular | Details |
|---|---|
| Student 1 | Khushi Kailasam |
| Roll Number | AP26122040024 |
| Student 2 | Kandimalla Dikshitha |
| Roll Number | AP26122040022 |
| Programme | M.Tech |
| Course | AML505 - Advanced Python Programming Lab |
| Supervisor | Dr. Soma Chatterjee |
| University | SRM University - Andhra Pradesh |
| Year | 2026 |

---

## Project Objectives

- Recommend recipes using available household ingredients.
- Improve recipe retrieval through semantic ingredient representations.
- Prioritise recipes requiring fewer additional ingredients.
- Provide calorie-based and nutritional filtering.
- Support dietary preferences and allergen exclusions.
- Improve computational efficiency through optimised retrieval.
- Integrate recipe recommendations with intelligent kitchen management.

---

## Key Features

### Intelligent Recipe Recommendation

- Ingredient-based recipe discovery
- Exact and semantic ingredient matching
- Hybrid recommendation ranking
- Essential ingredient prioritisation
- Ingredient substitution support
- Missing ingredient identification
- Pantry utilisation scoring

### Nutrition and Dietary Preferences

- Maximum calorie filtering
- Protein, carbohydrate and fat filtering
- Sugar and sodium filtering
- Vegetarian and vegan preferences
- Allergen-based ingredient exclusions
- Custom ingredients to avoid
- Cuisine and meal-type preferences

### Intelligent Kitchen Dashboard

- Personal pantry management
- Meal planning
- Shopping list generation
- Favourite recipes
- Cooking history
- Kitchen analytics
- Recipe comparison
- Personalised preferences
- Ingredient expiry prioritisation

### Advanced Search

- Maximum cooking duration
- Minimum recipe rating
- Maximum missing ingredients
- Required ingredients
- Preferred ingredients
- Nutritional goals

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Flask | Web application framework |
| SQLite | Recipe database management |
| NumPy | Numerical computation and inference |
| Word2Vec | Ingredient representation |
| PyTorch | Contrastive model training |
| HTML | Website structure |
| CSS | Website styling |
| JavaScript | Interactive frontend |
| Google Colab | Machine learning model training |
| GitHub | Source code management |

---

## System Architecture

```mermaid
flowchart TD
    A[User Ingredients and Preferences] --> B[Flask Backend]
    B --> C[Ingredient Normalisation]
    C --> D[Exact Ingredient Retrieval]
    C --> E[Semantic Ingredient Matching]
    D --> F[Hybrid Ranking Engine]
    E --> F
    F --> G[Dietary and Nutritional Filtering]
    G --> H[Preference and Pantry Scoring]
    H --> I[Ranked Recipe Recommendations]
    J[(SQLite Recipe Database)] --> D
    K[Trained Ingredient Embeddings] --> E
    I --> L[Intelligent Kitchen Dashboard]
```

---

## Research Methodology

The recommendation system was developed through the following stages:

1. Recipe dataset collection and preprocessing.
2. Removal of incomplete and duplicate records.
3. Ingredient normalisation and standardisation.
4. Development of an exact ingredient matching baseline.
5. Essential ingredient identification.
6. Word2Vec ingredient embedding training.
7. Self-supervised contrastive encoder training.
8. Hybrid recommendation ranking.
9. Database indexing and retrieval optimisation.
10. Integration of nutritional and dietary constraints.
11. Flask-based website development.
12. Experimental performance evaluation.

---

## Datasets

### Eight Portions Recipe Dataset

Used for ingredient representation learning, baseline development and recommendation experiments.

| Parameter | Value |
|---|---:|
| Original recipe records | 125,164 |
| Cleaned recipe records | 121,825 |
| Model training corpus | 121,613 |
| Ingredient embedding vocabulary | 11,119 |

Dataset source:

https://eightportions.com/datasets/Recipes/

### Food.com Recipes and User Interactions

Used for the final application, nutritional filtering and recipe discovery.

| Parameter | Value |
|---|---:|
| Original recipe records | 231,637 |
| Successfully imported recipes | 231,354 |
| Recipe ingredient entries | 2,094,988 |
| User interaction records | 1,132,367 |
| Recipes with calorie information | 231,354 |

Dataset source:

https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions

The original datasets and generated databases are not included in this repository because of their size.

Food.com nutrient values are retained according to the dataset's original representation. Serving counts and ingredient quantities are not available in the selected dataset.

---

## Machine Learning Models

### Word2Vec

| Parameter | Configuration |
|---|---|
| Architecture | Skip-gram |
| Embedding dimensions | 100 |
| Context window | 10 |
| Training epochs | 30 |
| Minimum token frequency | 5 |
| Vocabulary size | 11,119 |

### Contrastive Learning Encoder

| Parameter | Configuration |
|---|---|
| Input dimensions | 100 |
| Hidden layer dimensions | 128 |
| Output embedding dimensions | 64 |
| Activation function | ReLU |
| Optimiser | Adam |
| Learning rate | 0.001 |
| Triplet loss margin | 0.3 |
| Batch size | 256 |
| Training epochs | 20 |

The contrastive encoder produces compact recipe representations for efficient semantic retrieval.

The trained models, encoder weights and generated embeddings are included in the `models/` directory.

---

## Experimental Results

### Essential Ingredient-Aware Ranking

| Evaluation Metric | Baseline | Enhanced Ranking |
|---|---:|---:|
| Complete recipe coverage | 5% | 31% |
| Mean missing ingredients | 2.02 | 1.36 |
| Average recipe ingredient coverage | 62.24% | 68.19% |

The enhanced ranking method prioritised recipes that could be prepared with fewer additional ingredients.

- Complete recipe coverage increased by 6.2 times.
- Mean missing ingredients decreased by approximately 32.67%.
- Average recipe ingredient coverage increased by 5.95 percentage points.

### Exact Retrieval Optimisation

| Metric | Original | Optimised |
|---|---:|---:|
| Average retrieval time | 1972.36 ms | 139.22 ms |

- Retrieval speed improvement: 14.17x
- Latency reduction: 92.94%
- Identical results across all 20 evaluated queries

### Hybrid Retrieval Optimisation

| Metric | Original | Optimised |
|---|---:|---:|
| Average retrieval time | 402.04 ms | 232.06 ms |

- Speed improvement: 1.73x
- Latency reduction: 42.28%

### Semantic Recipe Recovery

| Metric | Word2Vec | Contrastive Encoder |
|---|---:|---:|
| Embedding dimensions | 100 | 64 |
| Top-1 recovery | 94.8% | 93.4% |
| Top-5 recovery | 98.8% | 98.4% |
| Top-10 recovery | 99.2% | 98.8% |
| Average retrieval latency | 5.73 ms | 3.47 ms |

The contrastive encoder reduced embedding dimensionality by 36% and retrieval latency by approximately 39.44%, while maintaining high recipe recovery.

These results were obtained from individual research experiments. They do not represent an end-to-end accuracy or latency benchmark of the final Food.com web application.

---

## Repository Structure

```text
Smart-Recipe-Finder/
|
|-- models/
|   |-- word2vec.model
|   |-- ingredient_embeddings.npy
|   |-- embedding_vocabulary.json
|   |-- contrastive_model.pt
|   |-- contrastive_weights.npz
|   |-- recipe_embeddings.npy
|   |-- recipe_embedding_ids.npy
|   |-- foodcom_embeddings.npz
|   |-- dataset_splits.json
|   |-- Training and evaluation artefacts
|
|-- research/
|   |-- advanced.py
|   |-- baseline.py
|   |-- dietary.py
|   |-- enhanced_ranker.py
|   |-- enhanced_ranker_v2.py
|   |-- enhanced_ranker_v3.py
|   |-- essential_ingredients.py
|   |-- foodcom_engine.py
|   |-- hybrid_engine.py
|   |-- optimized_hybrid.py
|   |-- semantic_engine.py
|   |-- substitution_engine.py
|   |-- import_foodcom.py
|   |-- Additional research scripts
|
|-- results/
|   |-- Experimental evaluation results
|
|-- templates/
|   |-- index.html
|
|-- app.py
|-- requirements.txt
|-- README.md
|-- .gitignore
```

---

## Installation and Execution

### Prerequisites

- Python 3.12
- pip
- Internet browser
- Required recipe databases
- Trained model artefacts (included in the repository)

### Step 1: Download the Repository

Download the source code using the Code button and Download ZIP option.

Alternatively, clone the repository:

```bash
git clone https://github.com/khushikailasam/Smart-Recipe-Finder.git
cd Smart-Recipe-Finder
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

Activate the environment on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

For macOS or Linux:

```bash
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Prepare Datasets and Databases

The trained machine learning models, encoder weights and embeddings are included in the `models/` directory.

The original datasets and generated SQLite databases are excluded due to their large file sizes.

Download the datasets from the sources listed in the Datasets section and prepare the required databases using the research scripts.

Database files referenced by the recommendation engines:

- `data/foodcom.db`
- `data/recipes.db`

The generated databases must be compatible with the uploaded model embeddings and recipe ID mappings.

Database preparation is required before launching the application.

### Step 5: Launch the Application

After completing the database setup, run:

```bash
python app.py
```

Open the following address in your browser:

```text
http://127.0.0.1:5000
```

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | Main application interface |
| GET | /api/health | Application and database status |
| POST | /api/recommend | Generate recipe recommendations |
| GET | /api/recipe/{id} | Retrieve individual recipe details |

---

## Research Contribution

This project extends ingredient-only recipe recommendation through the integration of:

- Essential ingredient-aware ranking
- Exact and semantic hybrid retrieval
- Nutritional constraint filtering
- Dietary preference management
- Optimised database retrieval
- Ingredient substitution
- Personalised kitchen management
- Interactive web-based recipe discovery

The application brings recommendation research and practical kitchen management into a unified platform.

---

## Primary Research Reference

Ashraf and Maduranga (2025).

"Ingredient-Only Recipe Recommendation via Self-Supervised Contrastive Learning for Sustainable Cooking."

Journal of Future AI and Technologies.

DOI: https://doi.org/10.62411/faith.3048-3719-98

---

## Important Notes

- Nutritional information depends on the original dataset.
- Allergen filtering is based on available ingredient descriptions and cannot guarantee allergen safety or absence of cross-contamination.
- The application is intended for academic research and demonstration.
- Trained machine learning models and embeddings are included in the repository.
- Large datasets and SQLite databases require separate preparation.
- The repository contains the source code, research implementation, trained models and experimental results.
- The application requires database setup before it can be executed on a new system.

---

## Authors

This project was collaboratively developed by:

| Name | Roll Number |
|---|---|
| Khushi Kailasam | AP26122040024 |
| Kandimalla Dikshitha | AP26122040022 |

**Programme:** M.Tech

**Institution:** SRM University - Andhra Pradesh

**Course:** AML505 - Advanced Python Programming Lab

### Project Supervisor

**Dr. Soma Chatterjee**

SRM University - Andhra Pradesh

---

## Acknowledgements

We express our sincere gratitude to our project supervisor, Dr. Soma Chatterjee, for the guidance, encouragement and academic support provided throughout the development of this project.

We also acknowledge the researchers and dataset contributors whose work provided the foundation for our recipe recommendation system.

---

Developed collaboratively as part of the Advanced Python Programming Lab academic research project at SRM University - Andhra Pradesh, 2026.
