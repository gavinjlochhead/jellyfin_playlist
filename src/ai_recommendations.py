"""AI-powered music recommendations using Claude or OpenAI."""

import json
from typing import List, Dict, Any, Optional
import requests

from src.config import settings
from src.database import Database
from src.listening_history import ListeningHistoryTracker


class AIRecommendationService:
    """Generate music recommendations using AI APIs."""
    
    def __init__(
        self,
        db: Database,
        history_tracker: ListeningHistoryTracker,
        api_provider: str = 'claude',
        api_key: Optional[str] = None
    ):
        self.db = db
        self.history = history_tracker
        self.api_provider = api_provider.lower()
        self.api_key = api_key or self._get_api_key()
        
        if not self.api_key:
            raise ValueError(f"API key required for {api_provider}")
    
    def _get_api_key(self) -> Optional[str]:
        """Get API key from settings."""
        if self.api_provider == 'claude':
            return getattr(settings, 'claude_api_key', None)
        elif self.api_provider == 'openai':
            return getattr(settings, 'openai_api_key', None)
        return None
    
    def get_recommendations(
        self,
        limit: int = 10,
        context_days: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Get AI-powered music recommendations based on listening history.
        
        Args:
            limit: Number of recommendations to generate
            context_days: Days of listening history to consider
            
        Returns:
            List of recommended songs with metadata
        """
        # Get listening history context
        recent_plays = self.history.get_recent_plays(days=context_days, limit=100)
        most_played = self.history.get_most_played_songs(days=context_days, limit=20)
        most_played_artists = self.history.get_most_played_artists(days=context_days, limit=10)
        
        # Build context for AI
        context = self._build_context(recent_plays, most_played, most_played_artists)
        
        # Get recommendations from AI
        if self.api_provider == 'claude':
            recommendations = self._get_claude_recommendations(context, limit)
        elif self.api_provider == 'openai':
            recommendations = self._get_openai_recommendations(context, limit)
        else:
            raise ValueError(f"Unsupported API provider: {self.api_provider}")
        
        return recommendations
    
    def _build_context(
        self,
        recent_plays: List[Dict[str, Any]],
        most_played: List[Dict[str, Any]],
        most_played_artists: List[Dict[str, Any]]
    ) -> str:
        """Build context string for AI prompt."""
        context_parts = []
        
        # Most played songs
        if most_played:
            context_parts.append("Most played songs:")
            for i, song in enumerate(most_played[:10], 1):
                context_parts.append(
                    f"{i}. {song['title']} by {song['artist']} "
                    f"(played {song['play_count']} times)"
                )
        
        # Most played artists
        if most_played_artists:
            context_parts.append("\nMost played artists:")
            for i, artist in enumerate(most_played_artists[:10], 1):
                context_parts.append(
                    f"{i}. {artist['artist']} "
                    f"({artist['play_count']} plays, {artist['unique_songs']} songs)"
                )
        
        # Recent listening patterns
        if recent_plays:
            context_parts.append("\nRecent listening activity:")
            recent_artists = set()
            for play in recent_plays[:20]:
                if play['artist']:
                    recent_artists.add(play['artist'])
            context_parts.append(f"Recently listened to: {', '.join(list(recent_artists)[:10])}")
        
        return "\n".join(context_parts)
    
    def _get_claude_recommendations(
        self,
        context: str,
        limit: int
    ) -> List[Dict[str, Any]]:
        """Get recommendations from Claude API."""
        prompt = f"""Based on the following music listening history, recommend {limit} songs that the user might enjoy but doesn't have in their library yet. Focus on similar artists, genres, and styles.

{context}

Please provide recommendations in the following JSON format:
[
  {{
    "title": "Song Title",
    "artist": "Artist Name",
    "album": "Album Name (if known)",
    "reason": "Brief explanation of why this is recommended"
  }}
]

Only return the JSON array, no additional text."""

        headers = {
            'Content-Type': 'application/json',
            'x-api-key': self.api_key,
            'anthropic-version': '2023-06-01'
        }
        
        data = {
            'model': 'claude-3-5-sonnet-20241022',
            'max_tokens': 2048,
            'messages': [
                {
                    'role': 'user',
                    'content': prompt
                }
            ]
        }
        
        try:
            response = requests.post(
                'https://api.anthropic.com/v1/messages',
                headers=headers,
                json=data,
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()
            content = result['content'][0]['text']
            
            # Parse JSON from response
            recommendations = json.loads(content)
            return recommendations
            
        except Exception as e:
            print(f"Error getting Claude recommendations: {e}")
            return []
    
    def _get_openai_recommendations(
        self,
        context: str,
        limit: int
    ) -> List[Dict[str, Any]]:
        """Get recommendations from OpenAI API."""
        prompt = f"""Based on the following music listening history, recommend {limit} songs that the user might enjoy but doesn't have in their library yet. Focus on similar artists, genres, and styles.

{context}

Please provide recommendations in the following JSON format:
[
  {{
    "title": "Song Title",
    "artist": "Artist Name",
    "album": "Album Name (if known)",
    "reason": "Brief explanation of why this is recommended"
  }}
]

Only return the JSON array, no additional text."""

        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.api_key}'
        }
        
        data = {
            'model': 'gpt-4-turbo-preview',
            'messages': [
                {
                    'role': 'system',
                    'content': 'You are a music recommendation expert. Provide recommendations in valid JSON format only.'
                },
                {
                    'role': 'user',
                    'content': prompt
                }
            ],
            'temperature': 0.7,
            'max_tokens': 2048
        }
        
        try:
            response = requests.post(
                'https://api.openai.com/v1/chat/completions',
                headers=headers,
                json=data,
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()
            content = result['choices'][0]['message']['content']
            
            # Parse JSON from response
            recommendations = json.loads(content)
            return recommendations
            
        except Exception as e:
            print(f"Error getting OpenAI recommendations: {e}")
            return []
    
    def save_recommendation(
        self,
        recommendation: Dict[str, Any],
        status: str = 'pending'
    ):
        """
        Save a recommendation to the database.
        
        Args:
            recommendation: Recommendation data
            status: Status (pending, accepted, rejected)
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Ensure table exists
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ai_recommendations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    album TEXT,
                    reason TEXT,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            cursor.execute("""
                INSERT INTO ai_recommendations 
                (title, artist, album, reason, status)
                VALUES (?, ?, ?, ?, ?)
            """, (
                recommendation.get('title'),
                recommendation.get('artist'),
                recommendation.get('album'),
                recommendation.get('reason'),
                status
            ))
    
    def get_saved_recommendations(
        self,
        status: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get saved recommendations from database.
        
        Args:
            status: Filter by status (pending, accepted, rejected)
            limit: Maximum number of results
            
        Returns:
            List of recommendations
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            query = "SELECT * FROM ai_recommendations"
            params = []
            
            if status:
                query += " WHERE status = ?"
                params.append(status)
            
            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    'id': row['id'],
                    'title': row['title'],
                    'artist': row['artist'],
                    'album': row['album'],
                    'reason': row['reason'],
                    'status': row['status'],
                    'created_at': row['created_at'],
                    'updated_at': row['updated_at']
                })
            
            return results
    
    def update_recommendation_status(
        self,
        recommendation_id: int,
        status: str
    ):
        """
        Update recommendation status.
        
        Args:
            recommendation_id: ID of the recommendation
            status: New status (pending, accepted, rejected)
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE ai_recommendations 
                SET status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (status, recommendation_id))
