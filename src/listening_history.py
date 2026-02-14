"""Listening history tracking and statistics."""

from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import Counter

from src.database import Database


class ListeningHistoryTracker:
    """Track and analyze listening history."""
    
    def __init__(self, db: Database):
        self.db = db
        self._ensure_schema()
    
    def _ensure_schema(self):
        """Ensure listening history table exists."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Listening history table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS listening_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    song_id TEXT NOT NULL,
                    played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    play_duration INTEGER,
                    completed BOOLEAN DEFAULT 1,
                    source TEXT,
                    FOREIGN KEY (song_id) REFERENCES audio_features(song_id)
                )
            """)
            
            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_listening_song 
                ON listening_history(song_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_listening_timestamp 
                ON listening_history(played_at)
            """)
    
    def record_play(
        self,
        song_id: str,
        play_duration: Optional[int] = None,
        completed: bool = True,
        source: str = 'manual'
    ):
        """
        Record a song play.
        
        Args:
            song_id: ID of the song played
            play_duration: Duration played in seconds
            completed: Whether the song was played to completion
            source: Source of the play (manual, playlist, radio, etc.)
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO listening_history 
                (song_id, play_duration, completed, source)
                VALUES (?, ?, ?, ?)
            """, (song_id, play_duration, completed, source))
    
    def get_recent_plays(
        self,
        days: int = 30,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get recent plays.
        
        Args:
            days: Number of days to look back
            limit: Maximum number of results
            
        Returns:
            List of play records with song metadata
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            query = """
                SELECT 
                    lh.id,
                    lh.song_id,
                    lh.played_at,
                    lh.play_duration,
                    lh.completed,
                    lh.source,
                    af.title,
                    af.artist,
                    af.album
                FROM listening_history lh
                LEFT JOIN audio_features af ON lh.song_id = af.song_id
                WHERE lh.played_at >= ?
                ORDER BY lh.played_at DESC
            """
            
            if limit:
                query += f" LIMIT {limit}"
            
            cursor.execute(query, (cutoff_date,))
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    'id': row['id'],
                    'song_id': row['song_id'],
                    'played_at': row['played_at'],
                    'play_duration': row['play_duration'],
                    'completed': row['completed'],
                    'source': row['source'],
                    'title': row['title'],
                    'artist': row['artist'],
                    'album': row['album']
                })
            
            return results
    
    def get_most_played_songs(
        self,
        days: Optional[int] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get most played songs.
        
        Args:
            days: Number of days to look back (None for all time)
            limit: Maximum number of results
            
        Returns:
            List of songs with play counts
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            query = """
                SELECT 
                    lh.song_id,
                    COUNT(*) as play_count,
                    af.title,
                    af.artist,
                    af.album,
                    MAX(lh.played_at) as last_played
                FROM listening_history lh
                LEFT JOIN audio_features af ON lh.song_id = af.song_id
            """
            
            params = []
            if days:
                cutoff_date = datetime.now() - timedelta(days=days)
                query += " WHERE lh.played_at >= ?"
                params.append(cutoff_date)
            
            query += """
                GROUP BY lh.song_id
                ORDER BY play_count DESC
                LIMIT ?
            """
            params.append(limit)
            
            cursor.execute(query, params)
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    'song_id': row['song_id'],
                    'play_count': row['play_count'],
                    'title': row['title'],
                    'artist': row['artist'],
                    'album': row['album'],
                    'last_played': row['last_played']
                })
            
            return results
    
    def get_most_played_artists(
        self,
        days: Optional[int] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get most played artists.
        
        Args:
            days: Number of days to look back (None for all time)
            limit: Maximum number of results
            
        Returns:
            List of artists with play counts
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            query = """
                SELECT 
                    af.artist,
                    COUNT(*) as play_count,
                    COUNT(DISTINCT lh.song_id) as unique_songs
                FROM listening_history lh
                LEFT JOIN audio_features af ON lh.song_id = af.song_id
            """
            
            params = []
            if days:
                cutoff_date = datetime.now() - timedelta(days=days)
                query += " WHERE lh.played_at >= ?"
                params.append(cutoff_date)
            
            query += """
                GROUP BY af.artist
                ORDER BY play_count DESC
                LIMIT ?
            """
            params.append(limit)
            
            cursor.execute(query, params)
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    'artist': row['artist'],
                    'play_count': row['play_count'],
                    'unique_songs': row['unique_songs']
                })
            
            return results
    
    def get_listening_stats(self, days: Optional[int] = None) -> Dict[str, Any]:
        """
        Get comprehensive listening statistics.
        
        Args:
            days: Number of days to look back (None for all time)
            
        Returns:
            Dictionary of statistics
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            params = []
            where_clause = ""
            if days:
                cutoff_date = datetime.now() - timedelta(days=days)
                where_clause = " WHERE played_at >= ?"
                params.append(cutoff_date)
            
            # Total plays
            cursor.execute(f"SELECT COUNT(*) as count FROM listening_history{where_clause}", params)
            total_plays = cursor.fetchone()['count']
            
            # Unique songs
            cursor.execute(f"SELECT COUNT(DISTINCT song_id) as count FROM listening_history{where_clause}", params)
            unique_songs = cursor.fetchone()['count']
            
            # Total listening time
            cursor.execute(f"SELECT SUM(play_duration) as total FROM listening_history{where_clause}", params)
            total_duration = cursor.fetchone()['total'] or 0
            
            # Average plays per day
            if days:
                avg_plays_per_day = total_plays / days
            else:
                cursor.execute("SELECT MIN(played_at) as first_play FROM listening_history")
                first_play = cursor.fetchone()['first_play']
                if first_play:
                    first_date = datetime.fromisoformat(first_play)
                    days_active = (datetime.now() - first_date).days + 1
                    avg_plays_per_day = total_plays / days_active if days_active > 0 else 0
                else:
                    avg_plays_per_day = 0
            
            return {
                'total_plays': total_plays,
                'unique_songs': unique_songs,
                'total_duration_seconds': total_duration,
                'total_duration_hours': total_duration / 3600 if total_duration else 0,
                'avg_plays_per_day': round(avg_plays_per_day, 2),
                'period_days': days or 'all_time'
            }
    
    def get_listening_trends(self, days: int = 30) -> Dict[str, Any]:
        """
        Get listening trends over time.
        
        Args:
            days: Number of days to analyze
            
        Returns:
            Dictionary with trend data
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Plays per day
            cursor.execute("""
                SELECT 
                    DATE(played_at) as play_date,
                    COUNT(*) as play_count
                FROM listening_history
                WHERE played_at >= ?
                GROUP BY DATE(played_at)
                ORDER BY play_date
            """, (cutoff_date,))
            
            daily_plays = []
            for row in cursor.fetchall():
                daily_plays.append({
                    'date': row['play_date'],
                    'count': row['play_count']
                })
            
            return {
                'daily_plays': daily_plays,
                'period_days': days
            }
    
    def get_genre_distribution(self, days: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get distribution of genres listened to.
        
        Note: This is a placeholder - genre detection would need to be implemented
        based on metadata or external APIs.
        
        Args:
            days: Number of days to look back (None for all time)
            
        Returns:
            List of genres with play counts
        """
        # This would require genre information in the database
        # For now, return empty list
        return []
    
    def clear_history(self, days: Optional[int] = None):
        """
        Clear listening history.
        
        Args:
            days: If specified, only clear history older than this many days
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            if days:
                cutoff_date = datetime.now() - timedelta(days=days)
                cursor.execute("DELETE FROM listening_history WHERE played_at < ?", (cutoff_date,))
            else:
                cursor.execute("DELETE FROM listening_history")
