import yfinance as yf
import requests
import pandas as pd
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime, timedelta
from alpha_vantage.fundamentaldata import FundamentalData
from newsapi import NewsApiClient
from database.connection import get_db_session
from database.models import Company, FinancialData, NewsItem
from utils.config import Config
from utils.helpers import calculate_financial_ratios, normalize_financial_data

logger = logging.getLogger(__name__)

class DataIngestionService:
    def __init__(self):
        self.config = Config()
        self.av_client = FundamentalData(key=self.config.ALPHA_VANTAGE_API_KEY)
        self.news_client = NewsApiClient(api_key=self.config.NEWS_API_KEY)
    
    def fetch_stock_data(self, symbol: str, period: str = "1mo") -> Optional[Dict]:
        """Fetch stock price data from Yahoo Finance"""
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period)
            info = ticker.info
            
            if hist.empty:
                logger.warning(f"No historical data found for {symbol}")
                return None
            
            # Get latest price data
            latest_data = hist.tail(1)
            
            return {
                "symbol": symbol,
                "current_price": float(latest_data['Close'].iloc[0]),
                "volume": int(latest_data['Volume'].iloc[0]),
                "market_cap": info.get('marketCap', 0),
                "historical_prices": hist,
                "company_info": info
            }
        except Exception as e:
            logger.error(f"Error fetching stock data for {symbol}: {str(e)}")
            return None
    
    def fetch_financial_statements(self, symbol: str) -> Optional[Dict]:
        """Fetch financial statements from Alpha Vantage"""
        try:
            # Fetch balance sheet
            balance_sheet, _ = self.av_client.get_balance_sheet_annual(symbol)
            income_statement, _ = self.av_client.get_income_statement_annual(symbol)
            
            if not balance_sheet or not income_statement:
                logger.warning(f"No financial data found for {symbol}")
                return None
            
            # Get most recent data
            latest_balance = balance_sheet.iloc[0].to_dict() if not balance_sheet.empty else {}
            latest_income = income_statement.iloc[0].to_dict() if not income_statement.empty else {}
            
            return {
                "symbol": symbol,
                "balance_sheet": latest_balance,
                "income_statement": latest_income,
                "date": datetime.now()
            }
        except Exception as e:
            logger.error(f"Error fetching financial statements for {symbol}: {str(e)}")
            return None
    
    def fetch_news_data(self, company_name: str, days_back: int = 7) -> List[Dict]:
        """Fetch news articles for a company"""
        try:
            # Calculate date range
            to_date = datetime.now()
            from_date = to_date - timedelta(days=days_back)
            
            # Fetch news articles
            articles = self.news_client.get_everything(
                q=company_name,
                from_param=from_date.strftime('%Y-%m-%d'),
                to=to_date.strftime('%Y-%m-%d'),
                language='en',
                sort_by='publishedAt',
                page_size=50
            )
            
            news_items = []
            for article in articles.get('articles', []):
                if article['title'] and article['publishedAt']:
                    news_items.append({
                        "title": article['title'],
                        "content": article.get('content', ''),
                        "url": article.get('url', ''),
                        "source": article.get('source', {}).get('name', ''),
                        "published_at": datetime.fromisoformat(
                            article['publishedAt'].replace('Z', '+00:00')
                        )
                    })
            
            return news_items
        except Exception as e:
            logger.error(f"Error fetching news for {company_name}: {str(e)}")
            return []
    
    def process_and_store_financial_data(self, symbol: str) -> bool:
        """Process and store financial data for a company"""
        try:
            with get_db_session() as session:
                # Get company from database
                company = session.query(Company).filter(Company.symbol == symbol).first()
                if not company:
                    logger.warning(f"Company {symbol} not found in database")
                    return False
                
                # Fetch stock data
                stock_data = self.fetch_stock_data(symbol)
                if not stock_data:
                    return False
                
                # Fetch financial statements
                financial_data = self.fetch_financial_statements(symbol)
                if not financial_data:
                    # Use stock data only
                    financial_data = {
                        "balance_sheet": {},
                        "income_statement": {},
                        "date": datetime.now()
                    }
                
                # Calculate financial ratios
                ratios = calculate_financial_ratios(
                    financial_data["balance_sheet"],
                    financial_data["income_statement"]
                )
                
                # Create financial data record
                fin_record = FinancialData(
                    company_id=company.id,
                    date=financial_data["date"],
                    total_revenue=financial_data["income_statement"].get("totalRevenue", 0),
                    net_income=financial_data["income_statement"].get("netIncome", 0),
                    total_assets=financial_data["balance_sheet"].get("totalAssets", 0),
                    total_debt=financial_data["balance_sheet"].get("totalDebt", 0),
                    total_equity=financial_data["balance_sheet"].get("totalStockholderEquity", 0),
                    current_assets=financial_data["balance_sheet"].get("totalCurrentAssets", 0),
                    current_liabilities=financial_data["balance_sheet"].get("totalCurrentLiabilities", 0),
                    operating_income=financial_data["income_statement"].get("operatingIncome", 0),
                    interest_expense=financial_data["income_statement"].get("interestExpense", 0),
                    debt_to_equity=ratios.get("debt_to_equity", 0),
                    current_ratio=ratios.get("current_ratio", 0),
                    return_on_assets=ratios.get("return_on_assets", 0),
                    interest_coverage=ratios.get("interest_coverage", 0),
                    revenue_growth=ratios.get("revenue_growth", 0),
                    stock_price=stock_data["current_price"],
                    market_cap=stock_data["market_cap"],
                    volume=stock_data["volume"]
                )
                
                session.add(fin_record)
                session.commit()
                
                logger.info(f"Successfully stored financial data for {symbol}")
                return True
                
        except Exception as e:
            logger.error(f"Error processing financial data for {symbol}: {str(e)}")
            return False
    
    def process_and_store_news_data(self, company_id: int, company_name: str) -> bool:
        """Process and store news data for a company"""
        try:
            news_items = self.fetch_news_data(company_name)
            if not news_items:
                return False
            
            with get_db_session() as session:
                for item in news_items:
                    # Check if news item already exists
                    existing_item = session.query(NewsItem).filter(
                        NewsItem.company_id == company_id,
                        NewsItem.title == item["title"]
                    ).first()
                    
                    if not existing_item:
                        news_record = NewsItem(
                            company_id=company_id,
                            title=item["title"],
                            content=item["content"],
                            url=item["url"],
                            source=item["source"],
                            published_at=item["published_at"]
                        )
                        session.add(news_record)
                
                session.commit()
                logger.info(f"Successfully stored news data for company {company_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error processing news data for company {company_id}: {str(e)}")
            return False
    
    def ingest_all_data(self, symbols: List[str]) -> Dict[str, bool]:
        """Ingest all data for given symbols"""
        results = {}
        
        for symbol in symbols:
            try:
                with get_db_session() as session:
                    company = session.query(Company).filter(Company.symbol == symbol).first()
                    if not company:
                        continue
                    
                    # Process financial data
                    fin_success = self.process_and_store_financial_data(symbol)
                    
                    # Process news data
                    news_success = self.process_and_store_news_data(company.id, company.name)
                    
                    results[symbol] = fin_success and news_success
                    
            except Exception as e:
                logger.error(f"Error ingesting data for {symbol}: {str(e)}")
                results[symbol] = False
        
        return results
