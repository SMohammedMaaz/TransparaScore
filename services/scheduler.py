import logging
from datetime import datetime
from typing import List
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from database.connection import get_db_session, init_database
from database.models import Company
from data.sample_companies import SAMPLE_COMPANIES
from services.data_ingestion import DataIngestionService
from services.nlp_processor import NLPProcessor
from services.ml_models import CreditScoringModel
from services.explainability import ExplainabilityService
from utils.config import Config

logger = logging.getLogger(__name__)

class SchedulerService:
    def __init__(self):
        self.config = Config()
        self.scheduler = None
        self.data_ingestion = DataIngestionService()
        self.nlp_processor = NLPProcessor()
        self.ml_model = CreditScoringModel()
        self.explainability = ExplainabilityService(self.ml_model)
        
    def initialize_scheduler(self):
        """Initialize the background scheduler"""
        try:
            # Configure job stores and executors
            jobstores = {
                'default': MemoryJobStore()
            }
            executors = {
                'default': ThreadPoolExecutor(max_workers=3)
            }
            job_defaults = {
                'coalesce': False,
                'max_instances': 1
            }
            
            self.scheduler = BackgroundScheduler(
                jobstores=jobstores,
                executors=executors,
                job_defaults=job_defaults,
                timezone='UTC'
            )
            
            logger.info("Scheduler initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing scheduler: {str(e)}")
    
    def setup_initial_data(self):
        """Setup initial database with sample companies"""
        try:
            # Initialize database
            init_database()
            
            with get_db_session() as session:
                # Check if companies already exist
                existing_count = session.query(Company).count()
                if existing_count > 0:
                    logger.info(f"Database already contains {existing_count} companies")
                    return
                
                # Add sample companies
                for company_data in SAMPLE_COMPANIES:
                    company = Company(
                        symbol=company_data['symbol'],
                        name=company_data['name'],
                        sector=company_data['sector'],
                        industry=company_data['industry'],
                        description=company_data['description']
                    )
                    session.add(company)
                
                session.commit()
                logger.info(f"Added {len(SAMPLE_COMPANIES)} sample companies to database")
                
        except Exception as e:
            logger.error(f"Error setting up initial data: {str(e)}")
    
    def refresh_all_data(self):
        """Refresh financial and news data for all companies"""
        try:
            logger.info("Starting data refresh job")
            
            with get_db_session() as session:
                companies = session.query(Company).all()
                symbols = [company.symbol for company in companies]
            
            # Ingest financial and news data
            results = self.data_ingestion.ingest_all_data(symbols)
            
            # Process news with NLP
            self.nlp_processor.process_all_unprocessed_news()
            
            # Update credit scores
            self.update_all_credit_scores()
            
            success_count = sum(1 for success in results.values() if success)
            logger.info(f"Data refresh completed. {success_count}/{len(symbols)} companies updated successfully")
            
        except Exception as e:
            logger.error(f"Error in data refresh job: {str(e)}")
    
    def update_all_credit_scores(self):
        """Update credit scores for all companies"""
        try:
            logger.info("Updating credit scores for all companies")
            
            # Retrain model if needed
            training_success = self.ml_model.train_and_evaluate()
            if not training_success:
                logger.error("Model training failed, using existing model")
                return
            
            with get_db_session() as session:
                companies = session.query(Company).all()
                
                for company in companies:
                    self.update_company_credit_score(company.id)
            
            logger.info("Credit score updates completed")
            
        except Exception as e:
            logger.error(f"Error updating credit scores: {str(e)}")
    
    def update_company_credit_score(self, company_id: int):
        """Update credit score for a specific company"""
        try:
            from database.models import CreditScore, FinancialData, NewsItem
            import pandas as pd
            
            with get_db_session() as session:
                # Get latest financial data
                latest_financial = session.query(FinancialData).filter(
                    FinancialData.company_id == company_id
                ).order_by(FinancialData.date.desc()).first()
                
                if not latest_financial:
                    logger.warning(f"No financial data found for company {company_id}")
                    return
                
                # Get recent news data
                recent_news = session.query(NewsItem).filter(
                    NewsItem.company_id == company_id
                ).order_by(NewsItem.published_at.desc()).limit(10).all()
                
                # Prepare features
                financial_df = pd.DataFrame([{
                    'company_id': latest_financial.company_id,
                    'debt_to_equity': latest_financial.debt_to_equity or 0,
                    'current_ratio': latest_financial.current_ratio or 1,
                    'return_on_assets': latest_financial.return_on_assets or 0,
                    'interest_coverage': latest_financial.interest_coverage or 1,
                    'revenue_growth': latest_financial.revenue_growth or 0,
                    'market_cap': latest_financial.market_cap or 0,
                    'total_revenue': latest_financial.total_revenue or 0,
                    'total_assets': latest_financial.total_assets or 1,
                    'current_assets': latest_financial.current_assets or 0,
                    'current_liabilities': latest_financial.current_liabilities or 1
                }])
                
                # Prepare news data if available
                news_df = None
                if recent_news:
                    news_data = []
                    for news_item in recent_news:
                        news_data.append({
                            'company_id': news_item.company_id,
                            'sentiment_score': news_item.sentiment_score or 0,
                            'relevance_score': news_item.relevance_score or 0,
                            'credit_impact': news_item.credit_impact or 0
                        })
                    news_df = pd.DataFrame(news_data)
                
                # Prepare features
                features = self.ml_model.prepare_features(financial_df, news_df)
                
                if features.empty:
                    logger.warning(f"No features available for company {company_id}")
                    return
                
                # Predict credit score
                predictions, confidence = self.ml_model.predict_credit_score(features)
                
                if len(predictions) == 0:
                    logger.warning(f"No predictions generated for company {company_id}")
                    return
                
                score = predictions[0]
                conf = confidence[0] if len(confidence) > 0 else 0.8
                risk_level = self.config.get_risk_level(score)
                
                # Store credit score
                credit_score = CreditScore(
                    company_id=company_id,
                    date=datetime.now(),
                    credit_score=float(score),
                    risk_level=risk_level,
                    model_version=self.ml_model.model_version,
                    confidence=float(conf)
                )
                session.add(credit_score)
                session.commit()
                
                # Generate and store explanations
                explanations = self.explainability.generate_shap_explanations(features, [company_id])
                if company_id in explanations:
                    feature_contributions = explanations[company_id]['feature_contributions']
                    plain_explanation = self.explainability.generate_plain_language_explanation(
                        company_id, score, feature_contributions
                    )
                    self.explainability.store_explanations(credit_score.id, feature_contributions, plain_explanation)
                
                logger.info(f"Updated credit score for company {company_id}: {score:.1f} ({risk_level})")
                
        except Exception as e:
            logger.error(f"Error updating credit score for company {company_id}: {str(e)}")
    
    def start_scheduler(self):
        """Start the background scheduler with all jobs"""
        try:
            if not self.scheduler:
                self.initialize_scheduler()
            
            # Setup initial data
            self.setup_initial_data()
            
            # Schedule data refresh job (every 15 minutes)
            self.scheduler.add_job(
                func=self.refresh_all_data,
                trigger='interval',
                minutes=15,
                id='data_refresh',
                name='Refresh Financial and News Data',
                replace_existing=True
            )
            
            # Schedule model retraining (every 6 hours)
            self.scheduler.add_job(
                func=self.update_all_credit_scores,
                trigger='interval',
                hours=6,
                id='model_update',
                name='Update Credit Scores',
                replace_existing=True
            )
            
            # Start scheduler
            self.scheduler.start()
            logger.info("Background scheduler started successfully")
            
            # Run initial data refresh
            self.scheduler.add_job(
                func=self.refresh_all_data,
                trigger='date',
                run_date=datetime.now(),
                id='initial_refresh',
                name='Initial Data Refresh'
            )
            
        except Exception as e:
            logger.error(f"Error starting scheduler: {str(e)}")
    
    def stop_scheduler(self):
        """Stop the background scheduler"""
        try:
            if self.scheduler and self.scheduler.running:
                self.scheduler.shutdown()
                logger.info("Scheduler stopped successfully")
        except Exception as e:
            logger.error(f"Error stopping scheduler: {str(e)}")
    
    def get_job_status(self) -> dict:
        """Get status of scheduled jobs"""
        if not self.scheduler:
            return {"status": "not_initialized"}
        
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": job.next_run_time.isoformat() if job.next_run_time else None
            })
        
        return {
            "status": "running" if self.scheduler.running else "stopped",
            "jobs": jobs
        }
