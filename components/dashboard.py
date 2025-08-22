import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
from datetime import datetime, timedelta
from database.connection import get_db_session
from database.models import Company, CreditScore, FinancialData, NewsItem, Alert
from utils.helpers import get_color_for_score, format_currency, format_percentage

def render_dashboard():
    """Render the main dashboard overview"""
    st.header("📈 Dashboard Overview")
    
    # Load dashboard data
    dashboard_data = load_dashboard_data()
    
    if not dashboard_data:
        st.warning("Dashboard data is currently being loaded. Please wait a few moments and refresh.")
        return
    
    # Key metrics row
    render_key_metrics(dashboard_data)
    
    # Charts and visualizations
    col1, col2 = st.columns(2)
    
    with col1:
        render_score_trend_chart(dashboard_data)
        render_sector_performance(dashboard_data)
    
    with col2:
        render_risk_distribution(dashboard_data)
        render_recent_activity(dashboard_data)
    
    # Bottom section
    render_top_movers(dashboard_data)

def load_dashboard_data():
    """Load all data needed for dashboard"""
    try:
        with get_db_session() as session:
            # Get companies with latest scores
            companies_query = session.query(
                Company.id,
                Company.name,
                Company.symbol,
                Company.sector,
                Company.market_cap,
                CreditScore.credit_score,
                CreditScore.risk_level,
                CreditScore.confidence,
                CreditScore.date.label('score_date')
            ).join(CreditScore, Company.id == CreditScore.company_id)\
             .order_by(Company.id, CreditScore.date.desc())\
             .all()
            
            if not companies_query:
                return None
            
            # Process companies data
            companies_data = {}
            for record in companies_query:
                if record.id not in companies_data:
                    companies_data[record.id] = {
                        'name': record.name,
                        'symbol': record.symbol,
                        'sector': record.sector,
                        'market_cap': record.market_cap,
                        'current_score': record.credit_score,
                        'risk_level': record.risk_level,
                        'confidence': record.confidence,
                        'last_updated': record.score_date,
                        'scores_history': []
                    }
                
                companies_data[record.id]['scores_history'].append({
                    'date': record.score_date,
                    'score': record.credit_score
                })
            
            # Get recent news
            recent_news = session.query(NewsItem)\
                .filter(NewsItem.published_at >= datetime.now() - timedelta(days=7))\
                .order_by(NewsItem.published_at.desc())\
                .limit(10).all()
            
            # Get recent alerts
            recent_alerts = session.query(Alert)\
                .filter(Alert.created_at >= datetime.now() - timedelta(days=7))\
                .order_by(Alert.created_at.desc())\
                .limit(10).all()
            
            return {
                'companies': companies_data,
                'recent_news': recent_news,
                'recent_alerts': recent_alerts
            }
    
    except Exception as e:
        st.error(f"Error loading dashboard data: {str(e)}")
        return None

def render_key_metrics(dashboard_data):
    """Render key performance metrics"""
    companies_data = dashboard_data['companies']
    
    if not companies_data:
        st.warning("No company data available.")
        return
    
    # Calculate metrics
    total_companies = len(companies_data)
    scores = [comp['current_score'] for comp in companies_data.values() if comp['current_score']]
    
    if not scores:
        st.warning("No credit scores available.")
        return
    
    avg_score = np.mean(scores)
    score_change = calculate_avg_score_change(companies_data)
    high_risk_count = sum(1 for comp in companies_data.values() 
                         if comp['risk_level'] in ['High', 'Very High'])
    total_market_cap = sum(comp['market_cap'] or 0 for comp in companies_data.values())
    
    # Display metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            "Total Companies",
            total_companies,
            help="Number of companies being monitored"
        )
    
    with col2:
        score_color = get_color_for_score(avg_score)
        st.markdown(f"""
            <div style="text-align: center; padding: 10px; border-radius: 5px; background-color: {score_color}15;">
                <h3 style="color: {score_color}; margin: 0;">{avg_score:.1f}</h3>
                <p style="margin: 0; font-size: 14px;">Average Score</p>
                <p style="margin: 0; font-size: 12px; color: gray;">{score_change:+.1f} vs last period</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col3:
        risk_pct = (high_risk_count / total_companies) * 100 if total_companies > 0 else 0
        risk_color = "#dc3545" if risk_pct > 20 else "#ffc107" if risk_pct > 10 else "#28a745"
        st.markdown(f"""
            <div style="text-align: center; padding: 10px; border-radius: 5px; background-color: {risk_color}15;">
                <h3 style="color: {risk_color}; margin: 0;">{high_risk_count}</h3>
                <p style="margin: 0; font-size: 14px;">High Risk</p>
                <p style="margin: 0; font-size: 12px; color: gray;">{risk_pct:.1f}% of portfolio</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.metric(
            "Portfolio Value",
            format_currency(total_market_cap),
            help="Total market capitalization of monitored companies"
        )
    
    with col5:
        news_count = len(dashboard_data['recent_news'])
        alert_count = len([alert for alert in dashboard_data['recent_alerts'] 
                          if not alert.is_dismissed])
        st.metric(
            "Active Alerts",
            alert_count,
            delta=f"{news_count} news items",
            help="Active alerts and recent news items"
        )

def calculate_avg_score_change(companies_data):
    """Calculate average score change across all companies"""
    changes = []
    
    for company in companies_data.values():
        history = sorted(company['scores_history'], key=lambda x: x['date'], reverse=True)
        if len(history) >= 2:
            recent_score = history[0]['score']
            previous_score = history[1]['score']
            changes.append(recent_score - previous_score)
    
    return np.mean(changes) if changes else 0

def render_score_trend_chart(dashboard_data):
    """Render overall score trend chart"""
    st.subheader("📊 Score Trends")
    
    companies_data = dashboard_data['companies']
    
    # Aggregate daily scores
    all_scores = []
    for company in companies_data.values():
        for score_record in company['scores_history']:
            all_scores.append({
                'date': score_record['date'],
                'score': score_record['score'],
                'company': company['name']
            })
    
    if not all_scores:
        st.info("No score trend data available.")
        return
    
    df_scores = pd.DataFrame(all_scores)
    df_scores['date'] = pd.to_datetime(df_scores['date'])
    
    # Calculate daily averages
    daily_avg = df_scores.groupby(df_scores['date'].dt.date)['score'].mean().reset_index()
    daily_avg.columns = ['date', 'avg_score']
    
    # Create trend chart
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=daily_avg['date'],
        y=daily_avg['avg_score'],
        mode='lines+markers',
        name='Average Score',
        line=dict(color='#1f77b4', width=3),
        marker=dict(size=6),
        fill='tonexty' if len(daily_avg) > 1 else None,
        fillcolor='rgba(31, 119, 180, 0.1)'
    ))
    
    # Add individual company trends (top 3 by market cap)
    top_companies = sorted(companies_data.values(), 
                          key=lambda x: x['market_cap'] or 0, reverse=True)[:3]
    
    colors = ['#ff7f0e', '#2ca02c', '#d62728']
    
    for i, company in enumerate(top_companies):
        if company['scores_history']:
            company_df = pd.DataFrame(company['scores_history'])
            company_df['date'] = pd.to_datetime(company_df['date'])
            company_df = company_df.sort_values('date')
            
            fig.add_trace(go.Scatter(
                x=company_df['date'],
                y=company_df['score'],
                mode='lines',
                name=company['symbol'],
                line=dict(color=colors[i], width=2, dash='dot'),
                opacity=0.7
            ))
    
    fig.update_layout(
        title="Credit Score Trends",
        xaxis_title="Date",
        yaxis_title="Credit Score",
        yaxis=dict(range=[0, 100]),
        height=350,
        hovermode='x unified',
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    
    st.plotly_chart(fig, use_container_width=True)

def render_risk_distribution(dashboard_data):
    """Render risk level distribution pie chart"""
    st.subheader("🎯 Risk Distribution")
    
    companies_data = dashboard_data['companies']
    
    # Count risk levels
    risk_counts = {}
    for company in companies_data.values():
        risk_level = company['risk_level']
        risk_counts[risk_level] = risk_counts.get(risk_level, 0) + 1
    
    if not risk_counts:
        st.info("No risk distribution data available.")
        return
    
    # Create pie chart
    fig = px.pie(
        values=list(risk_counts.values()),
        names=list(risk_counts.keys()),
        title="Risk Level Distribution",
        color_discrete_map={
            'Very Low': '#28a745',
            'Low': '#20c997',
            'Medium': '#ffc107',
            'High': '#fd7e14',
            'Very High': '#dc3545'
        }
    )
    
    fig.update_traces(textposition='inside', textinfo='percent+label')
    fig.update_layout(height=350)
    
    st.plotly_chart(fig, use_container_width=True)

def render_sector_performance(dashboard_data):
    """Render sector performance analysis"""
    st.subheader("🏭 Sector Performance")
    
    companies_data = dashboard_data['companies']
    
    # Group by sector
    sector_data = {}
    for company in companies_data.values():
        sector = company['sector'] or 'Unknown'
        if sector not in sector_data:
            sector_data[sector] = {
                'scores': [],
                'companies': [],
                'market_cap': 0
            }
        
        sector_data[sector]['scores'].append(company['current_score'])
        sector_data[sector]['companies'].append(company['name'])
        sector_data[sector]['market_cap'] += company['market_cap'] or 0
    
    if not sector_data:
        st.info("No sector data available.")
        return
    
    # Calculate sector metrics
    sector_metrics = []
    for sector, data in sector_data.items():
        if data['scores']:
            sector_metrics.append({
                'Sector': sector,
                'Avg Score': np.mean(data['scores']),
                'Companies': len(data['companies']),
                'Market Cap': data['market_cap']
            })
    
    df_sectors = pd.DataFrame(sector_metrics)
    df_sectors = df_sectors.sort_values('Avg Score', ascending=True)
    
    # Create horizontal bar chart
    fig = px.bar(
        df_sectors,
        x='Avg Score',
        y='Sector',
        orientation='h',
        title="Average Credit Score by Sector",
        color='Avg Score',
        color_continuous_scale='RdYlGn',
        text='Avg Score'
    )
    
    fig.update_traces(texttemplate='%{text:.1f}', textposition='inside')
    fig.update_layout(height=350, coloraxis_showscale=False)
    fig.update_xaxes(range=[0, 100])
    
    st.plotly_chart(fig, use_container_width=True)

def render_recent_activity(dashboard_data):
    """Render recent activity feed"""
    st.subheader("📰 Recent Activity")
    
    recent_news = dashboard_data['recent_news']
    recent_alerts = dashboard_data['recent_alerts']
    
    # Combine and sort activities
    activities = []
    
    # Add news items
    for news in recent_news[:5]:
        activities.append({
            'type': 'news',
            'timestamp': news.published_at,
            'title': news.title[:60] + "..." if len(news.title) > 60 else news.title,
            'company': news.company.name if news.company else 'Unknown',
            'sentiment': news.sentiment_label or 'neutral',
            'impact': news.credit_impact or 0
        })
    
    # Add alerts
    for alert in recent_alerts[:5]:
        activities.append({
            'type': 'alert',
            'timestamp': alert.created_at,
            'title': alert.title,
            'company': alert.company.name if alert.company else 'Unknown',
            'severity': alert.severity,
            'score_change': alert.score_change
        })
    
    # Sort by timestamp
    activities.sort(key=lambda x: x['timestamp'], reverse=True)
    
    if not activities:
        st.info("No recent activity.")
        return
    
    # Display activities
    for activity in activities[:8]:
        timestamp = activity['timestamp'].strftime("%m/%d %H:%M")
        
        if activity['type'] == 'news':
            sentiment_color = {
                'positive': '#28a745',
                'negative': '#dc3545', 
                'neutral': '#6c757d'
            }.get(activity['sentiment'], '#6c757d')
            
            impact_str = f"{activity['impact']:+.1f}" if activity['impact'] else "0.0"
            
            st.markdown(f"""
                <div style="padding: 8px; margin: 4px 0; border-left: 3px solid {sentiment_color}; background-color: {sentiment_color}10;">
                    <strong>📰 {activity['company']}</strong> | {timestamp}<br>
                    <small>{activity['title']}</small><br>
                    <small style="color: {sentiment_color};">Sentiment: {activity['sentiment']} | Impact: {impact_str}</small>
                </div>
            """, unsafe_allow_html=True)
        
        else:  # alert
            severity_color = {
                'low': '#28a745',
                'medium': '#ffc107',
                'high': '#fd7e14',
                'critical': '#dc3545'
            }.get(activity['severity'], '#6c757d')
            
            score_change_str = f"{activity['score_change']:+.1f}" if activity['score_change'] else "N/A"
            
            st.markdown(f"""
                <div style="padding: 8px; margin: 4px 0; border-left: 3px solid {severity_color}; background-color: {severity_color}10;">
                    <strong>🚨 {activity['company']}</strong> | {timestamp}<br>
                    <small>{activity['title']}</small><br>
                    <small style="color: {severity_color};">Severity: {activity['severity']} | Change: {score_change_str}</small>
                </div>
            """, unsafe_allow_html=True)

def render_top_movers(dashboard_data):
    """Render top score movers"""
    st.subheader("📈📉 Top Score Movers")
    
    companies_data = dashboard_data['companies']
    
    # Calculate score changes
    movers = []
    for company in companies_data.values():
        history = sorted(company['scores_history'], key=lambda x: x['date'], reverse=True)
        if len(history) >= 2:
            current_score = history[0]['score']
            previous_score = history[1]['score']
            change = current_score - previous_score
            
            movers.append({
                'company': company['name'],
                'symbol': company['symbol'],
                'current_score': current_score,
                'change': change,
                'change_pct': (change / previous_score) * 100 if previous_score != 0 else 0,
                'risk_level': company['risk_level']
            })
    
    if not movers:
        st.info("No score movement data available.")
        return
    
    # Sort by absolute change
    movers.sort(key=lambda x: abs(x['change']), reverse=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**🚀 Biggest Gainers**")
        gainers = [m for m in movers if m['change'] > 0][:5]
        
        for mover in gainers:
            score_color = get_color_for_score(mover['current_score'])
            st.markdown(f"""
                <div style="padding: 10px; margin: 5px 0; border-left: 4px solid {score_color}; background-color: #28a74510;">
                    <strong>{mover['company']} ({mover['symbol']})</strong><br>
                    Score: {mover['current_score']:.1f} | Change: +{mover['change']:.1f} (+{mover['change_pct']:.1f}%)<br>
                    <small>Risk Level: {mover['risk_level']}</small>
                </div>
            """, unsafe_allow_html=True)
        
        if not gainers:
            st.info("No gainers this period.")
    
    with col2:
        st.markdown("**📉 Biggest Decliners**")
        decliners = [m for m in movers if m['change'] < 0][:5]
        
        for mover in decliners:
            score_color = get_color_for_score(mover['current_score'])
            st.markdown(f"""
                <div style="padding: 10px; margin: 5px 0; border-left: 4px solid {score_color}; background-color: #dc354510;">
                    <strong>{mover['company']} ({mover['symbol']})</strong><br>
                    Score: {mover['current_score']:.1f} | Change: {mover['change']:.1f} ({mover['change_pct']:.1f}%)<br>
                    <small>Risk Level: {mover['risk_level']}</small>
                </div>
            """, unsafe_allow_html=True)
        
        if not decliners:
            st.info("No decliners this period.")
