"""Database models and operations for caching and feedback storage."""

from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
import json
import sqlite3
from contextlib import contextmanager

from src.config import settings


class Database:
    """SQLite database manager for audio features and feedback."""
    
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or settings.database_path
        self._init_database()
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def _init_database(self):
        """Initialize database schema."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Audio features table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audio_features (
                    song_id TEXT PRIMARY KEY,
                    jellyfin_id TEXT UNIQUE NOT NULL,
                    title TEXT,
                    artist TEXT,
                    album TEXT,
                    duration REAL,
                    features_json TEXT NOT NULL,
                    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    file_hash TEXT
                )
            """)
            
            # User feedback table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    song_id TEXT NOT NULL,
                    feedback_type TEXT NOT NULL,
                    context_songs TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (song_id) REFERENCES audio_features(song_id)
                )
            """)
            
            # Playlist history table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS playlist_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    playlist_name TEXT NOT NULL,
                    seed_songs TEXT NOT NULL,
                    generated_songs TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    jellyfin_playlist_id TEXT
                )
            """)
            
            # Feature weights table (for learning)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS feature_weights (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    weights_json TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_feedback_song 
                ON user_feedback(song_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_feedback_timestamp 
                ON user_feedback(timestamp)
            """)
    
    def save_audio_features(
        self,
        song_id: str,
        jellyfin_id: str,
        features: Dict[str, Any],
        metadata: Optional[Dict[str, str]] = None
    ):
        """Save extracted audio features for a song."""
        metadata = metadata or {}
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO audio_features 
                (song_id, jellyfin_id, title, artist, album, duration, features_json, file_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                song_id,
                jellyfin_id,
                metadata.get('title'),
                metadata.get('artist'),
                metadata.get('album'),
                metadata.get('duration'),
                json.dumps(features),
                metadata.get('file_hash')
            ))
    
    def get_audio_features(self, song_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached audio features for a song."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT features_json FROM audio_features WHERE song_id = ?
            """, (song_id,))
            row = cursor.fetchone()
            
            if row:
                return json.loads(row['features_json'])
            return None
    
    def get_all_features(self) -> List[Dict[str, Any]]:
        """Get all cached audio features."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT song_id, jellyfin_id, title, artist, album, 
                       duration, features_json 
                FROM audio_features
            """)
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    'song_id': row['song_id'],
                    'jellyfin_id': row['jellyfin_id'],
                    'title': row['title'],
                    'artist': row['artist'],
                    'album': row['album'],
                    'duration': row['duration'],
                    'features': json.loads(row['features_json'])
                })
            return results
    
    def has_features(self, song_id: str) -> bool:
        """Check if features exist for a song."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 1 FROM audio_features WHERE song_id = ? LIMIT 1
            """, (song_id,))
            return cursor.fetchone() is not None
    
    def save_feedback(
        self,
        song_id: str,
        feedback_type: str,
        context_songs: Optional[List[str]] = None
    ):
        """Save user feedback for a song."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO user_feedback (song_id, feedback_type, context_songs)
                VALUES (?, ?, ?)
            """, (
                song_id,
                feedback_type,
                json.dumps(context_songs) if context_songs else None
            ))
    
    def get_feedback_stats(self, song_id: str) -> Dict[str, int]:
        """Get feedback statistics for a song."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT feedback_type, COUNT(*) as count
                FROM user_feedback
                WHERE song_id = ?
                GROUP BY feedback_type
            """, (song_id,))
            
            stats = {}
            for row in cursor.fetchall():
                stats[row['feedback_type']] = row['count']
            return stats
    
    def save_playlist(
        self,
        playlist_name: str,
        seed_songs: List[str],
        generated_songs: List[str],
        jellyfin_playlist_id: Optional[str] = None
    ):
        """Save playlist generation history."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO playlist_history 
                (playlist_name, seed_songs, generated_songs, jellyfin_playlist_id)
                VALUES (?, ?, ?, ?)
            """, (
                playlist_name,
                json.dumps(seed_songs),
                json.dumps(generated_songs),
                jellyfin_playlist_id
            ))
    
    def get_feature_weights(self) -> Optional[Dict[str, float]]:
        """Get current feature weights."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT weights_json FROM feature_weights WHERE id = 1
            """)
            row = cursor.fetchone()
            
            if row:
                return json.loads(row['weights_json'])
            return None
    
    def save_feature_weights(self, weights: Dict[str, float]):
        """Save updated feature weights."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO feature_weights (id, weights_json, updated_at)
                VALUES (1, ?, CURRENT_TIMESTAMP)
            """, (json.dumps(weights),))
    
    def clear_cache(self):
        """Clear all cached audio features."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM audio_features")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) as count FROM audio_features")
            features_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM user_feedback")
            feedback_count = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM playlist_history")
            playlist_count = cursor.fetchone()['count']
            
            return {
                'cached_songs': features_count,
                'feedback_entries': feedback_count,
                'playlists_generated': playlist_count
            }
