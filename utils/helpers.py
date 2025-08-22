import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
import logging
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def normalize_financial_data(data: pd.DataFrame) -> pd.DataFrame:
    """Normalize financial data for consistent processing"""
    try:
        # Remove any infinite or extremely large values
        numeric_columns = data.select_dtypes(include=[np.number]).columns
        data[numeric_columns] = data[numeric_columns].replace([np.inf, -np.inf], np.nan)
        
        # Fill NaN values with median for numeric columns
        for col in numeric_columns:
            if data[col].isna().any():
                median_val = data[col].median()
                data[col].fillna(median_val, inplace=True)
        
        return data
    except Exception as e:
        logger.error(f"Error normalizing financial data: {str(e)}")
        return data

def calculate_financial_ratios(balance_sheet: Dict, income_statement: Dict) -> Dict[str, float]:
    """Calculate key financial ratios from financial statements"""
    ratios = {}
    
    try:
        # Debt to Equity Ratio
        total_debt = balance_sheet.get('totalDebt', 0)
        total_equity = balance_sheet.get('totalStockholderEquity', 0)
        ratios['debt_to_equity'] = total_debt / total_equity if total_equity != 0 else 0
        
        # Current Ratio
        current_assets = balance_sheet.get('totalCurrentAssets', 0)
        current_liabilities = balance_sheet.get('totalCurrentLiabilities', 0)
        ratios['current_ratio'] = current_assets / current_liabilities if current_liabilities != 0 else 0
        
        # Return on Assets (ROA)
        net_income = income_statement.get('netIncome', 0)
        total_assets = balance_sheet.get('totalAssets', 0)
        ratios['return_on_assets'] = net_income / total_assets if total_assets != 0 else 0
        
        # Interest Coverage Ratio
        ebit = income_statement.get('operatingIncome', 0)
        interest_expense = income_statement.get('interestExpense', 0)
        ratios['interest_coverage'] = ebit / abs(interest_expense) if interest_expense != 0 else float('inf')
        
        # Revenue Growth (year over year)
        current_revenue = income_statement.get('totalRevenue', 0)
        ratios['revenue_growth'] = 0  # Placeholder - would need historical data
        
        return ratios
    except Exception as e:
        logger.error(f"Error calculating financial ratios: {str(e)}")
        return {}

def format_currency(amount: float) -> str:
    """Format currency amounts for display"""
    if abs(amount) >= 1e9:
        return f"${amount/1e9:.2f}B"
    elif abs(amount) >= 1e6:
        return f"${amount/1e6:.2f}M"
    elif abs(amount) >= 1e3:
        return f"${amount/1e3:.2f}K"
    else:
        return f"${amount:.2f}"

def format_percentage(value: float) -> str:
    """Format percentage values for display"""
    return f"{value:.2%}"

def get_color_for_score(score: float) -> str:
    """Get color code based on credit score"""
    if score >= 80:
        return "#28a745"  # Green
    elif score >= 60:
        return "#ffc107"  # Yellow
    elif score >= 40:
        return "#fd7e14"  # Orange
    else:
        return "#dc3545"  # Red

def validate_api_response(response_data: Any, expected_keys: List[str]) -> bool:
    """Validate API response contains expected keys"""
    if not isinstance(response_data, dict):
        return False
    
    return all(key in response_data for key in expected_keys)

def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safely divide two numbers, returning default if division by zero"""
    try:
        return numerator / denominator if denominator != 0 else default
    except (TypeError, ZeroDivisionError):
        return default

def get_date_range(days_back: int = 30) -> tuple:
    """Get date range for data queries"""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days_back)
    return start_date, end_date
