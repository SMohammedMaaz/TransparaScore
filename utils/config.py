import os
from typing import Optional

class Config:
    """Configuration class for TransparaScore application"""
    
    # Database Configuration
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://user:password@localhost/transparascore")
    
    # API Keys
    ALPHA_VANTAGE_API_KEY: str = os.getenv("ALPHA_VANTAGE_API_KEY", "demo")
    NEWS_API_KEY: str = os.getenv("NEWS_API_KEY", "demo")
    
    # Data Sources
    DATA_REFRESH_INTERVAL: int = int(os.getenv("DATA_REFRESH_INTERVAL", "900"))  # 15 minutes
    
    # ML Model Configuration
    MODEL_UPDATE_THRESHOLD: float = float(os.getenv("MODEL_UPDATE_THRESHOLD", "0.1"))
    SHAP_SAMPLE_SIZE: int = int(os.getenv("SHAP_SAMPLE_SIZE", "100"))
    
    # Credit Score Configuration
    SCORE_MIN: int = 0
    SCORE_MAX: int = 100
    RISK_LEVELS = {
        'Very Low': (80, 100),
        'Low': (60, 79),
        'Medium': (40, 59),
        'High': (20, 39),
        'Very High': (0, 19)
    }
    
    # Alert Configuration
    ALERT_THRESHOLD: float = float(os.getenv("ALERT_THRESHOLD", "5.0"))  # Score change threshold
    
    @classmethod
    def get_risk_level(cls, score: float) -> str:
        """Get risk level based on score"""
        for level, (min_score, max_score) in cls.RISK_LEVELS.items():
            if min_score <= score <= max_score:
                return level
        return "Unknown"
