# Raccoon Capture Data Science & AI Research Pipeline Specification

## Project Goal

Build a complete end-to-end data science framework for raccoon capture analysis using capture records collected from **2022–2025** (~220 records/year).

The framework should automatically:

* Read raw Excel/CSV files
* Clean and standardize data
* Perform feature engineering
* Perform external data enrichment
* Build multiple machine learning models
* Perform statistical analysis
* Generate explainable AI results
* Generate publication-quality visualizations
* Export datasets and trained models
* Generate reproducible reports

The system should be modular, configurable, and extensible for future years.

---

# Project Structure

```
project/
│
├── data/
│   ├── raw/
│   ├── processed/
│   ├── enriched/
│   └── external/
│
├── notebooks/
│
├── src/
│   ├── preprocessing.py
│   ├── geocoding.py
│   ├── enrichment.py
│   ├── feature_engineering.py
│   ├── statistical_analysis.py
│   ├── visualization.py
│   ├── modeling.py
│   ├── optimization.py
│   ├── explainability.py
│   ├── dashboard.py
│   └── utils.py
│
├── models/
│
├── outputs/
│   ├── figures/
│   ├── reports/
│   ├── maps/
│   ├── tables/
│   └── predictions/
│
└── config.yaml
```

---

# Required Python Libraries

Core

* pandas
* numpy
* scipy

Visualization

* matplotlib
* plotly
* folium
* geopandas
* contextily

Machine Learning

* scikit-learn
* xgboost
* lightgbm
* catboost

Explainable AI

* shap
* lime

Time Series

* prophet
* statsmodels

Optimization

* scipy.optimize
* pymoo
* ortools

GIS

* geopy
* osmnx
* rasterio
* shapely

Clustering

* hdbscan
* scikit-learn

Dashboard

* streamlit

Optional

* torch
* tensorflow

---

# Raw Dataset

Columns

```
Capture Date
Capture Time
Tool
Address
District
Sex
Body Length
Weight
```

---

# Step 1

Data Cleaning

Automatically

* detect encoding
* parse Japanese Reiwa dates
* convert to datetime
* convert time
* remove duplicates
* detect impossible values
* handle missing values
* standardize district names
* standardize address strings
* standardize sex labels

Generate cleaning report.

---

# Step 2

Temporal Feature Engineering

Generate

Year

Month

Quarter

Season

Week of year

Day of month

Day of week

Weekend

Holiday

Hour

Minute

Morning

Afternoon

Evening

Night

Days since first capture

Days since previous capture

Days until next capture

Capture order

Monthly cumulative capture

Weekly cumulative capture

Rolling 7-day captures

Rolling 30-day captures

Rolling 90-day captures

Capture frequency

Capture interval

---

# Step 3

Biological Features

Generate

Body Condition Index

Weight / Length

Weight / Length²

BMI-like index

Estimated age class

Juvenile

Subadult

Adult

Length class

Weight class

Sex × Length

Sex × Weight

Sex × Body Condition

Outlier indicator

Growth percentile

---

# Step 4

Historical Features

For every district

Generate

Previous day captures

Previous week captures

Previous month captures

Previous year captures

Same month previous year

Rolling mean

Rolling median

Rolling standard deviation

Rolling variance

Growth rate

Trend slope

Moving average

Capture momentum

Capture streak

Consecutive capture days

District cumulative captures

District yearly captures

District monthly captures

District yearly growth

---

# Step 5

Spatial Feature Engineering

Geocode every address.

Store

Latitude

Longitude

Elevation

Slope

Coordinate precision

Administrative boundaries

Distance to city center

Distance to district center

Distance to nearest road

Distance to nearest river

Distance to nearest forest

Distance to farmland

Distance to park

Distance to school

Distance to residential area

Distance to industrial area

Distance to railway

Distance to garbage collection

Distance to convenience store

Distance to restaurant

Distance to water body

Distance to mountain

Land cover category

Land cover percentage

Population density

Building density

Road density

River density

NDVI

Satellite vegetation index

---

# Step 6

Weather Enrichment

Based on

Date

Time

Latitude

Longitude

Retrieve

Temperature

Humidity

Rainfall

Snowfall

Wind speed

Wind direction

Pressure

Cloud cover

Visibility

Sunrise

Sunset

Day length

Hours after sunset

Hours before sunrise

Moon phase

Moon illumination

Moonrise

Moonset

---

# Step 7

Ecological Features

Generate

Breeding season

Food season

Harvest season

Migration period

Temperature anomaly

Rain anomaly

Dry period

Wet period

Vegetation class

Habitat suitability score

---

# Step 8

District Statistics

Compute

Average body length

Average weight

Median

Variance

Standard deviation

Male ratio

Female ratio

Juvenile ratio

Average capture hour

Average capture month

Capture density

Capture trend

Population proxy

Health index

---

# Step 9

Spatial Statistics

Perform

Kernel Density Estimation

DBSCAN

HDBSCAN

Hotspot analysis

Moran's I

Getis-Ord Gi*

Voronoi

Spatial autocorrelation

Heatmap generation

Risk map generation

---

# Step 10

Machine Learning Tasks

## Regression

Predict

Weight

Body length

Future capture count

Models

Linear Regression

Random Forest

XGBoost

LightGBM

CatBoost

Neural Network

Evaluate

RMSE

MAE

MAPE

R²

---

## Classification

Predict

Sex

Age class

Body condition

High-risk district

Hotspot

Models

Logistic Regression

Random Forest

XGBoost

LightGBM

CatBoost

SVM

MLP

Evaluate

Accuracy

Precision

Recall

F1

ROC AUC

PR AUC

Confusion Matrix

Calibration Curve

---

## Clustering

KMeans

DBSCAN

HDBSCAN

Agglomerative

Gaussian Mixture

Visualize

PCA

UMAP

t-SNE

---

## Anomaly Detection

Isolation Forest

Local Outlier Factor

One-Class SVM

Autoencoder

---

## Time Series

Forecast

Monthly captures

District captures

Seasonality

Trend

Models

ARIMA

SARIMA

Prophet

LSTM

Temporal Fusion Transformer

---

# Step 11

Explainable AI

Generate

SHAP

Feature importance

Permutation importance

Partial dependence

ICE plots

Counterfactual explanations

LIME

---

# Step 12

Optimization

Optimize

Trap locations

Inspection routes

Budget

Personnel

Algorithms

Genetic Algorithm

NSGA-II

Particle Swarm

Integer Programming

OR-Tools

Output

Optimal trap deployment map

---

# Step 13

Statistical Analysis

Perform

t-test

ANOVA

Chi-square

Mann-Whitney

Kruskal-Wallis

Pearson

Spearman

Regression diagnostics

Normality test

Stationarity test

---

# Step 14

Visualization

Generate publication-quality figures

Time series

Monthly captures

Yearly captures

District comparison

Heatmaps

Capture maps

GIS maps

Kernel density maps

Sex ratio

Weight distribution

Length distribution

Correlation matrix

SHAP summary

Feature importance

Cluster visualization

Forecast plots

Interactive Plotly dashboards

Folium maps

---

# Step 15

Dashboard

Build a Streamlit dashboard

Pages

Overview

Interactive Map

Capture Explorer

District Analysis

ML Prediction

Forecast

Optimization

Explainable AI

Statistics

Data Download

---

# Step 16

Automatic Report

Generate

PDF

Markdown

HTML

Include

Dataset summary

Cleaning report

Feature engineering summary

Statistical analysis

ML results

Figures

Tables

Model comparison

Feature importance

Conclusions

---

# Configuration

Everything should be configurable using YAML.

Examples

* rolling windows
* prediction targets
* weather provider
* geocoder provider
* coordinate system
* train/test split
* cross-validation strategy
* random seed

---

# Code Quality

Requirements

* Type hints
* Docstrings
* Logging
* Exception handling
* Unit tests
* Modular architecture
* Object-oriented design where appropriate
* Reproducible pipelines
* Command-line interface
* Notebook examples

---

# Deliverables

The coding agent should produce:

1. Cleaned dataset
2. Fully enriched dataset
3. Feature-engineered dataset
4. GIS dataset
5. Statistical analysis outputs
6. Publication-quality figures
7. Interactive maps
8. Trained ML models
9. Hyperparameter tuning results
10. Explainability reports
11. Optimization results
12. Streamlit dashboard
13. PDF/HTML/Markdown research report
14. Saved models (pickle/joblib)
15. Reproducible end-to-end pipeline executable with a single command

---

# Research Objectives Supported

The framework should support research in:

1. Spatio-temporal hotspot prediction
2. Wildlife population trend analysis
3. Habitat preference modeling
4. Capture success prediction
5. Ecological and seasonal behavior analysis
6. Animal health and body condition assessment
7. Explainable AI for wildlife management
8. Time-series forecasting of capture activity
9. Trap placement optimization
10. GIS-based decision support systems
11. Anomaly detection in wildlife capture records
12. Statistical ecology and population structure analysis
13. Interactive visualization for policymakers
14. Decision support for invasive species management
15. Publication-ready analyses suitable for ecological, GIS, machine learning, and conservation journals
