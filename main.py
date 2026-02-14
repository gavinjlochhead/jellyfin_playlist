"""Main application for Jellyfin Smart Playlists with Web UI and CLI."""

import os
import sys
import json
import tempfile
import threading
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime

import click
from flask import Flask, render_template_string, request, jsonify, redirect, url_for
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from src.config import settings, Settings
from src.database import Database
from src.jellyfin_client import JellyfinClient
from src.audio_analyzer import AudioAnalyzer
from src.similarity_engine import SimilarityEngine
from src.playlist_generator import PlaylistGenerator
from src.feedback_system import FeedbackSystem
from src.listening_history import ListeningHistoryTracker
from src.standard_playlists import StandardPlaylistGenerator
from src.ai_recommendations import AIRecommendationService
from src.mqtt_integration import MQTTPublisher
from src.dashboard import DashboardData
from src.film_recommendations import FilmRecommendationService

console = Console()

# Flask app setup
app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(24).hex()
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')


class SmartPlaylistApp:
    """Main application class."""
    
    def __init__(self):
        self.db = Database()
        self.jellyfin = None
        self.analyzer = AudioAnalyzer()
        self.engine = SimilarityEngine()
        self.generator = None
        self.feedback = None
        self.history = ListeningHistoryTracker(self.db)
        self.standard_playlists = None
        self.ai_recommendations = None
        self.mqtt_publisher = None
        self.film_service = None
        self.dashboard = DashboardData(self.history, self.db)
        self._analysis_running = False
        self._initialize_optional_features()
    
    def _initialize_optional_features(self):
        """Initialize optional features based on configuration."""
        # Initialize standard playlists generator when Jellyfin is connected
        # This will be done lazily when needed
        
        # Initialize AI recommendations if API key is available
        if settings.claude_api_key or settings.openai_api_key:
            try:
                self.ai_recommendations = AIRecommendationService(
                    self.db,
                    self.history,
                    api_provider=settings.ai_provider,
                    api_key=settings.claude_api_key if settings.ai_provider == 'claude' else settings.openai_api_key
                )
            except Exception as e:
                console.print(f"[yellow]Warning:[/yellow] Could not initialize AI recommendations: {e}")
        
        # Initialize MQTT if enabled
        if settings.mqtt_enabled:
            try:
                self.mqtt_publisher = MQTTPublisher(
                    self.history,
                    broker_host=settings.mqtt_broker_host,
                    broker_port=settings.mqtt_broker_port,
                    username=settings.mqtt_username,
                    password=settings.mqtt_password,
                    topic_prefix=settings.mqtt_topic_prefix
                )
                if self.mqtt_publisher.connect():
                    self.mqtt_publisher.create_homeassistant_discovery()
                    self.mqtt_publisher.start_auto_publish(interval_seconds=settings.mqtt_publish_interval)
                    console.print("[green]✓[/green] MQTT integration enabled")
            except Exception as e:
                console.print(f"[yellow]Warning:[/yellow] Could not initialize MQTT: {e}")
    
    def connect_jellyfin(self):
        """Connect to Jellyfin server."""
        try:
            self.jellyfin = JellyfinClient()
            console.print("[green]✓[/green] Connected to Jellyfin server")
            
            # Initialize film service
            self.film_service = FilmRecommendationService(self.jellyfin)
            self.dashboard = DashboardData(self.history, self.db, self.film_service)
            
            return True
        except Exception as e:
            console.print(f"[red]✗[/red] Failed to connect: {e}")
            raise
    
    def load_cached_features(self):
        """Load cached audio features from database."""
        console.print("Loading cached audio features...")
        
        cached_features = self.db.get_all_features()
        
        for song_data in cached_features:
            self.engine.add_song(
                song_data['song_id'],
                song_data['features'],
                {
                    'title': song_data['title'],
                    'artist': song_data['artist'],
                    'album': song_data['album']
                }
            )
        
        if cached_features:
            self.engine.fit()
            console.print(f"[green]✓[/green] Loaded {len(cached_features)} cached songs")
        
        return len(cached_features)
    
    def analyze_library(self, limit: Optional[int] = None, progress_callback=None):
        """Analyze Jellyfin music library with optional progress callback."""
        if self._analysis_running:
            raise RuntimeError("Analysis already in progress")
        
        self._analysis_running = True
        
        try:
            if not self.jellyfin:
                self.connect_jellyfin()
            
            if progress_callback:
                progress_callback("Fetching songs from Jellyfin...", 0)
            
            console.print("Fetching songs from Jellyfin...")
            songs = self.jellyfin.get_all_songs(limit=limit)
            
            if progress_callback:
                progress_callback(f"Found {len(songs)} songs", 0)
            
            console.print(f"Found {len(songs)} songs")
            
            analyzed_count = 0
            skipped_count = 0
            
            for idx, song in enumerate(songs):
                song_id = song['Id']
                
                # Skip if already cached
                if self.db.has_features(song_id):
                    skipped_count += 1
                    if progress_callback:
                        progress = int((idx + 1) / len(songs) * 100)
                        progress_callback(
                            f"Analyzing: {idx + 1}/{len(songs)} (Skipped: {skipped_count}, Analyzed: {analyzed_count})",
                            progress
                        )
                    continue
                
                try:
                    # Download song temporarily
                    with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp:
                        tmp_path = Path(tmp.name)
                    
                    self.jellyfin.download_song(song_id, tmp_path)
                    
                    # Analyze
                    features = self.analyzer.analyze_file(tmp_path)
                    
                    # Save to database
                    metadata = self.jellyfin.get_song_metadata(song)
                    self.db.save_audio_features(song_id, song_id, features, metadata)
                    
                    # Add to engine
                    self.engine.add_song(song_id, features, metadata)
                    
                    analyzed_count += 1
                    
                    # Clean up
                    tmp_path.unlink()
                    
                except Exception as e:
                    console.print(f"[yellow]Warning:[/yellow] Failed to analyze {song.get('Name')}: {e}")
                
                if progress_callback:
                    progress = int((idx + 1) / len(songs) * 100)
                    progress_callback(
                        f"Analyzing: {idx + 1}/{len(songs)} (Skipped: {skipped_count}, Analyzed: {analyzed_count})",
                        progress
                    )
            
            if analyzed_count > 0:
                self.engine.fit()
            
            if progress_callback:
                progress_callback(
                    f"Complete! Analyzed {analyzed_count} new songs, skipped {skipped_count} cached songs",
                    100
                )
            
            console.print(f"[green]✓[/green] Analyzed {analyzed_count} new songs")
            console.print(f"[blue]ℹ[/blue] Skipped {skipped_count} cached songs")
            
            return {"analyzed": analyzed_count, "skipped": skipped_count, "total": len(songs)}
        
        finally:
            self._analysis_running = False
    
    def search_songs(self, query: str) -> List[dict]:
        """Search for songs in Jellyfin."""
        if not self.jellyfin:
            self.connect_jellyfin()
        
        results = self.jellyfin.search_songs(query)
        return results
    
    def create_playlist(
        self,
        name: str,
        seed_song_ids: List[str],
        length: int = 50,
        strategy: str = 'balanced',
        create_in_jellyfin: bool = True
    ):
        """Create a smart playlist."""
        console.print(f"Generating playlist '{name}'...")
        
        # Initialize generator if needed
        if not self.generator:
            self.generator = PlaylistGenerator(self.engine)
        
        # Generate playlist
        playlist_songs = self.generator.generate_playlist(
            seed_song_ids,
            length=length,
            strategy=strategy
        )
        
        console.print(f"[green]✓[/green] Generated playlist with {len(playlist_songs)} songs")
        
        # Create in Jellyfin
        if create_in_jellyfin and self.jellyfin:
            playlist_id = self.jellyfin.create_playlist(name, playlist_songs)
            console.print(f"[green]✓[/green] Created playlist in Jellyfin (ID: {playlist_id})")
            
            # Save to database
            self.db.save_playlist(name, seed_song_ids, playlist_songs, playlist_id)
        
        return playlist_songs
    
    def show_stats(self):
        """Show application statistics."""
        stats = self.db.get_stats()
        
        table = Table(title="Jellyfin Smart Playlists Statistics")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Cached Songs", str(stats['cached_songs']))
        table.add_row("Feedback Entries", str(stats['feedback_entries']))
        table.add_row("Playlists Generated", str(stats['playlists_generated']))
        table.add_row("Songs in Engine", str(self.engine.get_song_count()))
        
        console.print(table)
        return stats


# Global app instance
smart_app = SmartPlaylistApp()


# HTML Templates (embedded for single-file deployment)
BASE_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Jellyfin Smart Playlists{% endblock %}</title>
    <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        .header h1 { font-size: 2.5em; margin-bottom: 10px; }
        .header p { opacity: 0.9; }
        .nav {
            background: #f8f9fa;
            padding: 0;
            display: flex;
            border-bottom: 2px solid #e9ecef;
        }
        .nav a {
            flex: 1;
            padding: 20px;
            text-align: center;
            text-decoration: none;
            color: #495057;
            font-weight: 600;
            transition: all 0.3s;
            border-bottom: 3px solid transparent;
        }
        .nav a:hover { background: #e9ecef; }
        .nav a.active { color: #667eea; border-bottom-color: #667eea; background: white; }
        .content { padding: 40px; }
        .form-group { margin-bottom: 25px; }
        .form-group label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #495057;
        }
        .form-group input, .form-group select, .form-group textarea {
            width: 100%;
            padding: 12px;
            border: 2px solid #e9ecef;
            border-radius: 6px;
            font-size: 14px;
            transition: border-color 0.3s;
        }
        .form-group input:focus, .form-group select:focus, .form-group textarea:focus {
            outline: none;
            border-color: #667eea;
        }
        .form-group small {
            display: block;
            margin-top: 5px;
            color: #6c757d;
            font-size: 12px;
        }
        .btn {
            padding: 12px 30px;
            border: none;
            border-radius: 6px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            text-decoration: none;
            display: inline-block;
        }
        .btn-primary {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }
        .btn-primary:hover { transform: translateY(-2px); box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4); }
        .btn-secondary {
            background: #6c757d;
            color: white;
        }
        .btn-secondary:hover { background: #5a6268; }
        .alert {
            padding: 15px 20px;
            border-radius: 6px;
            margin-bottom: 20px;
        }
        .alert-success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .alert-error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
        .alert-info { background: #d1ecf1; color: #0c5460; border: 1px solid #bee5eb; }
        .progress-container {
            margin: 30px 0;
            display: none;
        }
        .progress-bar {
            width: 100%;
            height: 30px;
            background: #e9ecef;
            border-radius: 15px;
            overflow: hidden;
            position: relative;
        }
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
            transition: width 0.3s;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: 600;
        }
        .progress-text {
            margin-top: 10px;
            color: #495057;
            font-size: 14px;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 25px;
            border-radius: 10px;
            text-align: center;
        }
        .stat-card h3 { font-size: 2.5em; margin-bottom: 10px; }
        .stat-card p { opacity: 0.9; }
        .song-list {
            list-style: none;
            margin: 20px 0;
        }
        .song-item {
            padding: 15px;
            background: #f8f9fa;
            margin-bottom: 10px;
            border-radius: 6px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .song-item:hover { background: #e9ecef; }
        .song-info { flex: 1; }
        .song-title { font-weight: 600; color: #495057; }
        .song-artist { color: #6c757d; font-size: 14px; }
        .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
        @media (max-width: 768px) {
            .grid-2 { grid-template-columns: 1fr; }
            .nav { flex-direction: column; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎵 Jellyfin Smart Playlists</h1>
            <p>AI-Powered Playlist Generation</p>
        </div>
        <div class="nav">
            <a href="/" {% if request.path == '/' %}class="active"{% endif %}>Home</a>
            <a href="/dashboard" {% if request.path == '/dashboard' %}class="active"{% endif %}>Dashboard</a>
            <a href="/film-recommendations" {% if request.path == '/film-recommendations' %}class="active"{% endif %}>Films</a>
            <a href="/settings" {% if request.path == '/settings' %}class="active"{% endif %}>Settings</a>
            <a href="/analyze" {% if request.path == '/analyze' %}class="active"{% endif %}>Library Analysis</a>
            <a href="/create" {% if request.path == '/create' %}class="active"{% endif %}>Create Playlist</a>
            <a href="/standard-playlists" {% if request.path == '/standard-playlists' %}class="active"{% endif %}>Standard Playlists</a>
            <a href="/recommendations" {% if request.path == '/recommendations' %}class="active"{% endif %}>AI Recommendations</a>
        </div>
        <div class="content">
            {% block content %}{% endblock %}
        </div>
    </div>
</body>
</html>
"""

HOME_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
{% block content %}
<h2>Welcome to Jellyfin Smart Playlists</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Create intelligent playlists based on audio analysis and machine learning. 
    Get started by configuring your settings and analyzing your library.
</p>

<div class="stats-grid" id="stats-container">
    <div class="stat-card">
        <h3 id="cached-songs">-</h3>
        <p>Cached Songs</p>
    </div>
    <div class="stat-card">
        <h3 id="playlists-generated">-</h3>
        <p>Playlists Generated</p>
    </div>
    <div class="stat-card">
        <h3 id="feedback-entries">-</h3>
        <p>Feedback Entries</p>
    </div>
    <div class="stat-card">
        <h3 id="songs-in-engine">-</h3>
        <p>Songs in Engine</p>
    </div>
</div>

<div style="margin-top: 40px;">
    <h3 style="margin-bottom: 20px;">Quick Actions</h3>
    <div style="display: flex; gap: 15px; flex-wrap: wrap;">
        <a href="/settings" class="btn btn-primary">Configure Settings</a>
        <a href="/analyze" class="btn btn-primary">Analyze Library</a>
        <a href="/create" class="btn btn-primary">Create Playlist</a>
    </div>
</div>

<script>
    // Load stats on page load
    fetch('/api/stats')
        .then(response => response.json())
        .then(data => {
            document.getElementById('cached-songs').textContent = data.cached_songs;
            document.getElementById('playlists-generated').textContent = data.playlists_generated;
            document.getElementById('feedback-entries').textContent = data.feedback_entries;
            document.getElementById('songs-in-engine').textContent = data.songs_in_engine;
        })
        .catch(error => console.error('Error loading stats:', error));
</script>
{% endblock %}
""")

SETTINGS_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
{% block content %}
<h2>Settings</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Configure your Jellyfin connection and playlist generation parameters.
</p>

<div id="alert-container"></div>

<form id="settings-form">
    <h3 style="margin: 30px 0 20px 0; color: #495057;">Jellyfin Connection</h3>
    
    <div class="form-group">
        <label for="server_url">Server URL</label>
        <input type="text" id="server_url" name="server_url" placeholder="http://localhost:8096" required>
        <small>The URL of your Jellyfin server</small>
    </div>
    
    <div class="form-group">
        <label for="api_key">API Key</label>
        <input type="password" id="api_key" name="api_key" placeholder="Your Jellyfin API key">
        <small>API key for authentication (recommended)</small>
    </div>
    
    <div class="grid-2">
        <div class="form-group">
            <label for="username">Username (Alternative)</label>
            <input type="text" id="username" name="username" placeholder="Username">
        </div>
        
        <div class="form-group">
            <label for="password">Password (Alternative)</label>
            <input type="password" id="password" name="password" placeholder="Password">
        </div>
    </div>
    
    <h3 style="margin: 30px 0 20px 0; color: #495057;">Audio Analysis Settings</h3>
    
    <div class="grid-2">
        <div class="form-group">
            <label for="sample_rate">Sample Rate</label>
            <input type="number" id="sample_rate" name="sample_rate" value="22050">
            <small>Sample rate for audio analysis (Hz)</small>
        </div>
        
        <div class="form-group">
            <label for="n_mfcc">Number of MFCCs</label>
            <input type="number" id="n_mfcc" name="n_mfcc" value="13">
            <small>Mel-frequency cepstral coefficients</small>
        </div>
    </div>
    
    <h3 style="margin: 30px 0 20px 0; color: #495057;">Playlist Generation</h3>
    
    <div class="grid-2">
        <div class="form-group">
            <label for="default_playlist_length">Default Playlist Length</label>
            <input type="number" id="default_playlist_length" name="default_playlist_length" value="50">
        </div>
        
        <div class="form-group">
            <label for="diversity_factor">Diversity Factor</label>
            <input type="number" id="diversity_factor" name="diversity_factor" step="0.1" min="0" max="1" value="0.3">
            <small>0 = pure similarity, 1 = max diversity</small>
        </div>
    </div>
    
    <h3 style="margin: 30px 0 20px 0; color: #495057;">Feature Weights</h3>
    
    <div class="grid-2">
        <div class="form-group">
            <label for="weight_tempo">Tempo Weight</label>
            <input type="number" id="weight_tempo" name="weight_tempo" step="0.1" min="0" value="1.0">
        </div>
        
        <div class="form-group">
            <label for="weight_key">Key Weight</label>
            <input type="number" id="weight_key" name="weight_key" step="0.1" min="0" value="0.8">
        </div>
        
        <div class="form-group">
            <label for="weight_spectral">Spectral Weight</label>
            <input type="number" id="weight_spectral" name="weight_spectral" step="0.1" min="0" value="1.0">
        </div>
        
        <div class="form-group">
            <label for="weight_mfcc">MFCC Weight</label>
            <input type="number" id="weight_mfcc" name="weight_mfcc" step="0.1" min="0" value="1.2">
        </div>
        
        <div class="form-group">
            <label for="weight_chroma">Chroma Weight</label>
            <input type="number" id="weight_chroma" name="weight_chroma" step="0.1" min="0" value="0.9">
        </div>
        
        <div class="form-group">
            <label for="weight_energy">Energy Weight</label>
            <input type="number" id="weight_energy" name="weight_energy" step="0.1" min="0" value="0.7">
        </div>
    </div>
    
    <div style="margin-top: 30px; display: flex; gap: 15px;">
        <button type="submit" class="btn btn-primary">Save Settings</button>
        <button type="button" class="btn btn-secondary" onclick="testConnection()">Test Connection</button>
    </div>
</form>

<script>
    // Load current settings
    fetch('/api/settings')
        .then(response => response.json())
        .then(data => {
            Object.keys(data).forEach(key => {
                const input = document.getElementById(key);
                if (input) {
                    input.value = data[key] || '';
                }
            });
        });
    
    // Save settings
    document.getElementById('settings-form').addEventListener('submit', function(e) {
        e.preventDefault();
        const formData = new FormData(e.target);
        const data = Object.fromEntries(formData);
        
        // Convert numeric fields
        ['sample_rate', 'n_mfcc', 'n_chroma', 'default_playlist_length'].forEach(key => {
            if (data[key]) data[key] = parseInt(data[key]);
        });
        ['diversity_factor', 'weight_tempo', 'weight_key', 'weight_spectral', 
         'weight_mfcc', 'weight_chroma', 'weight_energy'].forEach(key => {
            if (data[key]) data[key] = parseFloat(data[key]);
        });
        
        fetch('/api/settings', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        })
        .then(response => response.json())
        .then(result => {
            showAlert('Settings saved successfully!', 'success');
        })
        .catch(error => {
            showAlert('Error saving settings: ' + error, 'error');
        });
    });
    
    function testConnection() {
        showAlert('Testing connection...', 'info');
        fetch('/api/test-connection')
            .then(response => response.json())
            .then(result => {
                if (result.success) {
                    showAlert('Connection successful!', 'success');
                } else {
                    showAlert('Connection failed: ' + result.error, 'error');
                }
            })
            .catch(error => {
                showAlert('Connection test failed: ' + error, 'error');
            });
    }
    
    function showAlert(message, type) {
        const alertDiv = document.createElement('div');
        alertDiv.className = 'alert alert-' + type;
        alertDiv.textContent = message;
        const container = document.getElementById('alert-container');
        container.innerHTML = '';
        container.appendChild(alertDiv);
        setTimeout(() => alertDiv.remove(), 5000);
    }
</script>
{% endblock %}
""")

ANALYZE_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
{% block content %}
<h2>Library Analysis</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Analyze your Jellyfin music library to extract audio features for playlist generation.
</p>

<div id="alert-container"></div>

<form id="analyze-form">
    <div class="form-group">
        <label for="limit">Limit (Optional)</label>
        <input type="number" id="limit" name="limit" placeholder="Leave empty to analyze all songs">
        <small>Limit the number of songs to analyze (useful for testing)</small>
    </div>
    
    <button type="submit" class="btn btn-primary" id="analyze-btn">Start Analysis</button>
</form>

<div class="progress-container" id="progress-container">
    <div class="progress-bar">
        <div class="progress-fill" id="progress-fill" style="width: 0%;">
            <span id="progress-percent">0%</span>
        </div>
    </div>
    <div class="progress-text" id="progress-text">Initializing...</div>
</div>

<script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
<script>
    const socket = io();
    
    socket.on('analysis_progress', function(data) {
        const progressContainer = document.getElementById('progress-container');
        const progressFill = document.getElementById('progress-fill');
        const progressPercent = document.getElementById('progress-percent');
        const progressText = document.getElementById('progress-text');
        
        progressContainer.style.display = 'block';
        progressFill.style.width = data.progress + '%';
        progressPercent.textContent = data.progress + '%';
        progressText.textContent = data.message;
        
        if (data.progress >= 100) {
            document.getElementById('analyze-btn').disabled = false;
            showAlert('Analysis complete!', 'success');
        }
    });
    
    socket.on('analysis_error', function(data) {
        showAlert('Analysis error: ' + data.error, 'error');
        document.getElementById('analyze-btn').disabled = false;
        document.getElementById('progress-container').style.display = 'none';
    });
    
    document.getElementById('analyze-form').addEventListener('submit', function(e) {
        e.preventDefault();
        const limit = document.getElementById('limit').value;
        
        document.getElementById('analyze-btn').disabled = true;
        document.getElementById('progress-container').style.display = 'block';
        document.getElementById('progress-fill').style.width = '0%';
        document.getElementById('progress-percent').textContent = '0%';
        document.getElementById('progress-text').textContent = 'Starting analysis...';
        
        fetch('/api/analyze', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({limit: limit ? parseInt(limit) : null})
        })
        .then(response => response.json())
        .then(result => {
            if (!result.success) {
                showAlert('Error: ' + result.error, 'error');
                document.getElementById('analyze-btn').disabled = false;
                document.getElementById('progress-container').style.display = 'none';
            }
        })
        .catch(error => {
            showAlert('Error starting analysis: ' + error, 'error');
            document.getElementById('analyze-btn').disabled = false;
            document.getElementById('progress-container').style.display = 'none';
        });
    });
    
    function showAlert(message, type) {
        const alertDiv = document.createElement('div');
        alertDiv.className = 'alert alert-' + type;
        alertDiv.textContent = message;
        const container = document.getElementById('alert-container');
        container.innerHTML = '';
        container.appendChild(alertDiv);
        setTimeout(() => alertDiv.remove(), 5000);
    }
</script>
{% endblock %}
""")

# Import additional templates
from src.templates import DASHBOARD_TEMPLATE, STANDARD_PLAYLISTS_TEMPLATE, RECOMMENDATIONS_TEMPLATE

# Replace base template references in imported templates
DASHBOARD_TEMPLATE = DASHBOARD_TEMPLATE.replace('{% extends "base.html" %}', '').replace('{% block content %}', '').replace('{% endblock %}', '')
DASHBOARD_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", DASHBOARD_TEMPLATE)

STANDARD_PLAYLISTS_TEMPLATE = STANDARD_PLAYLISTS_TEMPLATE.replace('{% extends "base.html" %}', '').replace('{% block content %}', '').replace('{% endblock %}', '')
STANDARD_PLAYLISTS_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", STANDARD_PLAYLISTS_TEMPLATE)

RECOMMENDATIONS_TEMPLATE = RECOMMENDATIONS_TEMPLATE.replace('{% extends "base.html" %}', '').replace('{% block content %}', '').replace('{% endblock %}', '')
RECOMMENDATIONS_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", RECOMMENDATIONS_TEMPLATE)

CREATE_PLAYLIST_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
{% block content %}
<h2>Create Smart Playlist</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Generate an intelligent playlist based on seed songs and your preferences.
</p>

<div id="alert-container"></div>

<form id="create-form">
    <div class="form-group">
        <label for="playlist_name">Playlist Name</label>
        <input type="text" id="playlist_name" name="playlist_name" placeholder="My Smart Playlist" required>
    </div>
    
    <div class="form-group">
        <label for="search_query">Search for Seed Songs</label>
        <input type="text" id="search_query" placeholder="Search by title, artist, or album">
        <small>Search your library to find seed songs</small>
    </div>
    
    <div id="search-results" style="margin: 20px 0;"></div>
    
    <div class="form-group">
        <label>Selected Seed Songs</label>
        <ul id="selected-seeds" class="song-list" style="min-height: 50px; background: #f8f9fa; padding: 15px; border-radius: 6px;">
            <li style="color: #6c757d; list-style: none;">No songs selected yet. Search and click to add.</li>
        </ul>
        <input type="hidden" id="seed_ids" name="seed_ids" required>
    </div>
    
    <div class="grid-2">
        <div class="form-group">
            <label for="length">Playlist Length</label>
            <input type="number" id="length" name="length" value="50" min="1" required>
        </div>
        
        <div class="form-group">
            <label for="strategy">Generation Strategy</label>
            <select id="strategy" name="strategy">
                <option value="similar">Similar - Stay close to seed songs</option>
                <option value="balanced" selected>Balanced - Mix of similar and diverse</option>
                <option value="exploratory">Exploratory - More diverse selection</option>
                <option value="gradual">Gradual - Smooth transitions</option>
            </select>
        </div>
    </div>
    
    <button type="submit" class="btn btn-primary">Create Playlist</button>
</form>

<script>
    let selectedSeeds = [];
    let searchTimeout;
    
    document.getElementById('search_query').addEventListener('input', function(e) {
        clearTimeout(searchTimeout);
        const query = e.target.value.trim();
        
        if (query.length < 2) {
            document.getElementById('search-results').innerHTML = '';
            return;
        }
        
        searchTimeout = setTimeout(() => {
            fetch('/api/search?q=' + encodeURIComponent(query))
                .then(response => response.json())
                .then(results => {
                    displaySearchResults(results);
                })
                .catch(error => console.error('Search error:', error));
        }, 300);
    });
    
    function displaySearchResults(results) {
        const container = document.getElementById('search-results');
        
        if (results.length === 0) {
            container.innerHTML = '<p style="color: #6c757d;">No results found</p>';
            return;
        }
        
        const html = '<ul class="song-list">' + results.slice(0, 10).map(song => `
            <li class="song-item" onclick="addSeed('${song.Id}', '${escapeHtml(song.Name)}', '${escapeHtml(song.Artists ? song.Artists.join(', ') : 'Unknown')}')">
                <div class="song-info">
                    <div class="song-title">${escapeHtml(song.Name)}</div>
                    <div class="song-artist">${escapeHtml(song.Artists ? song.Artists.join(', ') : 'Unknown')} - ${escapeHtml(song.Album || 'Unknown Album')}</div>
                </div>
                <button type="button" class="btn btn-secondary" style="padding: 8px 16px; font-size: 14px;">Add</button>
            </li>
        `).join('') + '</ul>';
        
        container.innerHTML = html;
    }
    
    function addSeed(id, title, artist) {
        if (selectedSeeds.find(s => s.id === id)) {
            showAlert('Song already added', 'info');
            return;
        }
        
        selectedSeeds.push({id, title, artist});
        updateSelectedSeeds();
        showAlert('Song added to seeds', 'success');
    }
    
    function removeSeed(id) {
        selectedSeeds = selectedSeeds.filter(s => s.id !== id);
        updateSelectedSeeds();
    }
    
    function updateSelectedSeeds() {
        const container = document.getElementById('selected-seeds');
        const idsInput = document.getElementById('seed_ids');
        
        if (selectedSeeds.length === 0) {
            container.innerHTML = '<li style="color: #6c757d; list-style: none;">No songs selected yet. Search and click to add.</li>';
            idsInput.value = '';
            return;
        }
        
        const html = selectedSeeds.map(seed => `
            <li class="song-item">
                <div class="song-info">
                    <div class="song-title">${escapeHtml(seed.title)}</div>
                    <div class="song-artist">${escapeHtml(seed.artist)}</div>
                </div>
                <button type="button" class="btn btn-secondary" style="padding: 8px 16px; font-size: 14px;" onclick="removeSeed('${seed.id}')">Remove</button>
            </li>
        `).join('');
        
        container.innerHTML = html;
        idsInput.value = selectedSeeds.map(s => s.id).join(',');
    }
    
    document.getElementById('create-form').addEventListener('submit', function(e) {
        e.preventDefault();
        
        if (selectedSeeds.length === 0) {
            showAlert('Please select at least one seed song', 'error');
            return;
        }
        
        const formData = new FormData(e.target);
        const data = {
            name: formData.get('playlist_name'),
            seed_ids: selectedSeeds.map(s => s.id),
            length: parseInt(formData.get('length')),
            strategy: formData.get('strategy')
        };
        
        showAlert('Creating playlist...', 'info');
        
        fetch('/api/create-playlist', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        })
        .then(response => response.json())
        .then(result => {
            if (result.success) {
                showAlert('Playlist created successfully with ' + result.song_count + ' songs!', 'success');
                document.getElementById('create-form').reset();
                selectedSeeds = [];
                updateSelectedSeeds();
            } else {
                showAlert('Error: ' + result.error, 'error');
            }
        })
        .catch(error => {
            showAlert('Error creating playlist: ' + error, 'error');
        });
    });
    
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    function showAlert(message, type) {
        const alertDiv = document.createElement('div');
        alertDiv.className = 'alert alert-' + type;
        alertDiv.textContent = message;
        const container = document.getElementById('alert-container');
        container.innerHTML = '';
        container.appendChild(alertDiv);
        setTimeout(() => alertDiv.remove(), 5000);
    }
</script>
{% endblock %}
""")

FILM_RECOMMENDATIONS_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
{% block content %}
<h2>Film Recommendations</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Discover highly-rated unwatched films across different genres.
</p>

<div id="alert-container"></div>

<!-- Summary Stats -->
<div id="film-stats" class="stats-grid" style="margin-bottom: 30px;">
    <div class="stat-card">
        <h3 id="total-unwatched">-</h3>
        <p>Unwatched Films</p>
    </div>
    <div class="stat-card">
        <h3 id="highly-rated">-</h3>
        <p>Highly Rated</p>
    </div>
    <div class="stat-card">
        <h3 id="min-imdb">-</h3>
        <p>Min IMDB Rating</p>
    </div>
    <div class="stat-card">
        <h3 id="min-rt">-</h3>
        <p>Min RT Rating</p>
    </div>
</div>

<div style="margin: 20px 0;">
    <button class="btn btn-primary" onclick="refreshRecommendations()">Refresh Recommendations</button>
    <a href="/admin" class="btn btn-secondary">Edit Rating Thresholds</a>
</div>

<div id="loading" style="text-align: center; padding: 40px; display: none;">
    <p>Loading film recommendations...</p>
</div>

<div id="recommendations-container"></div>

<script>
    let currentRecommendations = null;

    function loadRecommendations() {
        document.getElementById('loading').style.display = 'block';
        document.getElementById('recommendations-container').innerHTML = '';
        
        fetch('/api/film-recommendations')
            .then(response => response.json())
            .then(data => {
                document.getElementById('loading').style.display = 'none';
                
                if (data.error) {
                    showAlert('Error: ' + data.error, 'error');
                    return;
                }
                
                currentRecommendations = data;
                
                // Update stats
                if (data.stats) {
                    document.getElementById('total-unwatched').textContent = data.stats.total_unwatched || 0;
                    document.getElementById('highly-rated').textContent = data.stats.highly_rated_unwatched || 0;
                    document.getElementById('min-imdb').textContent = (data.stats.min_imdb_rating || 0).toFixed(1);
                    document.getElementById('min-rt').textContent = (data.stats.min_rt_rating || 0).toFixed(0) + '%';
                }
                
                // Display recommendations by genre
                const container = document.getElementById('recommendations-container');
                const recommendations = data.recommendations || {};
                
                if (Object.keys(recommendations).length === 0) {
                    showAlert('No recommendations found. Make sure you have unwatched movies in your library.', 'info');
                    return;
                }
                
                for (const [genre, films] of Object.entries(recommendations)) {
                    if (films.length === 0) continue;
                    
                    const genreSection = document.createElement('div');
                    genreSection.style.marginBottom = '40px';
                    
                    const genreTitle = document.createElement('h3');
                    genreTitle.textContent = genre;
                    genreTitle.style.marginBottom = '20px';
                    genreTitle.style.color = '#495057';
                    genreSection.appendChild(genreTitle);
                    
                    const filmList = document.createElement('ul');
                    filmList.className = 'song-list';
                    
                    films.forEach(film => {
                        const li = document.createElement('li');
                        li.className = 'song-item';
                        
                        const yearText = film.year ? ` (${film.year})` : '';
                        const genresText = film.genres && film.genres.length > 0 ? film.genres.join(', ') : '';
                        
                        li.innerHTML = `
                            <div class="song-info">
                                <div class="song-title">${escapeHtml(film.title)}${yearText}</div>
                                <div class="song-artist">${genresText}</div>
                                <div style="margin-top: 5px; color: #667eea; font-size: 0.9em;">${escapeHtml(film.reason)}</div>
                            </div>
                        `;
                        filmList.appendChild(li);
                    });
                    
                    genreSection.appendChild(filmList);
                    container.appendChild(genreSection);
                }
                
                showAlert('Loaded recommendations for ' + Object.keys(recommendations).length + ' genres!', 'success');
            })
            .catch(error => {
                document.getElementById('loading').style.display = 'none';
                showAlert('Error loading recommendations: ' + error, 'error');
            });
    }
    
    function refreshRecommendations() {
        loadRecommendations();
    }
    
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text || '';
        return div.innerHTML;
    }
    
    function showAlert(message, type) {
        const alertDiv = document.createElement('div');
        alertDiv.className = 'alert alert-' + type;
        alertDiv.textContent = message;
        const container = document.getElementById('alert-container');
        container.innerHTML = '';
        container.appendChild(alertDiv);
        setTimeout(() => alertDiv.remove(), 5000);
    }
    
    // Load on page load
    loadRecommendations();
</script>
{% endblock %}
""")

ADMIN_TEMPLATE = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
{% block content %}
<h2>Admin Settings</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Configure application settings and rating thresholds.
</p>

<div id="alert-container"></div>

<form id="settings-form" onsubmit="saveSettings(event)">
    <h3 style="margin: 30px 0 20px 0;">Film Recommendation Settings</h3>
    
    <div class="form-group">
        <label for="film_min_imdb_rating">Minimum IMDB Rating</label>
        <input type="number" id="film_min_imdb_rating" name="film_min_imdb_rating"
               min="0" max="10" step="0.1" required>
        <small>Films must have at least this IMDB rating (0-10)</small>
    </div>
    
    <div class="form-group">
        <label for="film_min_rt_rating">Minimum Rotten Tomatoes Rating</label>
        <input type="number" id="film_min_rt_rating" name="film_min_rt_rating"
               min="0" max="100" step="1" required>
        <small>Films must have at least this RT rating (0-100%)</small>
    </div>
    
    <div class="form-group">
        <label for="film_genres">Film Genres (comma-separated)</label>
        <input type="text" id="film_genres" name="film_genres" required>
        <small>Genres to create recommendation lists for</small>
    </div>
    
    <h3 style="margin: 30px 0 20px 0;">Playlist Settings</h3>
    
    <div class="form-group">
        <label for="default_playlist_length">Default Playlist Length</label>
        <input type="number" id="default_playlist_length" name="default_playlist_length"
               min="10" max="200" required>
        <small>Default number of songs in generated playlists</small>
    </div>
    
    <div class="form-group">
        <label for="diversity_factor">Diversity Factor</label>
        <input type="number" id="diversity_factor" name="diversity_factor"
               min="0" max="1" step="0.1" required>
        <small>Balance between similarity (0) and diversity (1)</small>
    </div>
    
    <div style="margin-top: 30px;">
        <button type="submit" class="btn btn-primary">Save Settings</button>
        <button type="button" class="btn btn-secondary" onclick="loadSettings()">Reset</button>
    </div>
</form>

<script>
    function loadSettings() {
        fetch('/api/settings')
            .then(response => response.json())
            .then(settings => {
                document.getElementById('film_min_imdb_rating').value = settings.film_min_imdb_rating || 7.5;
                document.getElementById('film_min_rt_rating').value = settings.film_min_rt_rating || 75;
                document.getElementById('film_genres').value = (settings.film_genres || []).join(', ');
                document.getElementById('default_playlist_length').value = settings.default_playlist_length || 50;
                document.getElementById('diversity_factor').value = settings.diversity_factor || 0.3;
            })
            .catch(error => {
                showAlert('Error loading settings: ' + error, 'error');
            });
    }
    
    function saveSettings(event) {
        event.preventDefault();
        
        const formData = new FormData(event.target);
        const settings = {};
        
        for (const [key, value] of formData.entries()) {
            if (key === 'film_genres') {
                settings[key] = value.split(',').map(g => g.trim()).filter(g => g);
            } else {
                settings[key] = parseFloat(value);
            }
        }
        
        fetch('/api/settings', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(settings)
        })
        .then(response => response.json())
        .then(result => {
            if (result.success) {
                showAlert('Settings saved successfully!', 'success');
            } else {
                showAlert('Error: ' + (result.error || 'Unknown error'), 'error');
            }
        })
        .catch(error => {
            showAlert('Error saving settings: ' + error, 'error');
        });
    }
    
    function showAlert(message, type) {
        const alertDiv = document.createElement('div');
        alertDiv.className = 'alert alert-' + type;
        alertDiv.textContent = message;
        const container = document.getElementById('alert-container');
        container.innerHTML = '';
        container.appendChild(alertDiv);
        setTimeout(() => alertDiv.remove(), 5000);
    }
    
    // Load settings on page load
    loadSettings();
</script>
{% endblock %}
""")


# Flask Routes
@app.route('/')
def index():
    """Home page."""
    return render_template_string(HOME_TEMPLATE)


@app.route('/settings')
def settings_page():
    """Settings page."""
    return render_template_string(SETTINGS_TEMPLATE)


@app.route('/analyze')
def analyze_page():
    """Library analysis page."""
    return render_template_string(ANALYZE_TEMPLATE)


@app.route('/create')
def create_page():
    """Create playlist page."""
    return render_template_string(CREATE_PLAYLIST_TEMPLATE)


@app.route('/dashboard')
def dashboard_page():
    """Dashboard page."""
    return render_template_string(DASHBOARD_TEMPLATE)


@app.route('/standard-playlists')
def standard_playlists_page():
    """Standard playlists page."""
    return render_template_string(STANDARD_PLAYLISTS_TEMPLATE)


@app.route('/recommendations')
def recommendations_page():
    """AI recommendations page."""
    return render_template_string(RECOMMENDATIONS_TEMPLATE)


@app.route('/film-recommendations')
def film_recommendations_page():
    """Film recommendations page."""
    return render_template_string(FILM_RECOMMENDATIONS_TEMPLATE)


@app.route('/admin')
def admin_page():
    """Admin settings page."""
    return render_template_string(ADMIN_TEMPLATE)


# API Routes
@app.route('/api/settings', methods=['GET'])
def get_settings():
    """Get current settings."""
    return jsonify(settings.to_dict())


@app.route('/api/settings', methods=['POST'])
def save_settings():
    """Save settings."""
    try:
        data = request.json
        settings.update_from_dict(data)
        settings.save_to_file()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/test-connection', methods=['GET'])
def test_connection():
    """Test Jellyfin connection."""
    try:
        smart_app.connect_jellyfin()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get application statistics."""
    try:
        smart_app.load_cached_features()
        stats = smart_app.show_stats()
        stats['songs_in_engine'] = smart_app.engine.get_song_count()
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/search', methods=['GET'])
def search_songs():
    """Search for songs."""
    try:
        query = request.args.get('q', '')
        if not query:
            return jsonify([])
        
        results = smart_app.search_songs(query)
        return jsonify(results)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/analyze', methods=['POST'])
def start_analysis():
    """Start library analysis."""
    try:
        data = request.json or {}
        limit = data.get('limit')
        
        # Run analysis in background thread
        def run_analysis():
            def progress_callback(message, progress):
                socketio.emit('analysis_progress', {
                    'message': message,
                    'progress': progress
                })
            
            try:
                smart_app.load_cached_features()
                result = smart_app.analyze_library(limit=limit, progress_callback=progress_callback)
                socketio.emit('analysis_progress', {
                    'message': f"Complete! Analyzed {result['analyzed']} songs",
                    'progress': 100
                })
            except Exception as e:
                socketio.emit('analysis_error', {'error': str(e)})
        
        thread = threading.Thread(target=run_analysis)
        thread.daemon = True
        thread.start()
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/create-playlist', methods=['POST'])
def create_playlist():
    """Create a smart playlist."""
    try:
        data = request.json
        name = data.get('name')
        seed_ids = data.get('seed_ids', [])
        length = data.get('length', 50)
        strategy = data.get('strategy', 'balanced')
        
        if not name or not seed_ids:
            return jsonify({'success': False, 'error': 'Name and seed songs required'}), 400
        
        smart_app.load_cached_features()
        playlist = smart_app.create_playlist(
            name=name,
            seed_song_ids=seed_ids,
            length=length,
            strategy=strategy,
            create_in_jellyfin=True
        )
        
        return jsonify({'success': True, 'song_count': len(playlist)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/dashboard', methods=['GET'])
def get_dashboard_data():
    """Get complete dashboard data."""
    try:
        data = smart_app.dashboard.get_complete_dashboard_data()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/standard-playlists', methods=['GET'])
def get_standard_playlists():
    """Get list of available standard playlists."""
    try:
        if not smart_app.standard_playlists:
            if not smart_app.jellyfin:
                smart_app.connect_jellyfin()
            smart_app.standard_playlists = StandardPlaylistGenerator(
                smart_app.engine,
                smart_app.db,
                smart_app.jellyfin
            )
        
        playlists = {
            'gentle_classical_work': 'Gentle Classical Music for Work',
            'gym_mix': 'High-Energy Gym Mix',
            'early_morning': 'Early Morning Vibes',
            'sunday_mornings': 'Relaxed Sunday Mornings',
            'sing_along': 'Sing-Along Favorites',
            'rediscover': 'Rediscover Old Favorites'
        }
        return jsonify(playlists)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/standard-playlists/generate', methods=['POST'])
def generate_standard_playlist():
    """Generate a standard playlist."""
    try:
        data = request.json
        playlist_type = data.get('type')
        length = data.get('length', 50)
        
        if not playlist_type:
            return jsonify({'success': False, 'error': 'Playlist type required'}), 400
        
        # Load cached features
        cached_count = smart_app.load_cached_features()
        
        # Check if we have any songs in the engine
        if smart_app.engine.get_song_count() == 0:
            return jsonify({
                'success': False,
                'error': 'No songs available. Please analyze your library first by going to Library Analysis.'
            }), 400
        
        if not smart_app.standard_playlists:
            if not smart_app.jellyfin:
                smart_app.connect_jellyfin()
            smart_app.standard_playlists = StandardPlaylistGenerator(
                smart_app.engine,
                smart_app.db,
                smart_app.jellyfin
            )
        
        generators = smart_app.standard_playlists.get_all_standard_playlists()
        if playlist_type not in generators:
            return jsonify({'success': False, 'error': 'Invalid playlist type'}), 400
        
        generator_func = generators[playlist_type]
        song_ids = generator_func(length=length)
        
        # Check if we got any songs
        if not song_ids or len(song_ids) == 0:
            return jsonify({
                'success': False,
                'error': 'Could not generate playlist. Your library may not have enough songs matching the criteria for this playlist type.'
            }), 400
        
        # Create playlist in Jellyfin
        playlist_names = {
            'gentle_classical_work': 'Gentle Classical Work',
            'gym_mix': 'Gym Mix',
            'early_morning': 'Early Morning',
            'sunday_mornings': 'Sunday Mornings',
            'sing_along': 'Sing Along',
            'rediscover': 'Rediscover'
        }
        
        playlist_name = playlist_names.get(playlist_type, playlist_type.replace('_', ' ').title())
        playlist_id = smart_app.jellyfin.create_playlist(playlist_name, song_ids)
        smart_app.db.save_playlist(playlist_name, [], song_ids, playlist_id)
        
        return jsonify({'success': True, 'song_count': len(song_ids), 'playlist_id': playlist_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/recommendations', methods=['GET'])
def get_ai_recommendations():
    """Get AI-powered recommendations."""
    try:
        if not smart_app.ai_recommendations:
            return jsonify({'error': 'AI recommendations not configured'}), 400
        
        limit = request.args.get('limit', 10, type=int)
        days = request.args.get('days', 30, type=int)
        
        recommendations = smart_app.ai_recommendations.get_recommendations(
            limit=limit,
            context_days=days
        )
        
        return jsonify(recommendations)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/recommendations/saved', methods=['GET'])
def get_saved_recommendations():
    """Get saved recommendations."""
    try:
        if not smart_app.ai_recommendations:
            return jsonify({'error': 'AI recommendations not configured'}), 400
        
        status = request.args.get('status')
        recommendations = smart_app.ai_recommendations.get_saved_recommendations(status=status)
        
        return jsonify(recommendations)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/listening-history/record', methods=['POST'])
def record_play():
    """Record a song play."""
    try:
        data = request.json
        song_id = data.get('song_id')
        
        if not song_id:
            return jsonify({'success': False, 'error': 'Song ID required'}), 400
        
        smart_app.history.record_play(
            song_id=song_id,
            play_duration=data.get('play_duration'),
            completed=data.get('completed', True),
            source=data.get('source', 'manual')
        )
        
        # Update MQTT if enabled
        if smart_app.mqtt_publisher and smart_app.mqtt_publisher.connected:
            smart_app.mqtt_publisher.publish_all_stats()
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/film-recommendations', methods=['GET'])
def get_film_recommendations():
    """Get film recommendations by genre."""
    try:
        # Ensure Jellyfin is connected and film service is initialized
        if not smart_app.jellyfin:
            smart_app.connect_jellyfin()
        
        if not smart_app.film_service:
            smart_app.film_service = FilmRecommendationService(smart_app.jellyfin)
        
        # Get recommendations for all genres
        recommendations = smart_app.film_service.get_all_genre_recommendations(
            limit_per_genre=20
        )
        
        # Get summary stats
        stats = smart_app.film_service.get_summary_stats()
        
        return jsonify({
            'recommendations': recommendations,
            'stats': stats
        })
    except Exception as e:
        return jsonify({'error': str(e), 'recommendations': {}, 'stats': {}}), 500


@app.route('/api/film-recommendations/<genre>', methods=['GET'])
def get_film_recommendations_by_genre(genre):
    """Get film recommendations for a specific genre."""
    try:
        # Ensure Jellyfin is connected and film service is initialized
        if not smart_app.jellyfin:
            smart_app.connect_jellyfin()
        
        if not smart_app.film_service:
            smart_app.film_service = FilmRecommendationService(smart_app.jellyfin)
        
        limit = request.args.get('limit', 20, type=int)
        
        recommendations = smart_app.film_service.get_recommendations_by_genre(
            genre=genre,
            limit=limit
        )
        
        return jsonify(recommendations)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# SocketIO Events
@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    print('Client connected')


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    print('Client disconnected')


# CLI Commands (preserved for backward compatibility)
@click.group()
def cli():
    """Jellyfin Smart Playlists - AI-powered playlist generation."""
    pass


@cli.command()
@click.option('--host', default='0.0.0.0', help='Host to bind to')
@click.option('--port', default=5000, help='Port to bind to')
@click.option('--debug', is_flag=True, help='Enable debug mode')
def web(host, port, debug):
    """Start the web UI server."""
    console.print(f"[green]Starting web server on {host}:{port}[/green]")
    console.print(f"[blue]Open http://localhost:{port} in your browser[/blue]")
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)


@cli.command()
@click.option('--limit', type=int, help='Limit number of songs to analyze')
def analyze(limit):
    """Analyze music library and extract audio features."""
    app_instance = SmartPlaylistApp()
    app_instance.load_cached_features()
    app_instance.analyze_library(limit=limit)


@cli.command()
@click.argument('query')
def search(query):
    """Search for songs in Jellyfin library."""
    app_instance = SmartPlaylistApp()
    app_instance.connect_jellyfin()
    
    results = app_instance.search_songs(query)
    
    if not results:
        console.print("[yellow]No results found[/yellow]")
        return
    
    table = Table(title=f"Search Results for '{query}'")
    table.add_column("ID", style="dim")
    table.add_column("Title", style="cyan")
    table.add_column("Artist", style="green")
    table.add_column("Album", style="blue")
    
    for song in results[:20]:
        table.add_row(
            song['Id'],
            song.get('Name', 'Unknown'),
            ', '.join(song.get('Artists', [])),
            song.get('Album', 'Unknown')
        )
    
    console.print(table)


@cli.command()
@click.option('--name', prompt='Playlist name', help='Name for the playlist')
@click.option('--seeds', prompt='Seed song IDs (comma-separated)', help='Seed song IDs')
@click.option('--length', default=50, help='Playlist length')
@click.option('--strategy', 
              type=click.Choice(['similar', 'balanced', 'exploratory', 'gradual']),
              default='balanced',
              help='Generation strategy')
def create(name, seeds, length, strategy):
    """Create a smart playlist from seed songs."""
    app_instance = SmartPlaylistApp()
    app_instance.load_cached_features()
    app_instance.connect_jellyfin()
    
    seed_ids = [s.strip() for s in seeds.split(',')]
    
    try:
        playlist = app_instance.create_playlist(
            name,
            seed_ids,
            length=length,
            strategy=strategy
        )
        
        console.print(f"[green]✓[/green] Playlist created successfully!")
        console.print(f"Total songs: {len(playlist)}")
        
    except Exception as e:
        console.print(f"[red]✗[/red] Failed to create playlist: {e}")


@cli.command()
def stats():
    """Show application statistics."""
    app_instance = SmartPlaylistApp()
    app_instance.load_cached_features()
    app_instance.show_stats()


if __name__ == '__main__':
    # If no arguments provided, start web UI by default
    if len(sys.argv) == 1:
        console.print("[green]Starting Jellyfin Smart Playlists Web UI...[/green]")
        console.print("[blue]Open http://localhost:5000 in your browser[/blue]")
        console.print("[yellow]Press Ctrl+C to stop[/yellow]\n")
        socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)
    else:
        cli()
