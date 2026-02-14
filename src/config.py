"""Configuration management for Jellyfin Smart Playlists."""

import json
from pathlib import Path
from typing import Optional, List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_prefix="JELLYFIN_",
        extra="allow"
    )
    
    # Jellyfin connection settings
    server_url: str = Field(
        default="http://localhost:8096",
        description="Jellyfin server URL"
    )
    api_key: Optional[str] = Field(
        default=None,
        description="Jellyfin API key"
    )
    username: Optional[str] = Field(
        default=None,
        description="Jellyfin username (alternative to API key)"
    )
    password: Optional[str] = Field(
        default=None,
        description="Jellyfin password (alternative to API key)"
    )
    film_user_id: Optional[str] = Field(
        default=None,
        description="Specific user ID to use for film watch history (defaults to authenticated user)"
    )
    
    # Database settings
    database_path: Path = Field(
        default=Path("data/jellyfin_playlists.db"),
        description="Path to SQLite database"
    )
    
    # Audio analysis settings
    sample_rate: int = Field(
        default=22050,
        description="Sample rate for audio analysis"
    )
    n_mfcc: int = Field(
        default=13,
        description="Number of MFCCs to extract"
    )
    n_chroma: int = Field(
        default=12,
        description="Number of chroma features"
    )
    
    # Playlist generation settings
    default_playlist_length: int = Field(
        default=50,
        description="Default number of songs in generated playlist"
    )
    diversity_factor: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        description="Balance between similarity and diversity (0=pure similarity, 1=max diversity)"
    )
    
    # Feature weights (can be adjusted by learning system)
    weight_tempo: float = Field(default=1.0, ge=0.0)
    weight_key: float = Field(default=0.8, ge=0.0)
    weight_spectral: float = Field(default=1.0, ge=0.0)
    weight_mfcc: float = Field(default=1.2, ge=0.0)
    weight_chroma: float = Field(default=0.9, ge=0.0)
    weight_energy: float = Field(default=0.7, ge=0.0)
    
    # Cache settings
    cache_audio_features: bool = Field(
        default=True,
        description="Cache extracted audio features"
    )
    temp_dir: Path = Field(
        default=Path("temp"),
        description="Temporary directory for downloaded audio files"
    )
    
    # AI Recommendations settings
    claude_api_key: Optional[str] = Field(
        default=None,
        description="Claude API key for AI recommendations"
    )
    openai_api_key: Optional[str] = Field(
        default=None,
        description="OpenAI API key for AI recommendations"
    )
    ai_provider: str = Field(
        default="claude",
        description="Preferred AI provider (claude or openai)"
    )
    
    # MQTT settings for Home Assistant
    mqtt_enabled: bool = Field(
        default=False,
        description="Enable MQTT integration"
    )
    mqtt_broker_host: str = Field(
        default="localhost",
        description="MQTT broker hostname"
    )
    mqtt_broker_port: int = Field(
        default=1883,
        description="MQTT broker port"
    )
    mqtt_username: Optional[str] = Field(
        default=None,
        description="MQTT username"
    )
    mqtt_password: Optional[str] = Field(
        default=None,
        description="MQTT password"
    )
    mqtt_topic_prefix: str = Field(
        default="jellyfin_playlists",
        description="MQTT topic prefix"
    )
    mqtt_publish_interval: int = Field(
        default=300,
        description="Auto-publish interval in seconds"
    )
    
    # Film Recommendations settings
    film_min_imdb_rating: float = Field(
        default=7.5,
        ge=0.0,
        le=10.0,
        description="Minimum IMDB rating for film recommendations"
    )
    film_min_rt_rating: float = Field(
        default=75.0,
        ge=0.0,
        le=100.0,
        description="Minimum Rotten Tomatoes rating for film recommendations"
    )
    film_genres: List[str] = Field(
        default=["Action", "Comedy", "Drama", "Thriller", "Science Fiction", "Horror"],
        description="Film genres to create recommendation lists for"
    )
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Create directories if they don't exist
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    def to_dict(self) -> dict:
        """Export settings to dictionary."""
        return {
            'server_url': self.server_url,
            'api_key': self.api_key,
            'username': self.username,
            'password': self.password,
            'database_path': str(self.database_path),
            'sample_rate': self.sample_rate,
            'n_mfcc': self.n_mfcc,
            'n_chroma': self.n_chroma,
            'default_playlist_length': self.default_playlist_length,
            'diversity_factor': self.diversity_factor,
            'weight_tempo': self.weight_tempo,
            'weight_key': self.weight_key,
            'weight_spectral': self.weight_spectral,
            'weight_mfcc': self.weight_mfcc,
            'weight_chroma': self.weight_chroma,
            'weight_energy': self.weight_energy,
            'cache_audio_features': self.cache_audio_features,
            'temp_dir': str(self.temp_dir)
        }
    
    def update_from_dict(self, data: dict):
        """Update settings from dictionary."""
        for key, value in data.items():
            if hasattr(self, key):
                if key in ['database_path', 'temp_dir']:
                    setattr(self, key, Path(value))
                else:
                    setattr(self, key, value)
    
    def save_to_file(self, filepath: Path = Path("data/settings.json")):
        """Save settings to JSON file."""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
    
    @classmethod
    def load_from_file(cls, filepath: Path = Path("data/settings.json")):
        """Load settings from JSON file."""
        if filepath.exists():
            with open(filepath, 'r') as f:
                data = json.load(f)
            # Convert paths back to Path objects
            if 'database_path' in data:
                data['database_path'] = Path(data['database_path'])
            if 'temp_dir' in data:
                data['temp_dir'] = Path(data['temp_dir'])
            return cls(**data)
        return cls()


# Global settings instance - try to load from file first, fallback to .env
def load_settings():
    """Load settings from file or environment."""
    settings_file = Path("data/settings.json")
    if settings_file.exists():
        return Settings.load_from_file(settings_file)
    return Settings()

settings = load_settings()
