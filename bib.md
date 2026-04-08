# Literature Research Log

## Search Information
- **Database**: Google Scholar
- **Search Equations**: 
  -  `"automated characterization" AND "plastic waste" AND "weight"`
  -  `"deep learning" AND "plastic packaging" AND "weight estimation"`
  - `"packaging mass prediction" AND "waste sorting"`

## Reflections on Search Effectiveness

Based on the initial research rounds, here is a summary of keyword effectiveness to optimize future searches:

- **Keywords to Include**: 
    - Specific contexts like `retail packaging`, `consumer goods`, `waste sorting plant`, and `FMCG` (Fast-Moving Consumer Goods). 
    - Metrics like `mass distribution` or `material composition` are more effective than general "weight."
- **Keywords to Avoid (or Use with Caution)**: 
    - `weight estimation`: High risk of retrieving aerospace or structural engineering papers (e.g., NASA aircraft mass).
    - `plastic pollution`: Frequently leads to marine debris or environmental policy papers rather than packaging data.
    - `chemical recycling`: Often leads to catalyst and molecular-level research.
- **Unsuccessful Search Combinations (No Results)**:
    - `"Receipt" AND "Plastic" AND "estimate"`, `"household packaging waste" AND "purchase data" OR "grocery shopping"`: Yielded no results on Web of Science and other websites
    - `"Receipt" AND "Plastic"`: Yielded no results on Web of Science, indicating that this specific intersection is not a previously covered topic in academic literature.
    - Material Prediction / Missing Data Imputation (`"missing value imputation" AND "product attributes" OR "packaging materials"`): Yielded no relevant results, further proving the novelty of predicting plastic characteristics directly from unstructured grocery receipts.
- **Strategy Note**: Combining "Packaging" with "Retail" or "Sorting" yields higher precision than combining it with general AI terms like "Deep Learning" alone, which often leads to unrelated sensory food analysis.

## Paper Analysis (Near or Far)

### [Near] Customer response to carbon labelling of groceries (Vanclay, Jerome K; Shortiss, John; Aulsebrook, Scott Gillespie, Angus M; et al., 2011)
- **Relation**: Direct / Near.
- **Why**: This paper is crucial to justify the need for our application. It demonstrates that just as consumers responded positively to CO2 emission labels and adjusted their purchasing habits, providing clear metrics on the plastic quantity of their purchases will likely drive a similar positive reaction and behavioral change.
- **Utility**: Provides a foundational justification for the project's existence and societal/environmental value.
- **Link**: [PDF Link](https://researchportal.scu.edu.au/esploro/outputs/journalArticle/Customer-response-to-carbon-labelling-of/991012821742902368/filesAndLinks?index=0)
- **Database**: Google Scholar
- **Search Equations**: `"retail transaction data" OR "point-of-sale data" AND "environmental impact"`

### [Near] Sorting Efficiency of Rigid Polyolefin Packaging Waste (Morhardt et al., 2024)
- **Relation**: Direct.
- **Why**: This empirical study at an Austrian sorting plant provides extensive data on the material composition of food packaging based on its shape (e.g., trays, bottles).
- **Utility**: It serves as a quantitative foundation for defining standard weights and material compositions in our feature engineering process for the weight estimation model.
- **Database**: Google Scholar
- **Search Equations**: `"automated characterization" AND "plastic waste" AND "weight"`

### [Near] Waterborne nanoplastics and microplastics (Wang et al., 2026)
- **Relation**: Conceptually Near.
- **Why**: It demonstrates that **Random Forest** is highly effective for plastic classification, providing theoretical justification for our algorithm selection.
- **Utility**: The paper's discussions on training data noise and domain shifts (handling unknown data) mirror the challenges we face in receipt analysis.
- **Database**: Google Scholar
- **Search Equations**: `"automated characterization" AND "plastic waste" AND "weight"`

### [Far] NASA Lift-Plus-Cruise Air Taxi (Van Schie et al., 2025)
- **Relation**: Completely Far.
- **Why**: This is a study on multidisciplinary design optimization for aerospace engineering, focusing on aircraft design rather than plastic mass estimation.
- **Analysis**: While it was flagged by keywords like "Optimization" and "Weight," the actual subject is the structural design of air taxis.
- **Database**: Google Scholar
- **Search Equations**: `"automated characterization" AND "plastic waste" AND "weight"`

### [Far] AI-Driven Exploration of Lewis Acid–Base Catalysts (Yu et al., 2026)
- **Relation**: Far.
- **Why**: This paper focuses on using AI to discover catalysts for the chemical recycling (depolymerization) of PET.
- **Analysis**: The research concerns "chemical efficiency" in the recycling process rather than the "identification or quantification" of plastic from consumer packaging data.
- **Database**: Google Scholar
- **Search Equations**: `"automated characterization" AND "plastic waste" AND "weight"`

### [Far] Grand Challenges in Polymer Science (Jayaraman & Klok, 2023)
- **Relation**: Far.
- **Why**: An editorial overview of broad future directions in polymer science.
- **Analysis**: While it provides conceptual background on sustainability, it lacks the specific data or computational models required for plastic mass estimation.
- **Database**: Google Scholar
- **Search Equations**: `"automated characterization" AND "plastic waste" AND "weight"`

### [Far] Plastic Pollution in Seas and Oceans (Topouzelis & Tsakalogianni, 2024)
- **Relation**: Completely Far.
- **Why**: This paper focuses on marine environmental policy and remote sensing techniques for detecting floating litter in oceans.
- **Analysis**: It was caught by the "plastic" and "characterization" keywords, but the scale is macro (marine debris) rather than micro (consumer packaging weight).
- **Database**: Google Scholar
- **Search Equations**: `"deep learning" AND "plastic packaging" AND "weight estimation"`

### [Far] Emerging Energy-Efficient Technologies for Food Preservation (Teymouri et al., 2026)
- **Relation**: Far.
- **Why**: A review of food preservation technologies (e.g., cold plasma, high pressure) and their carbon footprints.
- **Analysis**: While it mentions "packaging" in the context of food safety and sustainability, it does not provide any models or data for estimating the mass of plastic materials.
- **Database**: Google Scholar
- **Search Equations**: `"deep learning" AND "plastic packaging" AND "weight estimation"`

### [Far] Technological tools for measurement of sensory characteristics in food (Martinez-Velasco et al., 2024)
- **Relation**: Far.
- **Why**: This review discusses electronic noses, tongues, and computer vision for analyzing the sensory attributes (color, shape, taste) of food.
- **Analysis**: Although it mentions "Computer Vision" and "Deep Learning" for food analysis, the focus is on sensory quality assessment rather than the physical quantification of the packaging itself.
- **Database**: Google Scholar
- **Search Equations**: `"deep learning" AND "plastic packaging" AND "weight estimation"`

### [Near] Sorting Efficiency of Rigid Polyolefin Packaging Waste (Morhardt et al., 2024)
- **Relation**: Direct.
- **Why**: This research analyzes the physical composition and mass of rigid plastic packaging (PP, PE) from a sorting plant, which is exactly the kind of data needed to characterize packaging based on product types.
- **Utility**:Same file in “"automated characterization" AND "plastic waste" AND "weight"“ The "product characterization" in this paper provides empirical weight distributions for bottles and trays, which will be used to calibrate our mass estimation model.
- **Database**: Google Scholar
- **Search Equations**: `"machine learning" AND "packaging mass" AND "product characterization"`

### [Far] NASA Lift-Plus-Cruise Air Taxi (Van Schie et al., 2025)
- **Relation**: Completely Far.
- **Why**: This paper deals with the multidisciplinary optimization of aerospace structures, specifically the mass and performance of electric aircraft.
- **Analysis**: Same file in “"automated characterization" AND "plastic waste" AND "weight"“ It was retrieved because the terms "mass" and "characterization" were used in the context of aircraft components rather than consumer packaging.
- **Database**: Google Scholar
- **Search Equations**: `"machine learning" AND "packaging mass" AND "product characterization"`