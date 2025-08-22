import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional, Any
import logging
from datetime import datetime
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeRegressor
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
import joblib
from database.connection import get_db_session
from database.models import Company, FinancialData, CreditScore, NewsItem, ModelPerformance
from utils.config import Config
from utils.helpers import normalize_financial_data

# Optional SHAP import for explainability
try:
    import shap
    HAS_SHAP = True
except ImportError:
    HAS_SHAP = False

logger = logging.getLogger(__name__)

class CreditScoringModel:
    def __init__(self):
        self.config = Config()
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = []
        self.model_version = "1.0"
        self.explainer = None
        
    def prepare_features(self, financial_data: pd.DataFrame, news_data: pd.DataFrame = None) -> pd.DataFrame:
        """Prepare feature matrix from financial and news data"""
        features = pd.DataFrame()
        
        try:
            # Financial features
            if not financial_data.empty:
                features['debt_to_equity'] = financial_data['debt_to_equity'].fillna(0)
                features['current_ratio'] = financial_data['current_ratio'].fillna(1)
                features['return_on_assets'] = financial_data['return_on_assets'].fillna(0)
                features['interest_coverage'] = financial_data['interest_coverage'].fillna(1)
                features['revenue_growth'] = financial_data['revenue_growth'].fillna(0)
                
                # Market-based features
                features['market_cap_log'] = np.log(financial_data['market_cap'].fillna(1) + 1)
                features['stock_volatility'] = 0.0  # Placeholder - would calculate from price history
                
                # Liquidity features
                features['cash_ratio'] = financial_data['current_assets'] / financial_data['current_liabilities'].replace(0, 1)
                features['asset_turnover'] = financial_data['total_revenue'] / financial_data['total_assets'].replace(0, 1)
            
            # News sentiment features
            if news_data is not None and not news_data.empty:
                # Aggregate news sentiment by company and recent time period
                news_agg = news_data.groupby('company_id').agg({
                    'sentiment_score': ['mean', 'std', 'count'],
                    'relevance_score': 'mean',
                    'credit_impact': ['mean', 'sum']
                }).fillna(0)
                
                features['news_sentiment_mean'] = news_agg[('sentiment_score', 'mean')]
                features['news_sentiment_std'] = news_agg[('sentiment_score', 'std')]
                features['news_count'] = news_agg[('sentiment_score', 'count')]
                features['news_relevance'] = news_agg[('relevance_score', 'mean')]
                features['news_credit_impact'] = news_agg[('credit_impact', 'sum')]
            else:
                # Default news features when no news data available
                features['news_sentiment_mean'] = 0.0
                features['news_sentiment_std'] = 0.0
                features['news_count'] = 0.0
                features['news_relevance'] = 0.0
                features['news_credit_impact'] = 0.0
            
            # Handle infinite and NaN values
            features = features.replace([np.inf, -np.inf], np.nan)
            features = features.fillna(0)
            
            self.feature_names = list(features.columns)
            
            return features
            
        except Exception as e:
            logger.error(f"Error preparing features: {str(e)}")
            return pd.DataFrame()
    
    def create_synthetic_target(self, features: pd.DataFrame) -> np.ndarray:
        """Create synthetic credit scores based on financial health indicators"""
        try:
            scores = np.zeros(len(features))
            
            # Base score
            base_score = 60
            
            # Adjust based on financial ratios
            # Current ratio (higher is better)
            scores += np.clip((features['current_ratio'] - 1.0) * 10, -15, 15)
            
            # Debt to equity (lower is better)
            scores -= np.clip(features['debt_to_equity'] * 5, -20, 20)
            
            # Return on assets (higher is better)
            scores += np.clip(features['return_on_assets'] * 100, -15, 15)
            
            # Interest coverage (higher is better, but cap the effect)
            scores += np.clip(np.log(features['interest_coverage'] + 1) * 5, -10, 10)
            
            # Market cap effect (larger companies generally more stable)
            scores += np.clip((features['market_cap_log'] - 20) * 2, -10, 10)
            
            # News sentiment effect
            scores += features['news_sentiment_mean'] * 5
            scores += np.clip(features['news_credit_impact'], -10, 10)
            
            # Add some noise for realism
            noise = np.random.normal(0, 3, len(features))
            scores += noise
            
            # Normalize to 0-100 scale
            scores = base_score + scores
            scores = np.clip(scores, self.config.SCORE_MIN, self.config.SCORE_MAX)
            
            return scores
            
        except Exception as e:
            logger.error(f"Error creating synthetic targets: {str(e)}")
            return np.full(len(features), 50.0)  # Default middle score
    
    def train_model(self, features: pd.DataFrame, target: np.ndarray, model_type: str = "random_forest") -> Dict[str, float]:
        """Train the credit scoring model"""
        try:
            if features.empty or len(target) == 0:
                raise ValueError("Empty features or target data")
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(
                features, target, test_size=0.2, random_state=42
            )
            
            # Scale features
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Initialize model based on type
            if model_type == "random_forest":
                self.model = RandomForestRegressor(
                    n_estimators=100,
                    max_depth=10,
                    random_state=42,
                    n_jobs=-1
                )
            elif model_type == "gradient_boosting":
                self.model = GradientBoostingRegressor(
                    n_estimators=100,
                    max_depth=6,
                    random_state=42
                )
            elif model_type == "decision_tree":
                self.model = DecisionTreeRegressor(
                    max_depth=10,
                    random_state=42
                )
            else:
                raise ValueError(f"Unknown model type: {model_type}")
            
            # Train model
            self.model.fit(X_train_scaled, y_train)
            
            # Make predictions
            y_pred_train = self.model.predict(X_train_scaled)
            y_pred_test = self.model.predict(X_test_scaled)
            
            # Calculate metrics
            metrics = {
                'train_rmse': np.sqrt(mean_squared_error(y_train, y_pred_train)),
                'test_rmse': np.sqrt(mean_squared_error(y_test, y_pred_test)),
                'train_r2': r2_score(y_train, y_pred_train),
                'test_r2': r2_score(y_test, y_pred_test),
                'train_mae': mean_absolute_error(y_train, y_pred_train),
                'test_mae': mean_absolute_error(y_test, y_pred_test)
            }
            
            # Cross-validation score
            cv_scores = cross_val_score(self.model, X_train_scaled, y_train, cv=5, scoring='r2')
            metrics['cv_r2_mean'] = cv_scores.mean()
            metrics['cv_r2_std'] = cv_scores.std()
            
            # Initialize SHAP explainer if available
            if HAS_SHAP:
                try:
                    if model_type in ["random_forest", "gradient_boosting"]:
                        self.explainer = shap.TreeExplainer(self.model)
                    else:
                        # Use sampling for other models
                        background = X_train_scaled[:min(100, len(X_train_scaled))]
                        self.explainer = shap.KernelExplainer(self.model.predict, background)
                    logger.info("SHAP explainer initialized successfully")
                except Exception as e:
                    logger.warning(f"Could not initialize SHAP explainer: {str(e)}")
                    self.explainer = None
            else:
                logger.info("SHAP not available, explainability features will use fallback methods")
                self.explainer = None
            
            logger.info(f"Model trained successfully. Test R²: {metrics['test_r2']:.3f}")
            return metrics
            
        except Exception as e:
            logger.error(f"Error training model: {str(e)}")
            return {}
    
    def predict_credit_score(self, features: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """Predict credit scores and confidence intervals"""
        try:
            if self.model is None:
                raise ValueError("Model not trained yet")
            
            # Scale features
            features_scaled = self.scaler.transform(features)
            
            # Make predictions
            predictions = self.model.predict(features_scaled)
            
            # Calculate confidence (based on model uncertainty for tree-based models)
            if hasattr(self.model, 'estimators_'):
                # For ensemble models, use prediction variance as confidence indicator
                individual_predictions = np.array([
                    estimator.predict(features_scaled) 
                    for estimator in self.model.estimators_[:10]  # Sample subset for efficiency
                ])
                prediction_std = np.std(individual_predictions, axis=0)
                confidence = 1.0 - np.clip(prediction_std / 20.0, 0, 1)  # Normalize to 0-1
            else:
                # Default confidence for non-ensemble models
                confidence = np.full(len(predictions), 0.8)
            
            # Clip predictions to valid range
            predictions = np.clip(predictions, self.config.SCORE_MIN, self.config.SCORE_MAX)
            
            return predictions, confidence
            
        except Exception as e:
            logger.error(f"Error making predictions: {str(e)}")
            return np.array([]), np.array([])
    
    def get_feature_importance(self) -> Dict[str, float]:
        """Get feature importance from the trained model"""
        try:
            if self.model is None or not self.feature_names:
                return {}
            
            if hasattr(self.model, 'feature_importances_'):
                importance_dict = dict(zip(self.feature_names, self.model.feature_importances_))
                # Sort by importance
                return dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True))
            else:
                return {}
                
        except Exception as e:
            logger.error(f"Error getting feature importance: {str(e)}")
            return {}
    
    def load_training_data(self) -> Tuple[pd.DataFrame, np.ndarray]:
        """Load training data from database"""
        try:
            with get_db_session() as session:
                # Get financial data
                financial_query = session.query(FinancialData).join(Company)
                financial_df = pd.read_sql(financial_query.statement, session.bind)
                
                if financial_df.empty:
                    logger.warning("No financial data found for training")
                    return pd.DataFrame(), np.array([])
                
                # Get news data
                news_query = session.query(NewsItem).join(Company)
                news_df = pd.read_sql(news_query.statement, session.bind)
                
                # Prepare features
                features = self.prepare_features(financial_df, news_df)
                
                # Create synthetic targets for training
                target = self.create_synthetic_target(features)
                
                return features, target
                
        except Exception as e:
            logger.error(f"Error loading training data: {str(e)}")
            return pd.DataFrame(), np.array([])
    
    def train_and_evaluate(self, model_type: str = "random_forest") -> bool:
        """Complete training and evaluation pipeline"""
        try:
            # Load data
            features, target = self.load_training_data()
            
            if features.empty:
                logger.error("No training data available")
                return False
            
            # Train model
            metrics = self.train_model(features, target, model_type)
            
            if not metrics:
                logger.error("Model training failed")
                return False
            
            # Save model performance to database
            self.save_model_performance(metrics)
            
            logger.info("Model training completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error in training pipeline: {str(e)}")
            return False
    
    def save_model_performance(self, metrics: Dict[str, float]):
        """Save model performance metrics to database"""
        try:
            with get_db_session() as session:
                for metric_name, metric_value in metrics.items():
                    perf_record = ModelPerformance(
                        model_version=self.model_version,
                        metric_name=metric_name,
                        metric_value=metric_value,
                        evaluation_date=datetime.now(),
                        feature_count=len(self.feature_names)
                    )
                    session.add(perf_record)
                
                session.commit()
                
        except Exception as e:
            logger.error(f"Error saving model performance: {str(e)}")
    
    def save_model(self, filepath: str):
        """Save trained model to disk"""
        try:
            model_data = {
                'model': self.model,
                'scaler': self.scaler,
                'feature_names': self.feature_names,
                'model_version': self.model_version,
                'explainer': self.explainer
            }
            joblib.dump(model_data, filepath)
            logger.info(f"Model saved to {filepath}")
        except Exception as e:
            logger.error(f"Error saving model: {str(e)}")
    
    def load_model(self, filepath: str):
        """Load trained model from disk"""
        try:
            model_data = joblib.load(filepath)
            self.model = model_data['model']
            self.scaler = model_data['scaler']
            self.feature_names = model_data['feature_names']
            self.model_version = model_data['model_version']
            self.explainer = model_data.get('explainer')
            logger.info(f"Model loaded from {filepath}")
        except Exception as e:
            logger.error(f"Error loading model: {str(e)}")
