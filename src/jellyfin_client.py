"""Jellyfin API client for fetching music library and managing playlists."""

import hashlib
import requests
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin

from src.config import settings


class JellyfinClient:
    """Client for interacting with Jellyfin API."""
    
    def __init__(
        self,
        server_url: Optional[str] = None,
        api_key: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        film_user_id: Optional[str] = None
    ):
        self.server_url = (server_url or settings.server_url).rstrip('/')
        self.api_key = api_key or settings.api_key
        self.username = username or settings.username
        self.password = password or settings.password
        self.film_user_id = film_user_id or settings.film_user_id
        self.user_id = None
        self.access_token = None
        
        # Authenticate
        if self.api_key:
            self.access_token = self.api_key
            # Get user ID immediately when using API key
            self._fetch_user_id()
        elif self.username and self.password:
            self._authenticate_with_credentials()
        else:
            raise ValueError("Either API key or username/password must be provided")
    
    def _authenticate_with_credentials(self):
        """Authenticate using username and password."""
        auth_url = urljoin(self.server_url, '/Users/AuthenticateByName')
        
        headers = {
            'Content-Type': 'application/json',
            'X-Emby-Authorization': (
                'MediaBrowser Client="Jellyfin Smart Playlists", '
                'Device="Python", DeviceId="smart-playlists", Version="0.1.0"'
            )
        }
        
        data = {
            'Username': self.username,
            'Pw': self.password
        }
        
        response = requests.post(auth_url, json=data, headers=headers)
        response.raise_for_status()
        
        result = response.json()
        self.access_token = result['AccessToken']
        self.user_id = result['User']['Id']
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests."""
        headers = {
            'X-Emby-Token': self.access_token,
            'Content-Type': 'application/json'
        }
        
        # Add authorization header for API key authentication
        if self.api_key:
            headers['X-Emby-Authorization'] = (
                'MediaBrowser Client="Jellyfin Smart Playlists", '
                'Device="Python", DeviceId="smart-playlists", Version="0.1.0", '
                f'Token="{self.access_token}"'
            )
        
        return headers
    
    def _fetch_user_id(self):
        """Fetch and cache the user ID."""
        # Try to get user info from /Users endpoint (works with API key)
        url = urljoin(self.server_url, '/Users')
        response = requests.get(url, headers=self._get_headers())
        response.raise_for_status()
        
        users = response.json()
        if users:
            # Use the first user (typically the admin or the user who created the API key)
            self.user_id = users[0]['Id']
        else:
            raise ValueError("No users found on Jellyfin server")
    
    def _get_user_id(self) -> str:
        """Get current user ID."""
        if self.user_id:
            return self.user_id
        
        # Fetch user info if not already cached
        self._fetch_user_id()
        return self.user_id
    
    def _get_film_user_id(self) -> str:
        """Get user ID for film queries (uses film_user_id if set, otherwise default user)."""
        if self.film_user_id:
            return self.film_user_id
        return self._get_user_id()
    
    def get_music_libraries(self) -> List[Dict[str, Any]]:
        """Get all music libraries."""
        user_id = self._get_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Views')
        
        response = requests.get(url, headers=self._get_headers())
        response.raise_for_status()
        
        views = response.json()
        music_libraries = [
            view for view in views.get('Items', [])
            if view.get('CollectionType') == 'music'
        ]
        
        return music_libraries
    
    def get_all_songs(
        self,
        library_id: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get all songs from music library."""
        user_id = self._get_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Items')
        
        params = {
            'IncludeItemTypes': 'Audio',
            'Recursive': 'true',
            'Fields': 'Path,MediaSources,Duration,Artists,Album,AlbumArtist',
            'SortBy': 'SortName',
            'SortOrder': 'Ascending'
        }
        
        if library_id:
            params['ParentId'] = library_id
        
        if limit:
            params['Limit'] = limit
        
        response = requests.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        return response.json().get('Items', [])
    
    def get_song_by_id(self, song_id: str) -> Dict[str, Any]:
        """Get song details by ID."""
        user_id = self._get_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Items/{song_id}')
        
        response = requests.get(url, headers=self._get_headers())
        response.raise_for_status()
        
        return response.json()
    
    def download_song(self, song_id: str, output_path: Path) -> Path:
        """Download a song file for analysis."""
        url = urljoin(self.server_url, f'/Items/{song_id}/Download')
        
        response = requests.get(
            url,
            headers=self._get_headers(),
            stream=True
        )
        response.raise_for_status()
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        return output_path
    
    def get_download_url(self, song_id: str) -> str:
        """Get direct download URL for a song."""
        return urljoin(
            self.server_url,
            f'/Items/{song_id}/Download?api_key={self.access_token}'
        )
    
    def create_playlist(
        self,
        name: str,
        song_ids: List[str],
        description: Optional[str] = None
    ) -> str:
        """Create a new playlist in Jellyfin."""
        user_id = self._get_user_id()
        
        # Create playlist
        create_url = urljoin(self.server_url, '/Playlists')
        create_data = {
            'Name': name,
            'UserId': user_id,
            'MediaType': 'Audio'
        }
        
        response = requests.post(
            create_url,
            json=create_data,
            headers=self._get_headers()
        )
        response.raise_for_status()
        
        playlist_id = response.json()['Id']
        
        # Add songs to playlist
        if song_ids:
            add_url = urljoin(
                self.server_url,
                f'/Playlists/{playlist_id}/Items'
            )
            add_params = {
                'Ids': ','.join(song_ids),
                'UserId': user_id
            }
            
            response = requests.post(
                add_url,
                params=add_params,
                headers=self._get_headers()
            )
            response.raise_for_status()
        
        return playlist_id
    
    def get_playlists(self) -> List[Dict[str, Any]]:
        """Get all playlists for the current user."""
        user_id = self._get_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Items')
        
        params = {
            'IncludeItemTypes': 'Playlist',
            'Recursive': 'true'
        }
        
        response = requests.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        return response.json().get('Items', [])
    
    def get_playlist_items(self, playlist_id: str) -> List[Dict[str, Any]]:
        """Get all items in a playlist."""
        user_id = self._get_user_id()
        url = urljoin(self.server_url, f'/Playlists/{playlist_id}/Items')
        
        params = {
            'UserId': user_id,
            'Fields': 'Path,MediaSources,Duration,Artists,Album'
        }
        
        response = requests.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        return response.json().get('Items', [])
    
    def search_songs(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Search for songs by name, artist, or album."""
        user_id = self._get_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Items')
        
        params = {
            'SearchTerm': query,
            'IncludeItemTypes': 'Audio',
            'Recursive': 'true',
            'Limit': limit,
            'Fields': 'Path,MediaSources,Duration,Artists,Album'
        }
        
        response = requests.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        return response.json().get('Items', [])
    
    @staticmethod
    def get_song_metadata(song: Dict[str, Any]) -> Dict[str, Any]:
        """Extract metadata from Jellyfin song object."""
        return {
            'id': song.get('Id'),
            'title': song.get('Name'),
            'artist': ', '.join(song.get('Artists', [])),
            'album': song.get('Album'),
            'album_artist': song.get('AlbumArtist'),
            'duration': song.get('RunTimeTicks', 0) / 10000000,  # Convert to seconds
            'path': song.get('Path'),
            'year': song.get('ProductionYear')
        }
    
    def get_movie_libraries(self) -> List[Dict[str, Any]]:
        """Get all movie libraries."""
        user_id = self._get_film_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Views')
        
        response = requests.get(url, headers=self._get_headers())
        response.raise_for_status()
        
        views = response.json()
        movie_libraries = [
            view for view in views.get('Items', [])
            if view.get('CollectionType') == 'movies'
        ]
        
        return movie_libraries
    
    def get_all_movies(
        self,
        library_id: Optional[str] = None,
        limit: Optional[int] = None,
        include_played: bool = False
    ) -> List[Dict[str, Any]]:
        """Get all movies from movie library."""
        user_id = self._get_film_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Items')
        
        params = {
            'IncludeItemTypes': 'Movie',
            'Recursive': 'true',
            'Fields': 'Path,ProviderIds,CommunityRating,CriticRating,OfficialRating,Genres,PremiereDate,ProductionYear,UserData',
            'SortBy': 'PremiereDate,SortName',
            'SortOrder': 'Descending'
        }
        
        if library_id:
            params['ParentId'] = library_id
        
        if limit:
            params['Limit'] = limit
        
        if not include_played:
            params['IsPlayed'] = 'false'
        
        response = requests.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        return response.json().get('Items', [])
    
    def get_movies_by_genre(
        self,
        genre: str,
        min_imdb_rating: float = 7.5,
        min_rt_rating: float = 75.0,
        limit: int = 20,
        include_played: bool = False
    ) -> List[Dict[str, Any]]:
        """Get unwatched movies by genre with minimum ratings."""
        user_id = self._get_film_user_id()
        url = urljoin(self.server_url, f'/Users/{user_id}/Items')
        
        params = {
            'IncludeItemTypes': 'Movie',
            'Recursive': 'true',
            'Genres': genre,
            'Fields': 'Path,ProviderIds,CommunityRating,CriticRating,OfficialRating,Genres,PremiereDate,ProductionYear,UserData',
            'SortBy': 'PremiereDate,SortName',
            'SortOrder': 'Descending',
            'Limit': limit * 3  # Get more to filter by ratings
        }
        
        if not include_played:
            params['IsPlayed'] = 'false'
        
        response = requests.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        movies = response.json().get('Items', [])
        
        # Filter by ratings
        filtered_movies = []
        for movie in movies:
            # Check IMDB rating (CommunityRating is typically IMDB)
            imdb_rating = movie.get('CommunityRating', 0)
            
            # Check Rotten Tomatoes rating (CriticRating is typically RT)
            rt_rating = movie.get('CriticRating', 0)
            
            # Accept if either rating meets the threshold
            if imdb_rating >= min_imdb_rating or rt_rating >= min_rt_rating:
                filtered_movies.append(movie)
                
                if len(filtered_movies) >= limit:
                    break
        
        return filtered_movies
    
    @staticmethod
    def get_movie_metadata(movie: Dict[str, Any]) -> Dict[str, Any]:
        """Extract metadata from Jellyfin movie object."""
        return {
            'id': movie.get('Id'),
            'title': movie.get('Name'),
            'year': movie.get('ProductionYear'),
            'premiere_date': movie.get('PremiereDate'),
            'genres': movie.get('Genres', []),
            'imdb_rating': movie.get('CommunityRating'),
            'rt_rating': movie.get('CriticRating'),
            'official_rating': movie.get('OfficialRating'),
            'imdb_id': movie.get('ProviderIds', {}).get('Imdb'),
            'tmdb_id': movie.get('ProviderIds', {}).get('Tmdb'),
            'is_played': movie.get('UserData', {}).get('Played', False),
            'play_count': movie.get('UserData', {}).get('PlayCount', 0)
        }
