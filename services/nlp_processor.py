import re
from typing import Dict, List, Tuple, Any
import logging
from textblob import TextBlob
from database.connection import get_db_session
from database.models import NewsItem

# Optional imports for advanced NLP
try:
    from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
    import torch
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False

logger = logging.getLogger(__name__)

class NLPProcessor:
    def __init__(self):
        self.sentiment_analyzer = None
        self.load_models()
        
    def load_models(self):
        """Load NLP models for sentiment analysis"""
        if HAS_TRANSFORMERS:
            try:
                # Load FinBERT for financial sentiment analysis
                model_name = "ProsusAI/finbert"
                self.sentiment_analyzer = pipeline(
                    "sentiment-analysis",
                    model=model_name,
                    tokenizer=model_name,
                    device=0 if torch.cuda.is_available() else -1
                )
                logger.info("FinBERT model loaded successfully")
            except Exception as e:
                logger.warning(f"Could not load FinBERT model: {str(e)}, falling back to TextBlob")
                self.sentiment_analyzer = None
        else:
            logger.info("Transformers not available, using TextBlob for sentiment analysis")
            self.sentiment_analyzer = None
    
    def analyze_sentiment(self, text: str) -> Dict[str, float]:
        """Analyze sentiment of text"""
        try:
            if self.sentiment_analyzer and len(text.strip()) > 0:
                # Use FinBERT for financial sentiment
                result = self.sentiment_analyzer(text[:512])  # Limit to model's max length
                
                sentiment_mapping = {
                    'positive': 1.0,
                    'neutral': 0.0,
                    'negative': -1.0
                }
                
                label = result[0]['label'].lower()
                confidence = result[0]['score']
                sentiment_score = sentiment_mapping.get(label, 0.0) * confidence
                
                return {
                    'sentiment_score': sentiment_score,
                    'sentiment_label': label,
                    'confidence': confidence
                }
            else:
                # Fallback to TextBlob
                blob = TextBlob(text)
                polarity = blob.sentiment.polarity  # -1 to 1
                
                if polarity > 0.1:
                    label = 'positive'
                elif polarity < -0.1:
                    label = 'negative'
                else:
                    label = 'neutral'
                
                return {
                    'sentiment_score': polarity,
                    'sentiment_label': label,
                    'confidence': abs(polarity)
                }
        except Exception as e:
            logger.error(f"Error in sentiment analysis: {str(e)}")
            return {
                'sentiment_score': 0.0,
                'sentiment_label': 'neutral',
                'confidence': 0.0
            }
    
    def extract_financial_events(self, text: str) -> List[Dict[str, Any]]:
        """Extract financial events from text using rule-based approach"""
        text_lower = text.lower()
        
        events = []
        
        # Define event patterns and their impact
        event_patterns = {
            'earnings': {
                'patterns': [r'earnings', r'quarterly results', r'financial results', r'profit'],
                'impact_weight': 0.3,
                'default_sentiment': 'neutral'
            },
            'debt_restructuring': {
                'patterns': [r'debt restructuring', r'refinancing', r'bankruptcy', r'default'],
                'impact_weight': -0.8,
                'default_sentiment': 'negative'
            },
            'merger_acquisition': {
                'patterns': [r'merger', r'acquisition', r'takeover', r'buyout'],
                'impact_weight': 0.5,
                'default_sentiment': 'positive'
            },
            'management_change': {
                'patterns': [r'ceo', r'chief executive', r'management change', r'resignation'],
                'impact_weight': -0.2,
                'default_sentiment': 'negative'
            },
            'regulatory': {
                'patterns': [r'regulation', r'compliance', r'investigation', r'fine', r'penalty'],
                'impact_weight': -0.6,
                'default_sentiment': 'negative'
            },
            'product_launch': {
                'patterns': [r'product launch', r'new product', r'innovation', r'breakthrough'],
                'impact_weight': 0.4,
                'default_sentiment': 'positive'
            },
            'contract_win': {
                'patterns': [r'contract', r'deal', r'agreement', r'partnership'],
                'impact_weight': 0.3,
                'default_sentiment': 'positive'
            },
            'credit_rating': {
                'patterns': [r'credit rating', r'rating upgrade', r'rating downgrade', r'outlook'],
                'impact_weight': 0.7,
                'default_sentiment': 'neutral'
            }
        }
        
        for event_type, config in event_patterns.items():
            for pattern in config['patterns']:
                if re.search(pattern, text_lower):
                    events.append({
                        'event_type': event_type,
                        'impact_weight': config['impact_weight'],
                        'default_sentiment': config['default_sentiment'],
                        'matched_pattern': pattern
                    })
                    break  # Only match once per event type
        
        return events
    
    def calculate_relevance_score(self, text: str, company_name: str) -> float:
        """Calculate how relevant the text is to the company"""
        text_lower = text.lower()
        company_lower = company_name.lower()
        
        # Count mentions of company name or variations
        company_mentions = text_lower.count(company_lower)
        
        # Look for financial keywords
        financial_keywords = [
            'revenue', 'profit', 'loss', 'earnings', 'debt', 'assets',
            'financial', 'quarterly', 'annual', 'investment', 'stock',
            'shares', 'dividend', 'market cap'
        ]
        
        keyword_count = sum(1 for keyword in financial_keywords if keyword in text_lower)
        
        # Calculate relevance score (0 to 1)
        relevance = min(1.0, (company_mentions * 0.4 + keyword_count * 0.1))
        
        return relevance
    
    def process_news_item(self, news_item: NewsItem, company_name: str) -> Dict[str, Any]:
        """Process a single news item for NLP analysis"""
        # Combine title and content for analysis
        full_text = f"{news_item.title} {news_item.content or ''}"
        
        # Analyze sentiment
        sentiment_result = self.analyze_sentiment(full_text)
        
        # Extract financial events
        events = self.extract_financial_events(full_text)
        
        # Calculate relevance score
        relevance = self.calculate_relevance_score(full_text, company_name)
        
        # Determine primary event type
        primary_event = events[0]['event_type'] if events else 'general_news'
        
        # Calculate credit impact based on sentiment and events
        credit_impact = self.calculate_credit_impact(sentiment_result, events, relevance)
        
        return {
            'sentiment_score': sentiment_result['sentiment_score'],
            'sentiment_label': sentiment_result['sentiment_label'],
            'relevance_score': relevance,
            'event_type': primary_event,
            'credit_impact': credit_impact,
            'events': events
        }
    
    def calculate_credit_impact(self, sentiment_result: Dict, events: List[Dict], relevance: float) -> float:
        """Calculate the estimated impact on credit score"""
        base_sentiment_impact = sentiment_result['sentiment_score'] * 2.0  # Scale to -2 to +2
        
        # Adjust impact based on events
        event_impact = 0.0
        if events:
            # Use the most significant event
            max_impact_event = max(events, key=lambda x: abs(x['impact_weight']))
            event_impact = max_impact_event['impact_weight'] * 3.0  # Scale event impact
        
        # Combine sentiment and event impacts
        total_impact = (base_sentiment_impact * 0.4) + (event_impact * 0.6)
        
        # Scale by relevance
        final_impact = total_impact * relevance
        
        # Limit impact to reasonable range (-10 to +10)
        return max(-10.0, min(10.0, final_impact))
    
    def process_all_unprocessed_news(self) -> int:
        """Process all news items that haven't been analyzed yet"""
        processed_count = 0
        
        try:
            with get_db_session() as session:
                # Get unprocessed news items
                unprocessed_news = session.query(NewsItem).filter(
                    NewsItem.sentiment_score.is_(None)
                ).all()
                
                for news_item in unprocessed_news:
                    # Get company information
                    company = news_item.company
                    if not company:
                        continue
                    
                    # Process the news item
                    analysis_result = self.process_news_item(news_item, company.name)
                    
                    # Update the news item with analysis results
                    news_item.sentiment_score = analysis_result['sentiment_score']
                    news_item.sentiment_label = analysis_result['sentiment_label']
                    news_item.relevance_score = analysis_result['relevance_score']
                    news_item.event_type = analysis_result['event_type']
                    news_item.credit_impact = analysis_result['credit_impact']
                    
                    processed_count += 1
                
                session.commit()
                logger.info(f"Processed {processed_count} news items")
                
        except Exception as e:
            logger.error(f"Error processing news items: {str(e)}")
        
        return processed_count
