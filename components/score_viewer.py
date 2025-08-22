import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from database.connection import get_db_session
from database.models import Company, CreditScore, ScoreExplanation
from utils.config import Config
from utils.helpers import get_color_for_score, format_percentage

def render_score_viewer():
    """Render the credit score viewer component"""
    st.header("📊 Credit Score Analysis")
    
    config = Config()
    
    # Company selection
    with get_db_session() as session:
        companies = session.query(Company).all()
        if not companies:
            st.warning("No companies found in database. Please wait for initial data loading.")
            return
        
        company_options = {f"{company.name} ({company.symbol})": company.id for company in companies}
        selected_company_name = st.selectbox("Select Company", list(company_options.keys()))
        selected_company_id = company_options[selected_company_name]
        
        # Get selected company details
        selected_company = session.query(Company).filter(Company.id == selected_company_id).first()
    
    if not selected_company:
        st.error("Selected company not found.")
        return
    
    # Display company information
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Company", selected_company.name)
        st.caption(f"Symbol: {selected_company.symbol}")
    
    with col2:
        st.metric("Sector", selected_company.sector or "N/A")
        st.caption(f"Industry: {selected_company.industry or 'N/A'}")
    
    with col3:
        if selected_company.market_cap:
            from utils.helpers import format_currency
            st.metric("Market Cap", format_currency(selected_company.market_cap))
        else:
            st.metric("Market Cap", "N/A")
    
    # Get latest credit score
    with get_db_session() as session:
        latest_score = session.query(CreditScore).filter(
            CreditScore.company_id == selected_company_id
        ).order_by(CreditScore.date.desc()).first()
        
        if not latest_score:
            st.warning("No credit score data available for this company. Scores are updated every 15 minutes.")
            return
        
        # Get historical scores for trend analysis
        historical_scores = session.query(CreditScore).filter(
            CreditScore.company_id == selected_company_id
        ).order_by(CreditScore.date.desc()).limit(30).all()
    
    # Display current score
    st.subheader("Current Credit Score")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        score_color = get_color_for_score(latest_score.credit_score)
        st.markdown(f"""
            <div style="text-align: center; padding: 20px; border-radius: 10px; background-color: {score_color}15; border: 2px solid {score_color};">
                <h1 style="color: {score_color}; margin: 0;">{latest_score.credit_score:.1f}</h1>
                <p style="margin: 5px 0 0 0;">Credit Score</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col2:
        risk_colors = {
            'Very Low': '#28a745',
            'Low': '#ffc107', 
            'Medium': '#fd7e14',
            'High': '#dc3545',
            'Very High': '#721c24'
        }
        risk_color = risk_colors.get(latest_score.risk_level, '#6c757d')
        st.markdown(f"""
            <div style="text-align: center; padding: 20px; border-radius: 10px; background-color: {risk_color}15; border: 2px solid {risk_color};">
                <h3 style="color: {risk_color}; margin: 0;">{latest_score.risk_level}</h3>
                <p style="margin: 5px 0 0 0;">Risk Level</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col3:
        confidence_pct = latest_score.confidence * 100 if latest_score.confidence else 80
        st.metric("Model Confidence", f"{confidence_pct:.1f}%")
        st.caption(f"Model: {latest_score.model_version or 'v1.0'}")
    
    with col4:
        st.metric("Last Updated", latest_score.date.strftime("%Y-%m-%d %H:%M"))
        if latest_score.sp_rating or latest_score.moody_rating:
            st.caption(f"S&P: {latest_score.sp_rating or 'N/A'} | Moody's: {latest_score.moody_rating or 'N/A'}")
    
    # Score trend chart
    if len(historical_scores) > 1:
        st.subheader("📈 Score Trend")
        
        # Prepare data for plotting
        trend_data = []
        for score in reversed(historical_scores):
            trend_data.append({
                'Date': score.date,
                'Score': score.credit_score,
                'Risk Level': score.risk_level
            })
        
        df_trend = pd.DataFrame(trend_data)
        
        # Create line chart
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=df_trend['Date'],
            y=df_trend['Score'],
            mode='lines+markers',
            name='Credit Score',
            line=dict(color='#1f77b4', width=3),
            marker=dict(size=8),
            hovertemplate='<b>Date:</b> %{x}<br><b>Score:</b> %{y:.1f}<br><extra></extra>'
        ))
        
        # Add risk level zones
        fig.add_hline(y=80, line_dash="dash", line_color="green", opacity=0.3)
        fig.add_hline(y=60, line_dash="dash", line_color="orange", opacity=0.3)
        fig.add_hline(y=40, line_dash="dash", line_color="red", opacity=0.3)
        fig.add_hline(y=20, line_dash="dash", line_color="darkred", opacity=0.3)
        
        # Annotations for risk levels
        fig.add_annotation(x=df_trend['Date'].iloc[-1], y=90, text="Very Low Risk", 
                          showarrow=False, font=dict(size=10, color="green"))
        fig.add_annotation(x=df_trend['Date'].iloc[-1], y=70, text="Low Risk", 
                          showarrow=False, font=dict(size=10, color="orange"))
        fig.add_annotation(x=df_trend['Date'].iloc[-1], y=50, text="Medium Risk", 
                          showarrow=False, font=dict(size=10, color="orange"))
        fig.add_annotation(x=df_trend['Date'].iloc[-1], y=30, text="High Risk", 
                          showarrow=False, font=dict(size=10, color="red"))
        
        fig.update_layout(
            title="Credit Score Trend Over Time",
            xaxis_title="Date",
            yaxis_title="Credit Score",
            yaxis=dict(range=[0, 100]),
            height=400,
            hovermode='x unified'
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Score change analysis
        if len(historical_scores) >= 2:
            current_score = historical_scores[0].credit_score
            previous_score = historical_scores[1].credit_score
            score_change = current_score - previous_score
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                change_color = "green" if score_change > 0 else "red" if score_change < 0 else "gray"
                change_icon = "📈" if score_change > 0 else "📉" if score_change < 0 else "➡️"
                st.metric(
                    "Score Change", 
                    f"{score_change:+.1f}",
                    delta=f"{score_change:+.1f} points"
                )
            
            with col2:
                if len(historical_scores) >= 7:
                    week_ago_score = historical_scores[6].credit_score
                    weekly_change = current_score - week_ago_score
                    st.metric("7-Day Change", f"{weekly_change:+.1f}")
            
            with col3:
                if len(historical_scores) >= 30:
                    month_ago_score = historical_scores[29].credit_score
                    monthly_change = current_score - month_ago_score
                    st.metric("30-Day Change", f"{monthly_change:+.1f}")

def render_score_distribution():
    """Render score distribution across all companies"""
    st.subheader("🎯 Score Distribution")
    
    with get_db_session() as session:
        # Get latest scores for all companies
        latest_scores = session.query(
            CreditScore.credit_score,
            CreditScore.risk_level,
            Company.name,
            Company.sector
        ).join(Company).filter(
            CreditScore.id.in_(
                session.query(CreditScore.id).filter(
                    CreditScore.company_id == Company.id
                ).order_by(CreditScore.date.desc()).limit(1).subquery()
            )
        ).all()
        
        if not latest_scores:
            st.info("No score data available yet.")
            return
        
        # Create DataFrame
        scores_df = pd.DataFrame([
            {
                'Company': score.name,
                'Score': score.credit_score,
                'Risk Level': score.risk_level,
                'Sector': score.sector or 'Unknown'
            }
            for score in latest_scores
        ])
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Score distribution histogram
            fig_hist = px.histogram(
                scores_df, 
                x='Score', 
                nbins=20,
                title='Credit Score Distribution',
                color_discrete_sequence=['#1f77b4']
            )
            fig_hist.update_layout(height=300)
            st.plotly_chart(fig_hist, use_container_width=True)
        
        with col2:
            # Risk level pie chart
            risk_counts = scores_df['Risk Level'].value_counts()
            fig_pie = px.pie(
                values=risk_counts.values,
                names=risk_counts.index,
                title='Risk Level Distribution',
                color_discrete_map={
                    'Very Low': '#28a745',
                    'Low': '#ffc107',
                    'Medium': '#fd7e14', 
                    'High': '#dc3545',
                    'Very High': '#721c24'
                }
            )
            fig_pie.update_layout(height=300)
            st.plotly_chart(fig_pie, use_container_width=True)
        
        # Sector analysis
        if len(scores_df['Sector'].unique()) > 1:
            st.subheader("📊 Scores by Sector")
            
            fig_box = px.box(
                scores_df,
                x='Sector',
                y='Score',
                title='Credit Score Distribution by Sector'
            )
            fig_box.update_layout(height=400)
            fig_box.update_xaxes(tickangle=45)
            st.plotly_chart(fig_box, use_container_width=True)
        
        # Top and bottom performers
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("🏆 Top Performers")
            top_performers = scores_df.nlargest(5, 'Score')
            for idx, row in top_performers.iterrows():
                score_color = get_color_for_score(row['Score'])
                st.markdown(f"""
                    <div style="padding: 10px; margin: 5px 0; border-left: 4px solid {score_color}; background-color: {score_color}10;">
                        <strong>{row['Company']}</strong><br>
                        Score: {row['Score']:.1f} | {row['Risk Level']}
                    </div>
                """, unsafe_allow_html=True)
        
        with col2:
            st.subheader("⚠️ Bottom Performers")
            bottom_performers = scores_df.nsmallest(5, 'Score')
            for idx, row in bottom_performers.iterrows():
                score_color = get_color_for_score(row['Score'])
                st.markdown(f"""
                    <div style="padding: 10px; margin: 5px 0; border-left: 4px solid {score_color}; background-color: {score_color}10;">
                        <strong>{row['Company']}</strong><br>
                        Score: {row['Score']:.1f} | {row['Risk Level']}
                    </div>
                """, unsafe_allow_html=True)
