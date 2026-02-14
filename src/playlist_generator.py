"""Playlist generation using similarity-based recommendations."""

from typing import List, Dict, Any, Optional
import random

from src.similarity_engine import SimilarityEngine
from src.config import settings


class PlaylistGenerator:
    """Generate playlists based on seed songs and audio similarity."""
    
    def __init__(self, similarity_engine: SimilarityEngine):
        self.engine = similarity_engine
    
    def generate_playlist(
        self,
        seed_song_ids: List[str],
        length: Optional[int] = None,
        strategy: str = 'balanced',
        diversity_factor: Optional[float] = None
    ) -> List[str]:
        """
        Generate a playlist from seed songs.
        
        Args:
            seed_song_ids: List of seed song IDs to base playlist on
            length: Desired playlist length (including seeds)
            strategy: Generation strategy:
                - 'similar': Pure similarity-based
                - 'balanced': Balance similarity and diversity
                - 'exploratory': More diverse recommendations
                - 'gradual': Smooth transitions between songs
            diversity_factor: Override default diversity factor
            
        Returns:
            List of song IDs in playlist order
        """
        length = length or settings.default_playlist_length
        diversity_factor = diversity_factor or settings.diversity_factor
        
        # Validate seed songs
        for song_id in seed_song_ids:
            if not self.engine.has_song(song_id):
                raise ValueError(f"Seed song {song_id} not found in similarity engine")
        
        if strategy == 'similar':
            return self._generate_similar(seed_song_ids, length)
        elif strategy == 'balanced':
            return self._generate_balanced(seed_song_ids, length, diversity_factor)
        elif strategy == 'exploratory':
            return self._generate_exploratory(seed_song_ids, length)
        elif strategy == 'gradual':
            return self._generate_gradual(seed_song_ids, length)
        else:
            raise ValueError(f"Unknown strategy: {strategy}")
    
    def _generate_similar(
        self,
        seed_song_ids: List[str],
        length: int
    ) -> List[str]:
        """
        Generate playlist using pure similarity.
        
        Returns songs most similar to the seed songs.
        """
        playlist = list(seed_song_ids)
        remaining = length - len(playlist)
        
        if remaining <= 0:
            return playlist[:length]
        
        # Find similar songs
        similar = self.engine.find_similar_to_multiple(
            seed_song_ids,
            n=remaining,
            exclude_ids=playlist,
            aggregation='mean'
        )
        
        # Add to playlist
        for song_id, _ in similar:
            playlist.append(song_id)
        
        return playlist[:length]
    
    def _generate_balanced(
        self,
        seed_song_ids: List[str],
        length: int,
        diversity_factor: float
    ) -> List[str]:
        """
        Generate playlist balancing similarity and diversity.
        
        Uses diversity factor to avoid too many similar consecutive songs.
        """
        playlist = list(seed_song_ids)
        remaining = length - len(playlist)
        
        if remaining <= 0:
            return playlist[:length]
        
        # Get more candidates than needed
        candidates = self.engine.find_similar_to_multiple(
            seed_song_ids,
            n=remaining * 3,  # Get 3x candidates for diversity selection
            exclude_ids=playlist,
            aggregation='mean'
        )
        
        # Apply diversity selection
        selected = self.engine.get_diverse_selection(
            candidates,
            n=remaining,
            diversity_factor=diversity_factor
        )
        
        # Add to playlist
        for song_id, _ in selected:
            playlist.append(song_id)
        
        return playlist[:length]
    
    def _generate_exploratory(
        self,
        seed_song_ids: List[str],
        length: int
    ) -> List[str]:
        """
        Generate playlist with more exploration/variety.
        
        Uses higher diversity factor and includes some random selections.
        """
        playlist = list(seed_song_ids)
        remaining = length - len(playlist)
        
        if remaining <= 0:
            return playlist[:length]
        
        # Use high diversity factor
        diversity_factor = 0.6
        
        # Get candidates
        candidates = self.engine.find_similar_to_multiple(
            seed_song_ids,
            n=remaining * 4,
            exclude_ids=playlist,
            aggregation='mean'
        )
        
        # Apply diversity selection
        selected = self.engine.get_diverse_selection(
            candidates,
            n=remaining,
            diversity_factor=diversity_factor
        )
        
        # Add to playlist
        for song_id, _ in selected:
            playlist.append(song_id)
        
        return playlist[:length]
    
    def _generate_gradual(
        self,
        seed_song_ids: List[str],
        length: int
    ) -> List[str]:
        """
        Generate playlist with gradual transitions.
        
        Each song is similar to the previous one, creating smooth transitions.
        """
        playlist = list(seed_song_ids)
        remaining = length - len(playlist)
        
        if remaining <= 0:
            return playlist[:length]
        
        # Start from a random seed song
        current_song = random.choice(seed_song_ids)
        
        # Build playlist iteratively
        for _ in range(remaining):
            # Find songs similar to current song
            similar = self.engine.find_similar_songs(
                current_song,
                n=10,  # Get top 10 candidates
                exclude_ids=playlist
            )
            
            if not similar:
                break
            
            # Pick from top candidates with some randomness
            # Weight towards more similar songs
            weights = [score ** 2 for _, score in similar]
            total_weight = sum(weights)
            
            if total_weight > 0:
                weights = [w / total_weight for w in weights]
                next_song = random.choices(
                    [song_id for song_id, _ in similar],
                    weights=weights,
                    k=1
                )[0]
            else:
                next_song = similar[0][0]
            
            playlist.append(next_song)
            current_song = next_song
        
        return playlist[:length]
    
    def extend_playlist(
        self,
        existing_playlist: List[str],
        additional_length: int,
        strategy: str = 'balanced'
    ) -> List[str]:
        """
        Extend an existing playlist.
        
        Args:
            existing_playlist: Current playlist song IDs
            additional_length: Number of songs to add
            strategy: Generation strategy
            
        Returns:
            Extended playlist
        """
        # Use last few songs as seeds
        seed_count = min(5, len(existing_playlist))
        seed_songs = existing_playlist[-seed_count:]
        
        # Generate new songs
        new_length = len(existing_playlist) + additional_length
        full_playlist = self.generate_playlist(
            seed_songs,
            length=new_length,
            strategy=strategy
        )
        
        # Remove duplicates while preserving order
        seen = set(existing_playlist)
        extended = list(existing_playlist)
        
        for song_id in full_playlist:
            if song_id not in seen:
                extended.append(song_id)
                seen.add(song_id)
        
        return extended[:new_length]
    
    def create_radio_station(
        self,
        seed_song_ids: List[str],
        max_songs: int = 100
    ) -> List[str]:
        """
        Create a radio station (continuous playlist) from seed songs.
        
        Uses gradual strategy for smooth transitions.
        
        Args:
            seed_song_ids: Seed songs for the station
            max_songs: Maximum number of songs to generate
            
        Returns:
            List of song IDs
        """
        return self.generate_playlist(
            seed_song_ids,
            length=max_songs,
            strategy='gradual'
        )
    
    def get_next_song(
        self,
        recent_songs: List[str],
        exclude_ids: Optional[List[str]] = None
    ) -> Optional[str]:
        """
        Get the next song recommendation based on recent plays.
        
        Args:
            recent_songs: Recently played song IDs
            exclude_ids: Songs to exclude from recommendation
            
        Returns:
            Next song ID or None
        """
        if not recent_songs:
            return None
        
        exclude_ids = exclude_ids or []
        exclude_ids.extend(recent_songs)
        
        # Use last few songs as context
        context_songs = recent_songs[-3:]
        
        similar = self.engine.find_similar_to_multiple(
            context_songs,
            n=1,
            exclude_ids=exclude_ids,
            aggregation='mean'
        )
        
        if similar:
            return similar[0][0]
        return None
