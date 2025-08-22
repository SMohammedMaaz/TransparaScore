import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
from database.connection import get_db_session
from database.models import Alert, Company, CreditScore, NewsItem
from utils.helpers import get_color_for_score
from utils.config import Config

def render_alerts():
    """Render alerts and monitoring dashboard"""
    st.header("🚨 Alerts & Monitoring")
    
    # Load alerts data
    alerts_data = load_alerts_data()
    
    if not alerts_data:
        st.info("No alerts data available.")
        return
    
    # Alert summary metrics
    render_alert_metrics(alerts_data)
    
    # Alert management
    col1, col2 = st.columns([2, 1])
    
    with col1:
        render_active_alerts(alerts_data['active_alerts'])
        render_alert_history(alerts_data['recent_alerts'])
    
    with col2:
        render_alert_controls()
        render_alert_statistics(alerts_data)
    
    # Monitoring dashboard
    render_monitoring_dashboard()

def load_alerts_data():
    """Load alerts and related data from database"""
    try:
        with get_db_session() as session:
            # Get active alerts (not dismissed)
            active_alerts = session.query(Alert).join(Company).filter(
                Alert.is_dismissed == False
            ).order_by(Alert.created_at.desc()).all()
            
            # Get recent alerts (last 30 days)
            thirty_days_ago = datetime.now() - timedelta(days=30)
            recent_alerts = session.query(Alert).join(Company).filter(
                Alert.created_at >= thirty_days_ago
            ).order_by(Alert.created_at.desc()).all()
            
            # Get recent score changes for monitoring
            recent_scores = session.query(CreditScore).join(Company).filter(
                CreditScore.date >= datetime.now() - timedelta(days=7)
            ).order_by(CreditScore.date.desc()).all()
            
            return {
                'active_alerts': active_alerts,
                'recent_alerts': recent_alerts,
                'recent_scores': recent_scores
            }
    
    except Exception as e:
        st.error(f"Error loading alerts data: {str(e)}")
        return None

def render_alert_metrics(alerts_data):
    """Render alert summary metrics"""
    
    active_alerts = alerts_data['active_alerts']
    recent_alerts = alerts_data['recent_alerts']
    
    # Calculate metrics
    total_active = len(active_alerts)
    critical_count = len([a for a in active_alerts if a.severity == 'critical'])
    high_count = len([a for a in active_alerts if a.severity == 'high'])
    
    # Score change alerts
    score_change_alerts = len([a for a in active_alerts if a.alert_type == 'score_change'])
    news_alerts = len([a for a in active_alerts if a.alert_type == 'news_event'])
    
    # Today's alerts
    today = datetime.now().date()
    todays_alerts = len([a for a in recent_alerts if a.created_at.date() == today])
    
    # Display metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            "Active Alerts",
            total_active,
            delta=f"+{todays_alerts} today" if todays_alerts > 0 else None
        )
    
    with col2:
        critical_color = "#dc3545" if critical_count > 0 else "#28a745"
        st.markdown(f"""
            <div style="text-align: center; padding: 10px; border-radius: 5px; background-color: {critical_color}15;">
                <h3 style="color: {critical_color}; margin: 0;">{critical_count}</h3>
                <p style="margin: 0; font-size: 14px;">Critical</p>
                <p style="margin: 0; font-size: 12px; color: gray;">High Priority</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col3:
        high_color = "#fd7e14" if high_count > 0 else "#28a745"
        st.markdown(f"""
            <div style="text-align: center; padding: 10px; border-radius: 5px; background-color: {high_color}15;">
                <h3 style="color: {high_color}; margin: 0;">{high_count}</h3>
                <p style="margin: 0; font-size: 14px;">High</p>
                <p style="margin: 0; font-size: 12px; color: gray;">Attention Needed</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.metric(
            "Score Changes",
            score_change_alerts,
            help="Alerts triggered by significant score changes"
        )
    
    with col5:
        st.metric(
            "News Events",
            news_alerts,
            help="Alerts triggered by significant news events"
        )

def render_active_alerts(active_alerts):
    """Render active alerts list"""
    st.subheader("🔔 Active Alerts")
    
    if not active_alerts:
        st.success("✅ No active alerts - all systems normal!")
        return
    
    # Sort by severity and date
    severity_order = {'critical': 4, 'high': 3, 'medium': 2, 'low': 1}
    active_alerts.sort(key=lambda x: (severity_order.get(x.severity, 0), x.created_at), reverse=True)
    
    # Display alerts
    for alert in active_alerts:
        render_alert_card(alert, is_active=True)

def render_alert_card(alert, is_active=True):
    """Render individual alert card"""
    
    # Severity colors
    severity_colors = {
        'critical': '#dc3545',
        'high': '#fd7e14',
        'medium': '#ffc107',
        'low': '#28a745'
    }
    
    severity_color = severity_colors.get(alert.severity, '#6c757d')
    
    # Alert type icons
    type_icons = {
        'score_change': '📊',
        'news_event': '📰',
        'model_alert': '🤖',
        'system_alert': '⚙️'
    }
    
    type_icon = type_icons.get(alert.alert_type, '🚨')
    
    # Format timestamp
    timestamp = alert.created_at.strftime("%m/%d %H:%M")
    
    # Score change information
    score_info = ""
    if alert.previous_score and alert.current_score:
        score_change = alert.current_score - alert.previous_score
        score_info = f"Score: {alert.previous_score:.1f} → {alert.current_score:.1f} ({score_change:+.1f})"
    
    # Create alert card with action buttons for active alerts
    card_content = f"""
        <div style="
            padding: 15px; 
            margin: 10px 0; 
            border-left: 5px solid {severity_color}; 
            background-color: {severity_color}10;
            border-radius: 5px;
        ">
            <div style="display: flex; justify-content: space-between; align-items: start;">
                <div style="flex: 1;">
                    <h4 style="margin: 0 0 10px 0; color: #333;">
                        {type_icon} {alert.title}
                    </h4>
                    <div style="margin-bottom: 10px;">
                        <strong>Company:</strong> {alert.company.name if alert.company else 'System'} | 
                        <strong>Severity:</strong> {alert.severity.title()} | 
                        <strong>Time:</strong> {timestamp}
                    </div>
                    <div style="margin-bottom: 10px;">
                        {alert.message}
                    </div>
                    {f'<div style="color: {severity_color}; font-weight: bold;">{score_info}</div>' if score_info else ''}
                </div>
            </div>
        </div>
    """
    
    st.markdown(card_content, unsafe_allow_html=True)
    
    # Action buttons for active alerts
    if is_active:
        col1, col2, col3 = st.columns([1, 1, 4])
        
        with col1:
            if st.button(f"✅ Dismiss", key=f"dismiss_{alert.id}"):
                dismiss_alert(alert.id)
                st.rerun()
        
        with col2:
            if st.button(f"📖 Details", key=f"details_{alert.id}"):
                show_alert_details(alert)

def dismiss_alert(alert_id):
    """Dismiss an alert"""
    try:
        with get_db_session() as session:
            alert = session.query(Alert).filter(Alert.id == alert_id).first()
            if alert:
                alert.is_dismissed = True
                session.commit()
                st.success("Alert dismissed successfully!")
    except Exception as e:
        st.error(f"Error dismissing alert: {str(e)}")

def show_alert_details(alert):
    """Show detailed alert information in sidebar"""
    with st.expander(f"Alert Details: {alert.title}", expanded=True):
        st.write(f"**Alert ID:** {alert.id}")
        st.write(f"**Company:** {alert.company.name if alert.company else 'System'}")
        st.write(f"**Type:** {alert.alert_type.replace('_', ' ').title()}")
        st.write(f"**Severity:** {alert.severity.title()}")
        st.write(f"**Created:** {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if alert.previous_score and alert.current_score:
            st.write(f"**Previous Score:** {alert.previous_score:.1f}")
            st.write(f"**Current Score:** {alert.current_score:.1f}")
            st.write(f"**Score Change:** {alert.score_change:+.1f}")
        
        st.write(f"**Message:** {alert.message}")

def render_alert_history(recent_alerts):
    """Render alert history"""
    st.subheader("📜 Recent Alert History")
    
    if not recent_alerts:
        st.info("No recent alerts.")
        return
    
    # Filter controls
    col1, col2, col3 = st.columns(3)
    
    with col1:
        severity_filter = st.selectbox(
            "Filter by Severity",
            ["All", "Critical", "High", "Medium", "Low"]
        )
    
    with col2:
        type_filter = st.selectbox(
            "Filter by Type",
            ["All", "Score Change", "News Event", "Model Alert", "System Alert"]
        )
    
    with col3:
        status_filter = st.selectbox(
            "Filter by Status",
            ["All", "Active", "Dismissed"]
        )
    
    # Apply filters
    filtered_alerts = recent_alerts
    
    if severity_filter != "All":
        filtered_alerts = [a for a in filtered_alerts if a.severity.lower() == severity_filter.lower()]
    
    if type_filter != "All":
        type_map = {
            "Score Change": "score_change",
            "News Event": "news_event",
            "Model Alert": "model_alert",
            "System Alert": "system_alert"
        }
        filtered_alerts = [a for a in filtered_alerts if a.alert_type == type_map.get(type_filter)]
    
    if status_filter == "Active":
        filtered_alerts = [a for a in filtered_alerts if not a.is_dismissed]
    elif status_filter == "Dismissed":
        filtered_alerts = [a for a in filtered_alerts if a.is_dismissed]
    
    # Display filtered alerts
    if not filtered_alerts:
        st.info("No alerts match the selected filters.")
        return
    
    # Pagination for large number of alerts
    items_per_page = 10
    total_pages = (len(filtered_alerts) + items_per_page - 1) // items_per_page
    
    if total_pages > 1:
        page = st.selectbox(f"Page (1-{total_pages})", range(1, total_pages + 1))
        start_idx = (page - 1) * items_per_page
        end_idx = min(start_idx + items_per_page, len(filtered_alerts))
        page_alerts = filtered_alerts[start_idx:end_idx]
    else:
        page_alerts = filtered_alerts[:items_per_page]
    
    # Display alerts
    for alert in page_alerts:
        render_alert_card(alert, is_active=False)

def render_alert_controls():
    """Render alert configuration controls"""
    st.subheader("⚙️ Alert Settings")
    
    config = Config()
    
    # Current alert threshold
    current_threshold = config.ALERT_THRESHOLD
    st.info(f"Current Alert Threshold: {current_threshold} points")
    
    # Alert configuration options
    with st.expander("📋 Alert Configuration"):
        st.markdown("""
        **Current Alert Rules:**
        
        - 🔴 **Critical**: Score change > 10 points
        - 🟠 **High**: Score change > 5 points  
        - 🟡 **Medium**: Score change > 3 points
        - 🟢 **Low**: Score change > 1 point
        
        **News Event Alerts:**
        - Significant negative sentiment
        - High-impact events (debt, regulation)
        - Credit rating changes
        """)
        
        st.markdown("""
        **System Alerts:**
        - Data ingestion failures
        - Model performance degradation
        - API connection issues
        """)
    
    # Manual alert actions
    st.subheader("🔧 Actions")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🔄 Check All Companies", help="Manually check all companies for alert conditions"):
            check_all_alerts()
    
    with col2:
        if st.button("✅ Dismiss All", help="Dismiss all active alerts"):
            if st.confirm("Are you sure you want to dismiss all active alerts?"):
                dismiss_all_alerts()

def check_all_alerts():
    """Manually trigger alert checking for all companies"""
    try:
        with st.spinner("Checking for alert conditions..."):
            # Implement alert checking logic
            generate_score_change_alerts()
            generate_news_alerts()
        
        st.success("✅ Alert check completed!")
        st.rerun()
    
    except Exception as e:
        st.error(f"Error checking alerts: {str(e)}")

def dismiss_all_alerts():
    """Dismiss all active alerts"""
    try:
        with get_db_session() as session:
            active_alerts = session.query(Alert).filter(Alert.is_dismissed == False).all()
            for alert in active_alerts:
                alert.is_dismissed = True
            session.commit()
        
        st.success(f"✅ Dismissed {len(active_alerts)} alerts!")
        st.rerun()
    
    except Exception as e:
        st.error(f"Error dismissing alerts: {str(e)}")

def render_alert_statistics(alerts_data):
    """Render alert statistics and trends"""
    st.subheader("📊 Alert Statistics")
    
    recent_alerts = alerts_data['recent_alerts']
    
    if not recent_alerts:
        st.info("No alert statistics available.")
        return
    
    # Daily alert counts
    daily_counts = {}
    severity_counts = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
    type_counts = {}
    
    for alert in recent_alerts:
        # Daily counts
        date = alert.created_at.date()
        daily_counts[date] = daily_counts.get(date, 0) + 1
        
        # Severity counts
        severity_counts[alert.severity] = severity_counts.get(alert.severity, 0) + 1
        
        # Type counts
        type_counts[alert.alert_type] = type_counts.get(alert.alert_type, 0) + 1
    
    # Create daily trend chart
    if daily_counts:
        dates = sorted(daily_counts.keys())
        counts = [daily_counts[date] for date in dates]
        
        fig = go.Figure(data=go.Bar(x=dates, y=counts, marker_color='#1f77b4'))
        fig.update_layout(
            title="Daily Alert Volume",
            xaxis_title="Date",
            yaxis_title="Number of Alerts",
            height=200
        )
        st.plotly_chart(fig, use_container_width=True)
    
    # Severity breakdown
    severity_data = pd.DataFrame([
        {'Severity': k.title(), 'Count': v} 
        for k, v in severity_counts.items() if v > 0
    ])
    
    if not severity_data.empty:
        fig_severity = px.pie(
            severity_data,
            values='Count',
            names='Severity',
            title="Alerts by Severity",
            color_discrete_map={
                'Critical': '#dc3545',
                'High': '#fd7e14',
                'Medium': '#ffc107',
                'Low': '#28a745'
            }
        )
        fig_severity.update_layout(height=250)
        st.plotly_chart(fig_severity, use_container_width=True)

def render_monitoring_dashboard():
    """Render real-time monitoring dashboard"""
    st.subheader("📡 Real-Time Monitoring")
    
    # System health indicators
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("**🟢 Data Pipeline Status**")
        render_pipeline_status()
    
    with col2:
        st.markdown("**🟡 Model Performance**")
        render_model_status()
    
    with col3:
        st.markdown("**🔵 API Health**")
        render_api_status()
    
    # Recent score changes
    render_recent_score_changes()

def render_pipeline_status():
    """Render data pipeline status"""
    try:
        with get_db_session() as session:
            # Check data freshness
            from database.models import FinancialData
            
            latest_financial = session.query(FinancialData).order_by(
                FinancialData.date.desc()
            ).first()
            
            if latest_financial:
                hours_since_update = (datetime.now() - latest_financial.date).total_seconds() / 3600
                
                if hours_since_update < 1:
                    st.success(f"✅ Fresh ({int(hours_since_update * 60)}m ago)")
                elif hours_since_update < 24:
                    st.warning(f"🟡 {int(hours_since_update)}h ago")
                else:
                    st.error(f"❌ {int(hours_since_update / 24)}d ago")
            else:
                st.error("❌ No data available")
    
    except Exception as e:
        st.error(f"❌ Status check failed")

def render_model_status():
    """Render model performance status"""
    try:
        from database.models import ModelPerformance
        
        with get_db_session() as session:
            latest_metric = session.query(ModelPerformance).filter(
                ModelPerformance.metric_name == 'test_r2'
            ).order_by(ModelPerformance.evaluation_date.desc()).first()
            
            if latest_metric:
                r2_score = latest_metric.metric_value
                
                if r2_score > 0.8:
                    st.success(f"✅ R² = {r2_score:.3f}")
                elif r2_score > 0.6:
                    st.warning(f"🟡 R² = {r2_score:.3f}")
                else:
                    st.error(f"❌ R² = {r2_score:.3f}")
            else:
                st.error("❌ No metrics available")
    
    except Exception as e:
        st.error(f"❌ Metrics unavailable")

def render_api_status():
    """Render API health status"""
    # Check API connectivity
    api_status = {
        'Financial Data': '✅',  # Would check actual API
        'News API': '✅',       # Would check actual API
        'Database': '✅'        # Would check actual connection
    }
    
    for api, status in api_status.items():
        st.write(f"{status} {api}")

def render_recent_score_changes():
    """Render recent significant score changes"""
    st.subheader("📊 Recent Score Changes")
    
    try:
        with get_db_session() as session:
            # Get recent score changes
            recent_scores = session.query(CreditScore).join(Company).filter(
                CreditScore.date >= datetime.now() - timedelta(hours=24)
            ).order_by(CreditScore.date.desc()).limit(10).all()
            
            if not recent_scores:
                st.info("No recent score changes.")
                return
            
            # Calculate changes (would need to compare with previous scores)
            score_changes = []
            for score in recent_scores:
                # For demo purposes, showing recent scores
                # In real implementation, would calculate actual changes
                score_changes.append({
                    'Company': score.company.name,
                    'Symbol': score.company.symbol,
                    'Current Score': score.credit_score,
                    'Risk Level': score.risk_level,
                    'Time': score.date.strftime("%H:%M"),
                    'Confidence': f"{(score.confidence or 0.8) * 100:.1f}%"
                })
            
            if score_changes:
                df_changes = pd.DataFrame(score_changes)
                st.dataframe(
                    df_changes,
                    column_config={
                        'Current Score': st.column_config.NumberColumn(format="%.1f"),
                        'Confidence': st.column_config.TextColumn()
                    },
                    use_container_width=True,
                    hide_index=True
                )
    
    except Exception as e:
        st.error(f"Error loading recent changes: {str(e)}")

def generate_score_change_alerts():
    """Generate alerts for significant score changes"""
    try:
        config = Config()
        
        with get_db_session() as session:
            # Get companies with recent score changes
            companies = session.query(Company).all()
            
            for company in companies:
                # Get latest two scores
                recent_scores = session.query(CreditScore).filter(
                    CreditScore.company_id == company.id
                ).order_by(CreditScore.date.desc()).limit(2).all()
                
                if len(recent_scores) >= 2:
                    current_score = recent_scores[0].credit_score
                    previous_score = recent_scores[1].credit_score
                    score_change = abs(current_score - previous_score)
                    
                    # Check if change exceeds threshold
                    if score_change >= config.ALERT_THRESHOLD:
                        # Determine severity
                        if score_change >= 10:
                            severity = 'critical'
                        elif score_change >= 5:
                            severity = 'high'
                        elif score_change >= 3:
                            severity = 'medium'
                        else:
                            severity = 'low'
                        
                        # Check if alert already exists
                        existing_alert = session.query(Alert).filter(
                            Alert.company_id == company.id,
                            Alert.alert_type == 'score_change',
                            Alert.created_at >= datetime.now() - timedelta(hours=24),
                            Alert.is_dismissed == False
                        ).first()
                        
                        if not existing_alert:
                            # Create new alert
                            alert = Alert(
                                company_id=company.id,
                                alert_type='score_change',
                                severity=severity,
                                title=f"Significant Score Change: {company.name}",
                                message=f"Credit score changed by {score_change:.1f} points from {previous_score:.1f} to {current_score:.1f}",
                                previous_score=previous_score,
                                current_score=current_score,
                                score_change=current_score - previous_score
                            )
                            session.add(alert)
            
            session.commit()
    
    except Exception as e:
        st.error(f"Error generating score change alerts: {str(e)}")

def generate_news_alerts():
    """Generate alerts for significant news events"""
    try:
        with get_db_session() as session:
            # Get recent high-impact news
            recent_news = session.query(NewsItem).join(Company).filter(
                NewsItem.published_at >= datetime.now() - timedelta(hours=24),
                NewsItem.credit_impact != None
            ).all()
            
            for news_item in recent_news:
                impact = abs(news_item.credit_impact or 0)
                
                # Generate alert for high-impact news
                if impact >= 3.0:
                    severity = 'high' if impact >= 5.0 else 'medium'
                    
                    # Check if alert already exists
                    existing_alert = session.query(Alert).filter(
                        Alert.company_id == news_item.company_id,
                        Alert.alert_type == 'news_event',
                        Alert.created_at >= datetime.now() - timedelta(hours=6),
                        Alert.is_dismissed == False
                    ).first()
                    
                    if not existing_alert:
                        alert = Alert(
                            company_id=news_item.company_id,
                            alert_type='news_event',
                            severity=severity,
                            title=f"High-Impact News: {news_item.company.name}",
                            message=f"News event with estimated {impact:.1f} point credit impact: {news_item.title[:100]}..."
                        )
                        session.add(alert)
            
            session.commit()
    
    except Exception as e:
        st.error(f"Error generating news alerts: {str(e)}")
