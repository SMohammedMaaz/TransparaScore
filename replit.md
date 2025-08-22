# TransparaScore - Explainable Credit Intelligence

## Overview

TransparaScore is a real-time explainable credit intelligence platform designed for financial institutions, traders, and regulators. The system processes both structured financial data (stock prices, financial statements) and unstructured data (news articles, sentiment) to generate transparent, real-time creditworthiness scores with detailed explanations.

The platform addresses the limitations of traditional credit rating agencies by providing:
- Real-time credit score updates based on market events
- Complete transparency through SHAP-based explainability 
- Multi-source data integration (financial metrics, news sentiment, market data)
- Interactive dashboard for analysts and decision makers

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Streamlit-based Web Interface**: Multi-page dashboard with components for score viewing, feature analysis, news monitoring, and alerts
- **Interactive Visualizations**: Plotly-based charts and graphs for score trends, risk distributions, and feature importance
- **Real-time Updates**: Dashboard refreshes automatically to display latest credit scores and market events

### Backend Architecture
- **Modular Service Design**: Separate services for data ingestion, ML modeling, NLP processing, and explainability
- **Background Processing**: APScheduler handles periodic data updates and model retraining
- **Database Layer**: SQLAlchemy ORM with PostgreSQL for structured data storage

### Data Processing Pipeline
- **Multi-source Ingestion**: Yahoo Finance API for stock data, Alpha Vantage for fundamentals, News API for sentiment
- **Feature Engineering**: Automated calculation of financial ratios, sentiment scores, and market indicators
- **Incremental Processing**: Real-time updates without full data reprocessing

### Machine Learning Framework
- **Ensemble Models**: Random Forest and Gradient Boosting for robust credit scoring
- **Explainable AI**: SHAP (SHapley Additive exPlanations) for transparent feature attribution
- **Model Versioning**: Tracked model performance and automatic retraining triggers

### Database Schema
- **Company**: Core entity with sector, market cap, and basic information
- **FinancialData**: Time-series financial metrics and calculated ratios
- **CreditScore**: Historical credit scores with timestamps and versions
- **ScoreExplanation**: SHAP values and feature contributions for each score
- **NewsItem**: News articles with sentiment analysis and company associations
- **Alert**: Risk-based notifications for significant score changes

## External Dependencies

### Data Providers
- **Yahoo Finance API**: Real-time stock prices, market data, and basic company information
- **Alpha Vantage API**: Detailed financial statements and fundamental data
- **News API**: Financial news articles and press releases for sentiment analysis

### Machine Learning Stack
- **scikit-learn**: Core ML algorithms for credit scoring models
- **SHAP**: Model explainability and feature importance calculation
- **Transformers (Hugging Face)**: FinBERT model for financial sentiment analysis
- **TextBlob**: Fallback sentiment analysis library

### Infrastructure
- **PostgreSQL**: Primary database for all structured data storage
- **APScheduler**: Background job scheduling for data updates and model training
- **Streamlit**: Web framework for interactive dashboard interface
- **Plotly**: Advanced charting and visualization library

### Development Tools
- **SQLAlchemy**: Database ORM and connection management
- **Pandas/NumPy**: Data manipulation and numerical processing
- **joblib**: Model serialization and persistence
- **logging**: Application monitoring and error tracking