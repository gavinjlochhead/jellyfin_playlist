"""Standard playlist definitions and generators."""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import random

from src.similarity_engine import SimilarityEngine
from src.database import Database


class StandardPlaylistGenerator:
    """Generate standard predefined playlists."""
    
    def __init__(self, engine: SimilarityEngine, db: Database, jellyfin_client):
        self.engine = engine
        self.db = db
        self.jellyfin = jellyfin_client
    
    def generate_gentle_classical_work(self, length: int = 50) -> List[str]:
        """
        Generate a playlist of gentle classical music suitable for work.
        
        Focuses on:
        - Lower tempo (60-100 BPM)
        - Lower energy
        - Classical genre
        """
        all_songs = self.engine.get_all_song_ids()
        
        candidates = []
        for song_id in all_songs:
            features = self.engine.get_song_features(song_id)
            metadata = self.engine.get_song_metadata(song_id)
            
            if not features or not metadata:
                continue
            
            # Check for classical indicators in metadata
            artist = metadata.get('artist', '').lower()
            title = metadata.get('title', '').lower()
            album = metadata.get('album', '').lower()
            
            is_classical = any(term in artist + title + album for term in [
                'classical', 'symphony', 'concerto', 'sonata', 'bach', 'mozart',
                'beethoven', 'chopin', 'debussy', 'vivaldi', 'handel', 'brahms'
            ])
            
            # Check tempo and energy
            tempo = features.get('tempo', 120)
            energy = features.get('energy', 0.5)
            
            if is_classical and 60 <= tempo <= 100 and energy < 0.6:
                candidates.append((song_id, energy))
        
        # Sort by energy (prefer lower energy)
        candidates.sort(key=lambda x: x[1])
        
        # Take top candidates
        selected = [song_id for song_id, _ in candidates[:length]]
        
        # If not enough classical songs, fill with low-energy songs
        if len(selected) < length:
            low_energy_songs = []
            for song_id in all_songs:
                if song_id not in selected:
                    features = self.engine.get_song_features(song_id)
                    if features:
                        energy = features.get('energy', 0.5)
                        if energy < 0.5:
                            low_energy_songs.append((song_id, energy))
            
            low_energy_songs.sort(key=lambda x: x[1])
            additional = [song_id for song_id, _ in low_energy_songs[:length - len(selected)]]
            selected.extend(additional)
        
        return selected[:length]
    
    def generate_gym_mix(self, length: int = 50) -> List[str]:
        """
        Generate a high-energy workout playlist.
        
        Focuses on:
        - High tempo (120-180 BPM)
        - High energy
        - Strong beat
        """
        all_songs = self.engine.get_all_song_ids()
        
        candidates = []
        for song_id in all_songs:
            features = self.engine.get_song_features(song_id)
            
            if not features:
                continue
            
            tempo = features.get('tempo', 120)
            energy = features.get('energy', 0.5)
            
            # High energy and tempo
            if tempo >= 120 and energy >= 0.7:
                # Score based on tempo and energy
                score = (tempo / 180) * 0.5 + energy * 0.5
                candidates.append((song_id, score))
        
        # Sort by score (highest first)
        candidates.sort(key=lambda x: x[1], reverse=True)
        
        selected = [song_id for song_id, _ in candidates[:length]]
        
        return selected[:length]
    
    def generate_early_morning(self, length: int = 50) -> List[str]:
        """
        Generate a gentle morning playlist.
        
        Focuses on:
        - Moderate tempo (80-110 BPM)
        - Moderate energy (not too intense)
        - Uplifting but calm
        """
        all_songs = self.engine.get_all_song_ids()
        
        candidates = []
        for song_id in all_songs:
            features = self.engine.get_song_features(song_id)
            
            if not features:
                continue
            
            tempo = features.get('tempo', 120)
            energy = features.get('energy', 0.5)
            valence = features.get('valence', 0.5)  # If available
            
            # Moderate tempo and energy, prefer positive valence
            if 80 <= tempo <= 110 and 0.4 <= energy <= 0.7:
                score = (1 - abs(tempo - 95) / 30) * 0.4 + (1 - abs(energy - 0.55) / 0.3) * 0.6
                candidates.append((song_id, score))
        
        candidates.sort(key=lambda x: x[1], reverse=True)
        selected = [song_id for song_id, _ in candidates[:length]]
        
        return selected[:length]
    
    def generate_sunday_mornings(self, length: int = 50) -> List[str]:
        """
        Generate a relaxed Sunday morning playlist.
        
        Focuses on:
        - Slow to moderate tempo (70-100 BPM)
        - Low to moderate energy
        - Relaxing, mellow vibes
        """
        all_songs = self.engine.get_all_song_ids()
        
        candidates = []
        for song_id in all_songs:
            features = self.engine.get_song_features(song_id)
            metadata = self.engine.get_song_metadata(song_id)
            
            if not features:
                continue
            
            tempo = features.get('tempo', 120)
            energy = features.get('energy', 0.5)
            
            # Check for acoustic/mellow indicators
            is_mellow = False
            if metadata:
                text = (metadata.get('artist', '') + metadata.get('title', '') + 
                       metadata.get('album', '')).lower()
                is_mellow = any(term in text for term in [
                    'acoustic', 'unplugged', 'mellow', 'chill', 'lounge', 'jazz'
                ])
            
            # Slow tempo, low energy
            if 70 <= tempo <= 100 and energy <= 0.6:
                score = (1 - abs(tempo - 85) / 30) * 0.5 + (1 - energy) * 0.5
                if is_mellow:
                    score *= 1.2
                candidates.append((song_id, score))
        
        candidates.sort(key=lambda x: x[1], reverse=True)
        selected = [song_id for song_id, _ in candidates[:length]]
        
        return selected[:length]
    
    def generate_sing_along(self, length: int = 50) -> List[str]:
        """
        Generate a sing-along playlist.
        
        Focuses on:
        - Popular, well-known songs
        - Clear vocals
        - Moderate to high energy
        - Songs with high play counts
        """
        all_songs = self.engine.get_all_song_ids()
        
        # Get play history to identify popular songs
        play_counts = self._get_play_counts()
        
        candidates = []
        for song_id in all_songs:
            features = self.engine.get_song_features(song_id)
            
            if not features:
                continue
            
            energy = features.get('energy', 0.5)
            play_count = play_counts.get(song_id, 0)
            
            # Prefer higher energy and more played songs
            if energy >= 0.5:
                score = energy * 0.4 + min(play_count / 10, 1.0) * 0.6
                candidates.append((song_id, score))
        
        candidates.sort(key=lambda x: x[1], reverse=True)
        selected = [song_id for song_id, _ in candidates[:length]]
        
        return selected[:length]
    
    def generate_rediscover(self, length: int = 50, days_threshold: int = 90) -> List[str]:
        """
        Generate a 'rediscover' playlist of songs not played recently but similar to recent favorites.
        
        Args:
            length: Number of songs in playlist
            days_threshold: Consider songs not played in this many days
            
        Returns:
            List of song IDs
        """
        # Get recently played songs (last 30 days)
        recent_plays = self._get_recent_plays(days=30)
        
        # Get songs not played in threshold period
        old_plays = self._get_songs_not_played_since(days=days_threshold)
        
        if not recent_plays or not old_plays:
            # Fallback: return random old songs
            return random.sample(old_plays, min(length, len(old_plays))) if old_plays else []
        
        # Find songs similar to recent favorites
        # Get most played songs from recent history
        play_counts = {}
        for song_id in recent_plays:
            play_counts[song_id] = play_counts.get(song_id, 0) + 1
        
        # Get top played songs as seeds
        top_recent = sorted(play_counts.items(), key=lambda x: x[1], reverse=True)
        seed_songs = [song_id for song_id, _ in top_recent[:5]]
        
        # Find similar songs from old plays
        candidates = []
        for old_song_id in old_plays:
            if old_song_id in seed_songs:
                continue
            
            # Calculate average similarity to seed songs
            similarities = []
            for seed_id in seed_songs:
                similar = self.engine.find_similar_songs(seed_id, n=100, exclude_ids=[])
                for song_id, score in similar:
                    if song_id == old_song_id:
                        similarities.append(score)
                        break
            
            if similarities:
                avg_similarity = sum(similarities) / len(similarities)
                candidates.append((old_song_id, avg_similarity))
        
        # Sort by similarity
        candidates.sort(key=lambda x: x[1], reverse=True)
        selected = [song_id for song_id, _ in candidates[:length]]
        
        return selected[:length]
    
    def _get_play_counts(self) -> Dict[str, int]:
        """Get play counts for all songs from listening history."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT song_id, COUNT(*) as play_count
                FROM listening_history
                GROUP BY song_id
            """)
            
            play_counts = {}
            for row in cursor.fetchall():
                play_counts[row['song_id']] = row['play_count']
            
            return play_counts
    
    def _get_recent_plays(self, days: int = 30) -> List[str]:
        """Get songs played in the last N days."""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT song_id
                FROM listening_history
                WHERE played_at >= ?
            """, (cutoff_date,))
            
            return [row['song_id'] for row in cursor.fetchall()]
    
    def _get_songs_not_played_since(self, days: int = 90) -> List[str]:
        """Get songs not played in the last N days."""
        cutoff_date = datetime.now() - timedelta(days=days)
        all_songs = set(self.engine.get_all_song_ids())
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT song_id
                FROM listening_history
                WHERE played_at >= ?
            """, (cutoff_date,))
            
            recent_songs = set(row['song_id'] for row in cursor.fetchall())
        
        # Return songs not in recent plays
        old_songs = list(all_songs - recent_songs)
        return old_songs
    
    def get_all_standard_playlists(self) -> Dict[str, callable]:
        """Get all standard playlist generators."""
        return {
            'gentle_classical_work': self.generate_gentle_classical_work,
            'gym_mix': self.generate_gym_mix,
            'early_morning': self.generate_early_morning,
            'sunday_mornings': self.generate_sunday_mornings,
            'sing_along': self.generate_sing_along,
            'rediscover': self.generate_rediscover
        }
