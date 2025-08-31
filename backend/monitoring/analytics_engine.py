#!/usr/bin/env python3
"""Analytics Engine for Connect by Snash Framework.

This module provides advanced analytics capabilities for processing
collected metrics, generating insights, detecting anomalies, and
providing predictive analytics for system optimization.
"""

import asyncio
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, field
from collections import defaultdict
import json
import logging
from pathlib import Path
import statistics
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import DBSCAN
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score

# Internal imports
from .metrics_collector import MetricsCollector, MetricSeries, MetricPoint
from ..core.database_manager import DatabaseManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class AnalyticsInsight:
    """Represents an analytics insight or finding."""
    title: str
    description: str
    severity: str  # 'info', 'warning', 'critical'
    category: str  # 'performance', 'usage', 'anomaly', 'prediction'
    metric_name: str
    value: float
    threshold: Optional[float] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)


@dataclass
class TrendAnalysis:
    """Represents trend analysis results."""
    metric_name: str
    trend_direction: str  # 'increasing', 'decreasing', 'stable'
    trend_strength: float  # 0-1, where 1 is strongest trend
    slope: float
    r_squared: float
    prediction_7d: float
    prediction_30d: float
    confidence_interval: Tuple[float, float]
    analysis_period: timedelta
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AnomalyDetection:
    """Represents anomaly detection results."""
    metric_name: str
    anomaly_score: float
    is_anomaly: bool
    anomaly_type: str  # 'spike', 'drop', 'pattern_break'
    detected_at: datetime
    value: float
    expected_range: Tuple[float, float]
    severity: str  # 'low', 'medium', 'high'
    context: Dict[str, Any] = field(default_factory=dict)


class AnalyticsEngine:
    """Advanced analytics engine for metrics processing and insights."""
    
    def __init__(self, 
                 metrics_collector: MetricsCollector,
                 database_manager: DatabaseManager,
                 analysis_interval: int = 300,  # 5 minutes
                 anomaly_sensitivity: float = 0.1,
                 trend_analysis_window: int = 24):  # hours
        """Initialize analytics engine.
        
        Args:
            metrics_collector: MetricsCollector instance
            database_manager: Database manager instance
            analysis_interval: Analysis interval in seconds
            anomaly_sensitivity: Sensitivity for anomaly detection (0-1)
            trend_analysis_window: Window for trend analysis in hours
        """
        self.metrics_collector = metrics_collector
        self.database_manager = database_manager
        self.analysis_interval = analysis_interval
        self.anomaly_sensitivity = anomaly_sensitivity
        self.trend_analysis_window = trend_analysis_window
        
        # Analytics state
        self.is_analyzing = False
        self.analysis_task: Optional[asyncio.Task] = None
        
        # Results storage
        self.insights: List[AnalyticsInsight] = []
        self.trend_analyses: Dict[str, TrendAnalysis] = {}
        self.anomaly_detections: List[AnomalyDetection] = []
        
        # ML models for anomaly detection
        self.isolation_forests: Dict[str, IsolationForest] = {}
        self.scalers: Dict[str, StandardScaler] = {}
        
        # Thresholds and baselines
        self.performance_thresholds = {
            'system.cpu.usage': {'warning': 70, 'critical': 90},
            'system.memory.usage': {'warning': 80, 'critical': 95},
            'system.disk.usage': {'warning': 85, 'critical': 95},
            'app.requests.duration': {'warning': 1.0, 'critical': 5.0},
            'app.errors.total': {'warning': 10, 'critical': 50},
            'business.workflows.success_rate': {'warning': 90, 'critical': 80}
        }
        
        logger.info("AnalyticsEngine initialized")
    
    async def start_analysis(self):
        """Start continuous analytics processing."""
        if self.is_analyzing:
            logger.warning("Analytics already running")
            return
        
        self.is_analyzing = True
        self.analysis_task = asyncio.create_task(self._analysis_loop())
        logger.info("Analytics engine started")
    
    async def stop_analysis(self):
        """Stop analytics processing."""
        if not self.is_analyzing:
            return
        
        self.is_analyzing = False
        if self.analysis_task:
            self.analysis_task.cancel()
            try:
                await self.analysis_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Analytics engine stopped")
    
    async def _analysis_loop(self):
        """Main analysis loop."""
        while self.is_analyzing:
            try:
                await self._run_analysis_cycle()
                await asyncio.sleep(self.analysis_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in analytics loop: {e}")
                await asyncio.sleep(self.analysis_interval)
    
    async def _run_analysis_cycle(self):
        """Run a complete analysis cycle."""
        logger.debug("Running analytics cycle")
        
        # Get current metrics
        current_metrics = self.metrics_collector.get_current_metrics()
        
        # Run different types of analysis
        await asyncio.gather(
            self._analyze_performance_metrics(),
            self._detect_anomalies(),
            self._analyze_trends(),
            self._analyze_usage_patterns(),
            self._generate_insights()
        )
        
        # Clean up old results
        self._cleanup_old_results()
    
    async def _analyze_performance_metrics(self):
        """Analyze performance metrics against thresholds."""
        try:
            for metric_name, thresholds in self.performance_thresholds.items():
                series = self.metrics_collector.get_metric_series(metric_name)
                if not series or not series.points:
                    continue
                
                latest_point = series.get_latest()
                if not latest_point:
                    continue
                
                current_value = latest_point.value
                
                # Check against thresholds
                if current_value >= thresholds.get('critical', float('inf')):
                    insight = AnalyticsInsight(
                        title=f"Critical {metric_name} Level",
                        description=f"{metric_name} is at critical level: {current_value:.2f}",
                        severity='critical',
                        category='performance',
                        metric_name=metric_name,
                        value=current_value,
                        threshold=thresholds['critical'],
                        recommendations=[
                            f"Immediate attention required for {metric_name}",
                            "Check system resources and optimize if necessary",
                            "Consider scaling if this is a persistent issue"
                        ]
                    )
                    self.insights.append(insight)
                    
                elif current_value >= thresholds.get('warning', float('inf')):
                    insight = AnalyticsInsight(
                        title=f"Warning {metric_name} Level",
                        description=f"{metric_name} is approaching critical level: {current_value:.2f}",
                        severity='warning',
                        category='performance',
                        metric_name=metric_name,
                        value=current_value,
                        threshold=thresholds['warning'],
                        recommendations=[
                            f"Monitor {metric_name} closely",
                            "Consider proactive optimization",
                            "Review recent changes that might affect performance"
                        ]
                    )
                    self.insights.append(insight)
                    
        except Exception as e:
            logger.error(f"Error analyzing performance metrics: {e}")
    
    async def _detect_anomalies(self):
        """Detect anomalies in metric data using ML techniques."""
        try:
            for metric_name, series in self.metrics_collector.metrics.items():
                if not series.points or len(series.points) < 10:
                    continue
                
                # Prepare data for anomaly detection
                values = np.array([p.value for p in series.points]).reshape(-1, 1)
                timestamps = [p.timestamp for p in series.points]
                
                # Initialize or update isolation forest for this metric
                if metric_name not in self.isolation_forests:
                    self.isolation_forests[metric_name] = IsolationForest(
                        contamination=self.anomaly_sensitivity,
                        random_state=42
                    )
                    self.scalers[metric_name] = StandardScaler()
                
                # Scale the data
                scaler = self.scalers[metric_name]
                scaled_values = scaler.fit_transform(values)
                
                # Detect anomalies
                isolation_forest = self.isolation_forests[metric_name]
                anomaly_scores = isolation_forest.fit_predict(scaled_values)
                anomaly_scores_prob = isolation_forest.score_samples(scaled_values)
                
                # Process recent anomalies
                recent_cutoff = datetime.utcnow() - timedelta(minutes=30)
                for i, (score, prob_score, timestamp, value) in enumerate(
                    zip(anomaly_scores, anomaly_scores_prob, timestamps, values.flatten())
                ):
                    if timestamp < recent_cutoff:
                        continue
                    
                    if score == -1:  # Anomaly detected
                        # Determine anomaly type
                        anomaly_type = self._classify_anomaly_type(values, i)
                        
                        # Calculate expected range
                        normal_values = values[anomaly_scores == 1]
                        if len(normal_values) > 0:
                            expected_range = (
                                float(np.percentile(normal_values, 5)),
                                float(np.percentile(normal_values, 95))
                            )
                        else:
                            expected_range = (float(value), float(value))
                        
                        # Determine severity
                        severity = 'high' if abs(prob_score) > 0.5 else 'medium' if abs(prob_score) > 0.3 else 'low'
                        
                        anomaly = AnomalyDetection(
                            metric_name=metric_name,
                            anomaly_score=float(abs(prob_score)),
                            is_anomaly=True,
                            anomaly_type=anomaly_type,
                            detected_at=timestamp,
                            value=float(value),
                            expected_range=expected_range,
                            severity=severity,
                            context={
                                'recent_average': float(np.mean(values[-10:])),
                                'historical_average': float(np.mean(values)),
                                'standard_deviation': float(np.std(values))
                            }
                        )
                        
                        self.anomaly_detections.append(anomaly)
                        
                        # Create insight for significant anomalies
                        if severity in ['high', 'medium']:
                            insight = AnalyticsInsight(
                                title=f"Anomaly Detected in {metric_name}",
                                description=f"Unusual {anomaly_type} detected: {value:.2f} (expected: {expected_range[0]:.2f}-{expected_range[1]:.2f})",
                                severity='warning' if severity == 'medium' else 'critical',
                                category='anomaly',
                                metric_name=metric_name,
                                value=float(value),
                                metadata=anomaly.context,
                                recommendations=[
                                    f"Investigate cause of {anomaly_type} in {metric_name}",
                                    "Check for recent system changes or external factors",
                                    "Monitor closely for pattern continuation"
                                ]
                            )
                            self.insights.append(insight)
                            
        except Exception as e:
            logger.error(f"Error detecting anomalies: {e}")
    
    def _classify_anomaly_type(self, values: np.ndarray, anomaly_index: int) -> str:
        """Classify the type of anomaly detected."""
        if anomaly_index == 0 or anomaly_index == len(values) - 1:
            return 'edge_case'
        
        current_value = values[anomaly_index]
        prev_value = values[anomaly_index - 1]
        next_value = values[anomaly_index + 1] if anomaly_index + 1 < len(values) else current_value
        
        # Calculate local average
        local_window = max(1, min(5, anomaly_index, len(values) - anomaly_index - 1))
        local_avg = np.mean(values[max(0, anomaly_index - local_window):min(len(values), anomaly_index + local_window + 1)])
        
        if current_value > local_avg * 1.5:
            return 'spike'
        elif current_value < local_avg * 0.5:
            return 'drop'
        else:
            return 'pattern_break'
    
    async def _analyze_trends(self):
        """Analyze trends in metric data."""
        try:
            analysis_window = timedelta(hours=self.trend_analysis_window)
            cutoff_time = datetime.utcnow() - analysis_window
            
            for metric_name, series in self.metrics_collector.metrics.items():
                if not series.points or len(series.points) < 5:
                    continue
                
                # Filter points within analysis window
                recent_points = [p for p in series.points if p.timestamp >= cutoff_time]
                if len(recent_points) < 5:
                    continue
                
                # Prepare data for trend analysis
                timestamps = [(p.timestamp - recent_points[0].timestamp).total_seconds() / 3600 for p in recent_points]
                values = [p.value for p in recent_points]
                
                # Perform linear regression
                X = np.array(timestamps).reshape(-1, 1)
                y = np.array(values)
                
                model = LinearRegression()
                model.fit(X, y)
                
                # Calculate trend metrics
                slope = model.coef_[0]
                r_squared = r2_score(y, model.predict(X))
                
                # Determine trend direction and strength
                if abs(slope) < 0.01:  # Threshold for "stable"
                    trend_direction = 'stable'
                    trend_strength = 1 - abs(slope) / 0.01
                elif slope > 0:
                    trend_direction = 'increasing'
                    trend_strength = min(1.0, abs(slope) / np.std(values))
                else:
                    trend_direction = 'decreasing'
                    trend_strength = min(1.0, abs(slope) / np.std(values))
                
                # Make predictions
                prediction_7d = model.predict([[timestamps[-1] + 24 * 7]])[0]
                prediction_30d = model.predict([[timestamps[-1] + 24 * 30]])[0]
                
                # Calculate confidence interval (simplified)
                residuals = y - model.predict(X)
                mse = mean_squared_error(y, model.predict(X))
                confidence_interval = (
                    prediction_7d - 1.96 * np.sqrt(mse),
                    prediction_7d + 1.96 * np.sqrt(mse)
                )
                
                trend_analysis = TrendAnalysis(
                    metric_name=metric_name,
                    trend_direction=trend_direction,
                    trend_strength=trend_strength,
                    slope=slope,
                    r_squared=r_squared,
                    prediction_7d=prediction_7d,
                    prediction_30d=prediction_30d,
                    confidence_interval=confidence_interval,
                    analysis_period=analysis_window
                )
                
                self.trend_analyses[metric_name] = trend_analysis
                
                # Generate insights for significant trends
                if trend_strength > 0.7 and r_squared > 0.5:
                    if trend_direction == 'increasing' and metric_name in ['system.cpu.usage', 'system.memory.usage', 'app.errors.total']:
                        insight = AnalyticsInsight(
                            title=f"Increasing Trend in {metric_name}",
                            description=f"{metric_name} shows strong increasing trend (slope: {slope:.4f}, R²: {r_squared:.3f})",
                            severity='warning',
                            category='prediction',
                            metric_name=metric_name,
                            value=slope,
                            metadata={
                                'trend_strength': trend_strength,
                                'r_squared': r_squared,
                                'prediction_7d': prediction_7d,
                                'prediction_30d': prediction_30d
                            },
                            recommendations=[
                                f"Monitor {metric_name} closely for continued increase",
                                "Consider proactive scaling or optimization",
                                "Investigate root cause of increasing trend"
                            ]
                        )
                        self.insights.append(insight)
                        
        except Exception as e:
            logger.error(f"Error analyzing trends: {e}")
    
    async def _analyze_usage_patterns(self):
        """Analyze usage patterns and identify optimization opportunities."""
        try:
            # Analyze request patterns
            request_series = self.metrics_collector.get_metric_series('app.requests.total')
            if request_series and len(request_series.points) > 24:  # At least 24 data points
                # Extract hourly patterns
                hourly_requests = defaultdict(list)
                for point in request_series.points[-24*7:]:  # Last week
                    hour = point.timestamp.hour
                    hourly_requests[hour].append(point.value)
                
                # Find peak and low usage hours
                hourly_averages = {hour: np.mean(values) for hour, values in hourly_requests.items()}
                if hourly_averages:
                    peak_hour = max(hourly_averages, key=hourly_averages.get)
                    low_hour = min(hourly_averages, key=hourly_averages.get)
                    
                    peak_usage = hourly_averages[peak_hour]
                    low_usage = hourly_averages[low_hour]
                    
                    if peak_usage > low_usage * 2:  # Significant difference
                        insight = AnalyticsInsight(
                            title="Usage Pattern Analysis",
                            description=f"Peak usage at hour {peak_hour} ({peak_usage:.1f}) vs low at hour {low_hour} ({low_usage:.1f})",
                            severity='info',
                            category='usage',
                            metric_name='app.requests.total',
                            value=peak_usage / low_usage,
                            metadata={
                                'peak_hour': peak_hour,
                                'low_hour': low_hour,
                                'peak_usage': peak_usage,
                                'low_usage': low_usage
                            },
                            recommendations=[
                                "Consider auto-scaling based on usage patterns",
                                "Schedule maintenance during low usage hours",
                                "Optimize resource allocation for peak hours"
                            ]
                        )
                        self.insights.append(insight)
                        
        except Exception as e:
            logger.error(f"Error analyzing usage patterns: {e}")
    
    async def _generate_insights(self):
        """Generate additional insights based on combined metrics analysis."""
        try:
            # Analyze correlation between metrics
            await self._analyze_metric_correlations()
            
            # Generate capacity planning insights
            await self._generate_capacity_insights()
            
            # Analyze error patterns
            await self._analyze_error_patterns()
            
        except Exception as e:
            logger.error(f"Error generating insights: {e}")
    
    async def _analyze_metric_correlations(self):
        """Analyze correlations between different metrics."""
        try:
            # Get metrics data for correlation analysis
            metrics_data = {}
            min_points = float('inf')
            
            for name, series in self.metrics_collector.metrics.items():
                if series.points and len(series.points) > 10:
                    metrics_data[name] = [p.value for p in series.points[-100:]]  # Last 100 points
                    min_points = min(min_points, len(metrics_data[name]))
            
            if len(metrics_data) < 2 or min_points < 10:
                return
            
            # Truncate all series to same length
            for name in metrics_data:
                metrics_data[name] = metrics_data[name][-min_points:]
            
            # Calculate correlations
            metric_names = list(metrics_data.keys())
            for i, metric1 in enumerate(metric_names):
                for metric2 in metric_names[i+1:]:
                    correlation = np.corrcoef(metrics_data[metric1], metrics_data[metric2])[0, 1]
                    
                    if abs(correlation) > 0.7:  # Strong correlation
                        insight = AnalyticsInsight(
                            title=f"Strong Correlation: {metric1} & {metric2}",
                            description=f"Strong {'positive' if correlation > 0 else 'negative'} correlation ({correlation:.3f}) detected",
                            severity='info',
                            category='usage',
                            metric_name=f"{metric1}+{metric2}",
                            value=correlation,
                            metadata={
                                'metric1': metric1,
                                'metric2': metric2,
                                'correlation_coefficient': correlation
                            },
                            recommendations=[
                                "Consider this correlation in capacity planning",
                                "Monitor both metrics together for optimization",
                                "Use correlation for predictive scaling"
                            ]
                        )
                        self.insights.append(insight)
                        
        except Exception as e:
            logger.error(f"Error analyzing metric correlations: {e}")
    
    async def _generate_capacity_insights(self):
        """Generate capacity planning insights."""
        try:
            # Analyze resource utilization trends
            resource_metrics = ['system.cpu.usage', 'system.memory.usage', 'system.disk.usage']
            
            for metric_name in resource_metrics:
                trend = self.trend_analyses.get(metric_name)
                if not trend:
                    continue
                
                # Check if resource will reach capacity soon
                if trend.trend_direction == 'increasing' and trend.trend_strength > 0.5:
                    current_series = self.metrics_collector.get_metric_series(metric_name)
                    if current_series:
                        current_value = current_series.get_latest().value if current_series.get_latest() else 0
                        
                        # Estimate time to reach 90% capacity
                        if trend.slope > 0:
                            time_to_90_percent = (90 - current_value) / trend.slope  # hours
                            
                            if 0 < time_to_90_percent < 24 * 7:  # Within a week
                                insight = AnalyticsInsight(
                                    title=f"Capacity Warning: {metric_name}",
                                    description=f"{metric_name} may reach 90% capacity in {time_to_90_percent:.1f} hours",
                                    severity='warning',
                                    category='prediction',
                                    metric_name=metric_name,
                                    value=time_to_90_percent,
                                    metadata={
                                        'current_value': current_value,
                                        'trend_slope': trend.slope,
                                        'estimated_capacity_time': time_to_90_percent
                                    },
                                    recommendations=[
                                        f"Plan capacity expansion for {metric_name}",
                                        "Consider resource optimization",
                                        "Monitor usage patterns for scaling decisions"
                                    ]
                                )
                                self.insights.append(insight)
                                
        except Exception as e:
            logger.error(f"Error generating capacity insights: {e}")
    
    async def _analyze_error_patterns(self):
        """Analyze error patterns and frequencies."""
        try:
            error_series = self.metrics_collector.get_metric_series('app.errors.total')
            if not error_series or len(error_series.points) < 10:
                return
            
            # Analyze error rate changes
            recent_errors = [p.value for p in error_series.points[-24:]]  # Last 24 points
            historical_errors = [p.value for p in error_series.points[:-24]] if len(error_series.points) > 24 else []
            
            if historical_errors:
                recent_avg = np.mean(recent_errors)
                historical_avg = np.mean(historical_errors)
                
                if recent_avg > historical_avg * 1.5:  # 50% increase
                    insight = AnalyticsInsight(
                        title="Increased Error Rate",
                        description=f"Error rate increased by {((recent_avg / historical_avg - 1) * 100):.1f}% recently",
                        severity='warning',
                        category='performance',
                        metric_name='app.errors.total',
                        value=recent_avg / historical_avg,
                        metadata={
                            'recent_average': recent_avg,
                            'historical_average': historical_avg,
                            'increase_percentage': (recent_avg / historical_avg - 1) * 100
                        },
                        recommendations=[
                            "Investigate recent changes that might cause errors",
                            "Review error logs for common patterns",
                            "Consider rollback if errors are related to recent deployment"
                        ]
                    )
                    self.insights.append(insight)
                    
        except Exception as e:
            logger.error(f"Error analyzing error patterns: {e}")
    
    def _cleanup_old_results(self):
        """Clean up old analysis results."""
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        
        # Clean up old insights
        self.insights = [i for i in self.insights if i.timestamp >= cutoff_time]
        
        # Clean up old anomaly detections
        self.anomaly_detections = [a for a in self.anomaly_detections if a.detected_at >= cutoff_time]
    
    # Public API methods
    
    def get_insights(self, category: Optional[str] = None, severity: Optional[str] = None) -> List[AnalyticsInsight]:
        """Get analytics insights with optional filtering."""
        insights = self.insights
        
        if category:
            insights = [i for i in insights if i.category == category]
        
        if severity:
            insights = [i for i in insights if i.severity == severity]
        
        return sorted(insights, key=lambda x: x.timestamp, reverse=True)
    
    def get_trend_analysis(self, metric_name: str) -> Optional[TrendAnalysis]:
        """Get trend analysis for specific metric."""
        return self.trend_analyses.get(metric_name)
    
    def get_anomalies(self, metric_name: Optional[str] = None, severity: Optional[str] = None) -> List[AnomalyDetection]:
        """Get anomaly detections with optional filtering."""
        anomalies = self.anomaly_detections
        
        if metric_name:
            anomalies = [a for a in anomalies if a.metric_name == metric_name]
        
        if severity:
            anomalies = [a for a in anomalies if a.severity == severity]
        
        return sorted(anomalies, key=lambda x: x.detected_at, reverse=True)
    
    def get_analytics_summary(self) -> Dict[str, Any]:
        """Get comprehensive analytics summary."""
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'insights': {
                'total': len(self.insights),
                'critical': len([i for i in self.insights if i.severity == 'critical']),
                'warning': len([i for i in self.insights if i.severity == 'warning']),
                'info': len([i for i in self.insights if i.severity == 'info'])
            },
            'anomalies': {
                'total': len(self.anomaly_detections),
                'high_severity': len([a for a in self.anomaly_detections if a.severity == 'high']),
                'medium_severity': len([a for a in self.anomaly_detections if a.severity == 'medium']),
                'low_severity': len([a for a in self.anomaly_detections if a.severity == 'low'])
            },
            'trends': {
                'total_analyzed': len(self.trend_analyses),
                'increasing': len([t for t in self.trend_analyses.values() if t.trend_direction == 'increasing']),
                'decreasing': len([t for t in self.trend_analyses.values() if t.trend_direction == 'decreasing']),
                'stable': len([t for t in self.trend_analyses.values() if t.trend_direction == 'stable'])
            }
        }
    
    async def export_analytics_report(self, format_type: str = 'json') -> str:
        """Export comprehensive analytics report."""
        report_data = {
            'generated_at': datetime.utcnow().isoformat(),
            'summary': self.get_analytics_summary(),
            'insights': [{
                'title': i.title,
                'description': i.description,
                'severity': i.severity,
                'category': i.category,
                'metric_name': i.metric_name,
                'value': i.value,
                'timestamp': i.timestamp.isoformat(),
                'recommendations': i.recommendations
            } for i in self.insights],
            'trends': {name: {
                'trend_direction': t.trend_direction,
                'trend_strength': t.trend_strength,
                'slope': t.slope,
                'r_squared': t.r_squared,
                'prediction_7d': t.prediction_7d,
                'prediction_30d': t.prediction_30d
            } for name, t in self.trend_analyses.items()},
            'anomalies': [{
                'metric_name': a.metric_name,
                'anomaly_score': a.anomaly_score,
                'anomaly_type': a.anomaly_type,
                'detected_at': a.detected_at.isoformat(),
                'value': a.value,
                'expected_range': a.expected_range,
                'severity': a.severity
            } for a in self.anomaly_detections]
        }
        
        if format_type == 'json':
            return json.dumps(report_data, indent=2, default=str)
        else:
            raise ValueError(f"Unsupported export format: {format_type}")
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.start_analysis()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop_analysis()