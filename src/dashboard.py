"""Dashboard data aggregation and formatting."""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from src.listening_history import ListeningHistoryTracker
from src.database import Database


class DashboardData:
    """Aggregate and format data for dashboard display."""
    
    def __init__(self, history_tracker: ListeningHistoryTracker, db: Database, film_service=None):
        self.history = history_tracker
        self.db = db
        self.film_service = film_service
    
    def get_overview_stats(self) -> Dict[str, Any]:
        """Get overview statistics for dashboard."""
        # All-time stats
        all_time_stats = self.history.get_listening_stats(days=None)
        
        # Recent stats (last 30 days)
        recent_stats = self.history.get_listening_stats(days=30)
        
        # Week stats
        week_stats = self.history.get_listening_stats(days=7)
        
        # Database stats
        db_stats = self.db.get_stats()
        
        return {
            'all_time': all_time_stats,
            'last_30_days': recent_stats,
            'last_7_days': week_stats,
            'library': {
                'cached_songs': db_stats['cached_songs'],
                'playlists_generated': db_stats['playlists_generated']
            }
        }
    
    def get_top_content(
        self,
        days: Optional[int] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Get top songs and artists."""
        top_songs = self.history.get_most_played_songs(days=days, limit=limit)
        top_artists = self.history.get_most_played_artists(days=days, limit=limit)
        
        return {
            'songs': top_songs,
            'artists': top_artists
        }
    
    def get_recent_activity(
        self,
        days: int = 7,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get recent listening activity."""
        return self.history.get_recent_plays(days=days, limit=limit)
    
    def get_listening_trends(
        self,
        days: int = 30
    ) -> Dict[str, Any]:
        """Get listening trends over time."""
        trends = self.history.get_listening_trends(days=days)
        
        # Calculate additional metrics
        daily_plays = trends['daily_plays']
        
        if daily_plays:
            play_counts = [day['count'] for day in daily_plays]
            avg_daily = sum(play_counts) / len(play_counts)
            max_daily = max(play_counts)
            min_daily = min(play_counts)
            
            trends['metrics'] = {
                'avg_daily_plays': round(avg_daily, 2),
                'max_daily_plays': max_daily,
                'min_daily_plays': min_daily,
                'total_days': len(daily_plays)
            }
        
        return trends
    
    def get_time_distribution(
        self,
        days: int = 30
    ) -> Dict[str, Any]:
        """Get distribution of listening by time of day."""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get plays by hour of day
            cursor.execute("""
                SELECT 
                    CAST(strftime('%H', played_at) AS INTEGER) as hour,
                    COUNT(*) as play_count
                FROM listening_history
                WHERE played_at >= ?
                GROUP BY hour
                ORDER BY hour
            """, (cutoff_date,))
            
            hourly_distribution = []
            for row in cursor.fetchall():
                hourly_distribution.append({
                    'hour': row['hour'],
                    'count': row['play_count']
                })
            
            # Get plays by day of week
            cursor.execute("""
                SELECT 
                    CAST(strftime('%w', played_at) AS INTEGER) as day_of_week,
                    COUNT(*) as play_count
                FROM listening_history
                WHERE played_at >= ?
                GROUP BY day_of_week
                ORDER BY day_of_week
            """, (cutoff_date,))
            
            day_names = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
            weekly_distribution = []
            for row in cursor.fetchall():
                weekly_distribution.append({
                    'day': day_names[row['day_of_week']],
                    'day_number': row['day_of_week'],
                    'count': row['play_count']
                })
        
        return {
            'hourly': hourly_distribution,
            'weekly': weekly_distribution,
            'period_days': days
        }
    
    def get_playlist_stats(self) -> Dict[str, Any]:
        """Get statistics about generated playlists."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Total playlists
            cursor.execute("SELECT COUNT(*) as count FROM playlist_history")
            total_playlists = cursor.fetchone()['count']
            
            # Recent playlists
            cursor.execute("""
                SELECT 
                    playlist_name,
                    created_at,
                    jellyfin_playlist_id
                FROM playlist_history
                ORDER BY created_at DESC
                LIMIT 10
            """)
            
            recent_playlists = []
            for row in cursor.fetchall():
                recent_playlists.append({
                    'name': row['playlist_name'],
                    'created_at': row['created_at'],
                    'jellyfin_id': row['jellyfin_playlist_id']
                })
        
        return {
            'total_playlists': total_playlists,
            'recent_playlists': recent_playlists
        }
    
    def get_film_recommendations(self) -> Dict[str, Any]:
        """Get film recommendations by genre."""
        if not self.film_service:
            return {
                'error': 'Film recommendation service not available',
                'recommendations': {},
                'stats': {}
            }
        
        try:
            # Get recommendations for all configured genres
            recommendations = self.film_service.get_all_genre_recommendations(
                limit_per_genre=20
            )
            
            # Get summary stats
            stats = self.film_service.get_summary_stats()
            
            return {
                'recommendations': recommendations,
                'stats': stats,
                'generated_at': datetime.now().isoformat()
            }
        except Exception as e:
            return {
                'error': str(e),
                'recommendations': {},
                'stats': {}
            }
    
    def get_complete_dashboard_data(self) -> Dict[str, Any]:
        """Get all dashboard data in one call."""
        dashboard_data = {
            'overview': self.get_overview_stats(),
            'top_content_all_time': self.get_top_content(days=None, limit=10),
            'top_content_30_days': self.get_top_content(days=30, limit=10),
            'recent_activity': self.get_recent_activity(days=7, limit=20),
            'trends': self.get_listening_trends(days=30),
            'time_distribution': self.get_time_distribution(days=30),
            'playlists': self.get_playlist_stats(),
            'generated_at': datetime.now().isoformat()
        }
        
        # Add film recommendations if available
        if self.film_service:
            dashboard_data['film_recommendations'] = self.get_film_recommendations()
        
        return dashboard_data
