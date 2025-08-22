import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
from database.connection import get_db_session
from database.models import Company, NewsItem, CreditScore
from utils.helpers import format_percentage

def render_news_analysis():
    """Render news analysis and sentiment tracking"""
    st.header("📰 News Analysis & Market Sentiment")
    
    # Time range selector
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.subheader("Market News & Sentiment Tracking")
    
    with col2:
        time_range = st.selectbox(
            "Time Range",
            ["Last 24 Hours", "Last 7 Days", "Last 30 Days"],
            index=1
        )
    
    # Calculate date range
    days_map = {"Last 24 Hours": 1, "Last 7 Days": 7, "Last 30 Days": 30}
    days_back = days_map[time_range]
    start_date = datetime.now() - timedelta(days=days_back)
    
    # Load news data
    news_data = load_news_data(start_date)
    
    if not news_data:
        st.warning("No news data available for the selected time range.")
        return
    
    # News overview metrics
    render_news_metrics(news_data, days_back)
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        render_sentiment_trend(news_data)
        render_company_news_volume(news_data)
    
    with col2:
        render_sentiment_distribution(news_data)
        render_event_type_analysis(news_data)
    
    # News feed and detailed analysis
    render_news_feed(news_data)
    render_impact_analysis(news_data)

def load_news_data(start_date):
    """Load news data from database"""
    try:
        with get_db_session() as session:
            news_items = session.query(NewsItem).join(Company).filter(
                NewsItem.published_at >= start_date
            ).order_by(NewsItem.published_at.desc()).all()
            
            if not news_items:
                return None
            
            return news_items
    
    except Exception as e:
        st.error(f"Error loading news data: {str(e)}")
        return None

def render_news_metrics(news_data, days_back):
    """Render key news metrics"""
    
    # Calculate metrics
    total_articles = len(news_data)
    
    # Sentiment breakdown
    sentiment_counts = {}
    total_impact = 0
    companies_mentioned = set()
    
    for article in news_data:
        sentiment = article.sentiment_label or 'neutral'
        sentiment_counts[sentiment] = sentiment_counts.get(sentiment, 0) + 1
        total_impact += abs(article.credit_impact or 0)
        if article.company:
            companies_mentioned.add(article.company.name)
    
    # Calculate average sentiment
    sentiment_scores = [article.sentiment_score or 0 for article in news_data]
    avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0
    
    # Display metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            "Total Articles",
            f"{total_articles:,}",
            help=f"Articles published in the last {days_back} days"
        )
    
    with col2:
        sentiment_color = "#28a745" if avg_sentiment > 0.1 else "#dc3545" if avg_sentiment < -0.1 else "#6c757d"
        sentiment_label = "Positive" if avg_sentiment > 0.1 else "Negative" if avg_sentiment < -0.1 else "Neutral"
        
        st.markdown(f"""
            <div style="text-align: center; padding: 10px; border-radius: 5px; background-color: {sentiment_color}15;">
                <h3 style="color: {sentiment_color}; margin: 0;">{avg_sentiment:.2f}</h3>
                <p style="margin: 0; font-size: 14px;">Avg Sentiment</p>
                <p style="margin: 0; font-size: 12px; color: gray;">{sentiment_label}</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col3:
        positive_pct = (sentiment_counts.get('positive', 0) / total_articles) * 100 if total_articles > 0 else 0
        st.metric(
            "Positive News",
            f"{sentiment_counts.get('positive', 0)}",
            delta=f"{positive_pct:.1f}%"
        )
    
    with col4:
        negative_pct = (sentiment_counts.get('negative', 0) / total_articles) * 100 if total_articles > 0 else 0
        st.metric(
            "Negative News",
            f"{sentiment_counts.get('negative', 0)}",
            delta=f"{negative_pct:.1f}%"
        )
    
    with col5:
        st.metric(
            "Companies Covered",
            len(companies_mentioned),
            delta=f"{total_impact:.1f} total impact"
        )

def render_sentiment_trend(news_data):
    """Render sentiment trend over time"""
    st.subheader("📈 Sentiment Trend")
    
    # Group by date and calculate daily sentiment
    daily_sentiment = {}
    for article in news_data:
        date = article.published_at.date()
        if date not in daily_sentiment:
            daily_sentiment[date] = {'scores': [], 'count': 0}
        
        daily_sentiment[date]['scores'].append(article.sentiment_score or 0)
        daily_sentiment[date]['count'] += 1
    
    # Calculate daily averages
    trend_data = []
    for date, data in sorted(daily_sentiment.items()):
        avg_sentiment = sum(data['scores']) / len(data['scores']) if data['scores'] else 0
        trend_data.append({
            'date': date,
            'sentiment': avg_sentiment,
            'volume': data['count']
        })
    
    if not trend_data:
        st.info("No sentiment trend data available.")
        return
    
    df_trend = pd.DataFrame(trend_data)
    
    # Create dual-axis chart
    fig = go.Figure()
    
    # Sentiment line
    fig.add_trace(go.Scatter(
        x=df_trend['date'],
        y=df_trend['sentiment'],
        mode='lines+markers',
        name='Daily Sentiment',
        line=dict(color='#1f77b4', width=3),
        yaxis='y1'
    ))
    
    # Volume bars
    fig.add_trace(go.Bar(
        x=df_trend['date'],
        y=df_trend['volume'],
        name='Article Volume',
        opacity=0.3,
        marker_color='#ff7f0e',
        yaxis='y2'
    ))
    
    # Add sentiment reference lines
    fig.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.5)
    fig.add_hline(y=0.2, line_dash="dot", line_color="green", opacity=0.3)
    fig.add_hline(y=-0.2, line_dash="dot", line_color="red", opacity=0.3)
    
    fig.update_layout(
        title="Daily News Sentiment Trend",
        xaxis_title="Date",
        yaxis=dict(title="Sentiment Score", side="left", range=[-1, 1]),
        yaxis2=dict(title="Article Count", side="right", overlaying="y"),
        height=350,
        hovermode='x unified'
    )
    
    st.plotly_chart(fig, use_container_width=True)

def render_sentiment_distribution(news_data):
    """Render sentiment distribution"""
    st.subheader("🎯 Sentiment Distribution")
    
    # Count sentiment labels
    sentiment_counts = {}
    for article in news_data:
        sentiment = article.sentiment_label or 'neutral'
        sentiment_counts[sentiment] = sentiment_counts.get(sentiment, 0) + 1
    
    if not sentiment_counts:
        st.info("No sentiment data available.")
        return
    
    # Create pie chart
    fig = px.pie(
        values=list(sentiment_counts.values()),
        names=list(sentiment_counts.keys()),
        title="Sentiment Distribution",
        color_discrete_map={
            'positive': '#28a745',
            'neutral': '#6c757d',
            'negative': '#dc3545'
        }
    )
    
    fig.update_traces(textposition='inside', textinfo='percent+label')
    fig.update_layout(height=350)
    
    st.plotly_chart(fig, use_container_width=True)

def render_company_news_volume(news_data):
    """Render news volume by company"""
    st.subheader("📊 News Volume by Company")
    
    # Count articles by company
    company_counts = {}
    company_sentiment = {}
    
    for article in news_data:
        if article.company:
            company_name = f"{article.company.name} ({article.company.symbol})"
            company_counts[company_name] = company_counts.get(company_name, 0) + 1
            
            if company_name not in company_sentiment:
                company_sentiment[company_name] = []
            company_sentiment[company_name].append(article.sentiment_score or 0)
    
    if not company_counts:
        st.info("No company news data available.")
        return
    
    # Sort by volume and take top 10
    top_companies = sorted(company_counts.items(), key=lambda x: x[1], reverse=True)[:10]
    
    company_data = []
    for company, count in top_companies:
        avg_sentiment = sum(company_sentiment[company]) / len(company_sentiment[company])
        company_data.append({
            'Company': company,
            'Articles': count,
            'Avg Sentiment': avg_sentiment
        })
    
    df_companies = pd.DataFrame(company_data)
    
    # Create bar chart with sentiment coloring
    fig = px.bar(
        df_companies,
        x='Articles',
        y='Company',
        orientation='h',
        color='Avg Sentiment',
        color_continuous_scale='RdYlGn',
        title="Article Volume by Company",
        text='Articles'
    )
    
    fig.update_traces(textposition='inside')
    fig.update_layout(height=350, coloraxis_showscale=True)
    
    st.plotly_chart(fig, use_container_width=True)

def render_event_type_analysis(news_data):
    """Render analysis of news event types"""
    st.subheader("📋 Event Type Analysis")
    
    # Count event types
    event_counts = {}
    event_impact = {}
    
    for article in news_data:
        event_type = article.event_type or 'general_news'
        event_counts[event_type] = event_counts.get(event_type, 0) + 1
        
        if event_type not in event_impact:
            event_impact[event_type] = []
        event_impact[event_type].append(abs(article.credit_impact or 0))
    
    if not event_counts:
        st.info("No event type data available.")
        return
    
    # Create event analysis data
    event_data = []
    for event_type, count in event_counts.items():
        avg_impact = sum(event_impact[event_type]) / len(event_impact[event_type]) if event_impact[event_type] else 0
        event_data.append({
            'Event Type': event_type.replace('_', ' ').title(),
            'Count': count,
            'Avg Impact': avg_impact
        })
    
    df_events = pd.DataFrame(event_data)
    df_events = df_events.sort_values('Count', ascending=True)
    
    # Create horizontal bar chart
    fig = px.bar(
        df_events,
        x='Count',
        y='Event Type',
        orientation='h',
        color='Avg Impact',
        color_continuous_scale='Reds',
        title="News Events by Type",
        text='Count'
    )
    
    fig.update_traces(textposition='inside')
    fig.update_layout(height=350)
    
    st.plotly_chart(fig, use_container_width=True)

def render_news_feed(news_data):
    """Render recent news feed"""
    st.subheader("📰 Recent News Feed")
    
    # Filter options
    col1, col2, col3 = st.columns(3)
    
    with col1:
        sentiment_filter = st.selectbox(
            "Filter by Sentiment",
            ["All", "Positive", "Negative", "Neutral"]
        )
    
    with col2:
        # Get unique companies
        companies = list(set(article.company.name for article in news_data if article.company))
        company_filter = st.selectbox(
            "Filter by Company",
            ["All"] + sorted(companies)
        )
    
    with col3:
        sort_option = st.selectbox(
            "Sort by",
            ["Date (Newest)", "Date (Oldest)", "Impact (Highest)", "Relevance"]
        )
    
    # Apply filters
    filtered_news = news_data
    
    if sentiment_filter != "All":
        filtered_news = [article for article in filtered_news 
                        if (article.sentiment_label or 'neutral').lower() == sentiment_filter.lower()]
    
    if company_filter != "All":
        filtered_news = [article for article in filtered_news 
                        if article.company and article.company.name == company_filter]
    
    # Apply sorting
    if sort_option == "Date (Newest)":
        filtered_news.sort(key=lambda x: x.published_at, reverse=True)
    elif sort_option == "Date (Oldest)":
        filtered_news.sort(key=lambda x: x.published_at)
    elif sort_option == "Impact (Highest)":
        filtered_news.sort(key=lambda x: abs(x.credit_impact or 0), reverse=True)
    elif sort_option == "Relevance":
        filtered_news.sort(key=lambda x: x.relevance_score or 0, reverse=True)
    
    # Display news items
    if not filtered_news:
        st.info("No news articles match the selected filters.")
        return
    
    # Pagination
    items_per_page = 10
    total_pages = (len(filtered_news) + items_per_page - 1) // items_per_page
    
    if total_pages > 1:
        page = st.selectbox(f"Page (1-{total_pages})", range(1, total_pages + 1))
        start_idx = (page - 1) * items_per_page
        end_idx = min(start_idx + items_per_page, len(filtered_news))
        page_news = filtered_news[start_idx:end_idx]
    else:
        page_news = filtered_news[:items_per_page]
    
    # Display articles
    for article in page_news:
        render_news_item(article)

def render_news_item(article):
    """Render individual news item"""
    
    # Determine colors based on sentiment
    sentiment_colors = {
        'positive': '#28a745',
        'negative': '#dc3545',
        'neutral': '#6c757d'
    }
    
    sentiment = article.sentiment_label or 'neutral'
    sentiment_color = sentiment_colors.get(sentiment, '#6c757d')
    
    # Format impact
    impact_str = ""
    if article.credit_impact:
        impact_direction = "positive" if article.credit_impact > 0 else "negative"
        impact_str = f"Credit Impact: {article.credit_impact:+.1f} ({impact_direction})"
    
    # Create article card
    st.markdown(f"""
        <div style="
            padding: 15px; 
            margin: 10px 0; 
            border-left: 4px solid {sentiment_color}; 
            background-color: {sentiment_color}08;
            border-radius: 5px;
        ">
            <div style="display: flex; justify-content: space-between; align-items: start;">
                <div style="flex: 1;">
                    <h4 style="margin: 0 0 10px 0; color: #333;">
                        {article.title}
                    </h4>
                    <div style="margin-bottom: 10px;">
                        <strong>Company:</strong> {article.company.name if article.company else 'Unknown'} | 
                        <strong>Source:</strong> {article.source or 'Unknown'} | 
                        <strong>Published:</strong> {article.published_at.strftime("%Y-%m-%d %H:%M")}
                    </div>
                    {f'<div style="margin-bottom: 8px;"><small>{article.content[:200]}...</small></div>' if article.content else ''}
                    <div style="display: flex; gap: 15px; font-size: 14px;">
                        <span style="color: {sentiment_color};">
                            <strong>Sentiment:</strong> {sentiment.title()} ({article.sentiment_score:.2f})
                        </span>
                        <span>
                            <strong>Relevance:</strong> {(article.relevance_score or 0):.1%}
                        </span>
                        <span>
                            <strong>Event:</strong> {(article.event_type or 'general').replace('_', ' ').title()}
                        </span>
                        {f'<span style="color: {"green" if article.credit_impact > 0 else "red" if article.credit_impact < 0 else "gray"};">{impact_str}</span>' if impact_str else ''}
                    </div>
                </div>
            </div>
            {f'<div style="margin-top: 10px;"><a href="{article.url}" target="_blank" style="color: #1f77b4; text-decoration: none;">📖 Read Full Article</a></div>' if article.url else ''}
        </div>
    """, unsafe_allow_html=True)

def render_impact_analysis(news_data):
    """Render detailed impact analysis"""
    st.subheader("📊 Credit Impact Analysis")
    
    # Calculate impact statistics
    high_impact_news = [article for article in news_data if abs(article.credit_impact or 0) >= 2.0]
    
    if not high_impact_news:
        st.info("No high-impact news articles found in the selected period.")
        return
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**🔥 High Impact Articles**")
        
        # Sort by absolute impact
        high_impact_news.sort(key=lambda x: abs(x.credit_impact or 0), reverse=True)
        
        for article in high_impact_news[:5]:
            impact_color = "#28a745" if article.credit_impact > 0 else "#dc3545"
            impact_icon = "📈" if article.credit_impact > 0 else "📉"
            
            st.markdown(f"""
                <div style="padding: 10px; margin: 5px 0; border-left: 3px solid {impact_color}; background-color: {impact_color}10;">
                    <strong>{impact_icon} {article.company.name if article.company else 'Unknown'}</strong><br>
                    <small>{article.title[:80]}...</small><br>
                    <small style="color: {impact_color};">Impact: {article.credit_impact:+.1f} points</small>
                </div>
            """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("**📈 Impact Distribution**")
        
        # Create impact histogram
        impacts = [article.credit_impact for article in news_data if article.credit_impact is not None]
        
        if impacts:
            fig = go.Figure(data=[go.Histogram(
                x=impacts,
                nbinsx=20,
                marker_color='#1f77b4',
                opacity=0.7
            )])
            
            fig.update_layout(
                title="Distribution of Credit Impact",
                xaxis_title="Credit Impact",
                yaxis_title="Number of Articles",
                height=300
            )
            
            # Add reference lines
            fig.add_vline(x=0, line_dash="dash", line_color="gray")
            fig.add_vline(x=2, line_dash="dot", line_color="green", opacity=0.5)
            fig.add_vline(x=-2, line_dash="dot", line_color="red", opacity=0.5)
            
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No impact data available for visualization.")
    
    # Impact by company
    st.markdown("**🏢 Company Impact Summary**")
    
    company_impacts = {}
    for article in news_data:
        if article.company and article.credit_impact:
            company_name = article.company.name
            if company_name not in company_impacts:
                company_impacts[company_name] = {
                    'total_impact': 0,
                    'positive_count': 0,
                    'negative_count': 0,
                    'articles': 0
                }
            
            company_impacts[company_name]['total_impact'] += article.credit_impact
            company_impacts[company_name]['articles'] += 1
            
            if article.credit_impact > 0:
                company_impacts[company_name]['positive_count'] += 1
            elif article.credit_impact < 0:
                company_impacts[company_name]['negative_count'] += 1
    
    if company_impacts:
        impact_data = []
        for company, data in company_impacts.items():
            impact_data.append({
                'Company': company,
                'Total Impact': data['total_impact'],
                'Articles': data['articles'],
                'Positive': data['positive_count'],
                'Negative': data['negative_count'],
                'Net Sentiment': 'Positive' if data['total_impact'] > 0 else 'Negative' if data['total_impact'] < 0 else 'Neutral'
            })
        
        df_impact = pd.DataFrame(impact_data)
        df_impact = df_impact.sort_values('Total Impact', key=abs, ascending=False)
        
        st.dataframe(
            df_impact,
            column_config={
                'Total Impact': st.column_config.NumberColumn('Total Impact', format="%.2f"),
                'Articles': st.column_config.NumberColumn('Articles'),
                'Positive': st.column_config.NumberColumn('Positive'),
                'Negative': st.column_config.NumberColumn('Negative')
            },
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No company impact data available.")
