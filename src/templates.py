"""HTML templates for the web UI."""

# Import templates from main.py BASE_TEMPLATE
# This file contains additional templates for the web UI

# Dashboard Template
DASHBOARD_TEMPLATE = """
{% extends "base.html" %}
{% block content %}
<h2>Dashboard</h2>
<p style="margin: 20px 0; color: #6c757d;">
    View your listening statistics and trends.
</p>

<div id="loading" style="text-align: center; padding: 40px;">
    <p>Loading dashboard data...</p>
</div>

<div id="dashboard-content" style="display: none;">
    <!-- Overview Stats -->
    <h3 style="margin: 30px 0 20px 0;">Overview</h3>
    <div class="stats-grid">
        <div class="stat-card">
            <h3 id="total-plays">-</h3>
            <p>Total Plays</p>
        </div>
        <div class="stat-card">
            <h3 id="unique-songs">-</h3>
            <p>Unique Songs</p>
        </div>
        <div class="stat-card">
            <h3 id="total-hours">-</h3>
            <p>Hours Listened</p>
        </div>
        <div class="stat-card">
            <h3 id="avg-plays">-</h3>
            <p>Avg Plays/Day</p>
        </div>
    </div>

    <!-- Top Songs -->
    <h3 style="margin: 30px 0 20px 0;">Top Songs (Last 30 Days)</h3>
    <ul id="top-songs" class="song-list"></ul>

    <!-- Top Artists -->
    <h3 style="margin: 30px 0 20px 0;">Top Artists (Last 30 Days)</h3>
    <ul id="top-artists" class="song-list"></ul>

    <!-- Recent Activity -->
    <h3 style="margin: 30px 0 20px 0;">Recent Activity</h3>
    <ul id="recent-activity" class="song-list"></ul>
</div>

<script>
    // Load dashboard data
    fetch('/api/dashboard')
        .then(response => response.json())
        .then(data => {
            document.getElementById('loading').style.display = 'none';
            document.getElementById('dashboard-content').style.display = 'block';
            
            // Overview stats
            const stats = data.overview.last_30_days;
            document.getElementById('total-plays').textContent = stats.total_plays;
            document.getElementById('unique-songs').textContent = stats.unique_songs;
            document.getElementById('total-hours').textContent = Math.round(stats.total_duration_hours);
            document.getElementById('avg-plays').textContent = stats.avg_plays_per_day;
            
            // Top songs
            const topSongsList = document.getElementById('top-songs');
            data.top_content_30_days.songs.slice(0, 10).forEach(song => {
                const li = document.createElement('li');
                li.className = 'song-item';
                li.innerHTML = `
                    <div class="song-info">
                        <div class="song-title">${escapeHtml(song.title)}</div>
                        <div class="song-artist">${escapeHtml(song.artist)}</div>
                    </div>
                    <div style="color: #667eea; font-weight: 600;">${song.play_count} plays</div>
                `;
                topSongsList.appendChild(li);
            });
            
            // Top artists
            const topArtistsList = document.getElementById('top-artists');
            data.top_content_30_days.artists.slice(0, 10).forEach(artist => {
                const li = document.createElement('li');
                li.className = 'song-item';
                li.innerHTML = `
                    <div class="song-info">
                        <div class="song-title">${escapeHtml(artist.artist)}</div>
                        <div class="song-artist">${artist.unique_songs} songs</div>
                    </div>
                    <div style="color: #667eea; font-weight: 600;">${artist.play_count} plays</div>
                `;
                topArtistsList.appendChild(li);
            });
            
            // Recent activity
            const recentList = document.getElementById('recent-activity');
            data.recent_activity.slice(0, 20).forEach(play => {
                const li = document.createElement('li');
                li.className = 'song-item';
                const playedAt = new Date(play.played_at).toLocaleString();
                li.innerHTML = `
                    <div class="song-info">
                        <div class="song-title">${escapeHtml(play.title)}</div>
                        <div class="song-artist">${escapeHtml(play.artist)} • ${playedAt}</div>
                    </div>
                `;
                recentList.appendChild(li);
            });
        })
        .catch(error => {
            document.getElementById('loading').innerHTML = '<p style="color: red;">Error loading dashboard: ' + error + '</p>';
        });
    
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text || '';
        return div.innerHTML;
    }
</script>
{% endblock %}
"""

# Standard Playlists Template
STANDARD_PLAYLISTS_TEMPLATE = """
{% extends "base.html" %}
{% block content %}
<h2>Standard Playlists</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Generate predefined playlists based on mood, activity, or style.
</p>

<div id="alert-container"></div>

<div class="stats-grid" style="grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));">
    <div class="stat-card" style="cursor: pointer;" onclick="generatePlaylist('gentle_classical_work')">
        <h3>🎻</h3>
        <p style="font-size: 1.2em; font-weight: 600;">Gentle Classical Work</p>
        <p style="font-size: 0.9em; opacity: 0.8;">Calm classical music for focus</p>
    </div>
    
    <div class="stat-card" style="cursor: pointer;" onclick="generatePlaylist('gym_mix')">
        <h3>💪</h3>
        <p style="font-size: 1.2em; font-weight: 600;">Gym Mix</p>
        <p style="font-size: 0.9em; opacity: 0.8;">High-energy workout music</p>
    </div>
    
    <div class="stat-card" style="cursor: pointer;" onclick="generatePlaylist('early_morning')">
        <h3>🌅</h3>
        <p style="font-size: 1.2em; font-weight: 600;">Early Morning</p>
        <p style="font-size: 0.9em; opacity: 0.8;">Gentle wake-up vibes</p>
    </div>
    
    <div class="stat-card" style="cursor: pointer;" onclick="generatePlaylist('sunday_mornings')">
        <h3>☕</h3>
        <p style="font-size: 1.2em; font-weight: 600;">Sunday Mornings</p>
        <p style="font-size: 0.9em; opacity: 0.8;">Relaxed weekend vibes</p>
    </div>
    
    <div class="stat-card" style="cursor: pointer;" onclick="generatePlaylist('sing_along')">
        <h3>🎤</h3>
        <p style="font-size: 1.2em; font-weight: 600;">Sing Along</p>
        <p style="font-size: 0.9em; opacity: 0.8;">Your favorite sing-along hits</p>
    </div>
    
    <div class="stat-card" style="cursor: pointer;" onclick="generatePlaylist('rediscover')">
        <h3>🔄</h3>
        <p style="font-size: 1.2em; font-weight: 600;">Rediscover</p>
        <p style="font-size: 0.9em; opacity: 0.8;">Old favorites you haven't heard lately</p>
    </div>
</div>

<script>
    function generatePlaylist(type) {
        showAlert('Generating playlist...', 'info');
        
        fetch('/api/standard-playlists/generate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({type: type, length: 50})
        })
        .then(response => response.json())
        .then(result => {
            if (result.success) {
                showAlert('Playlist created successfully with ' + result.song_count + ' songs!', 'success');
            } else {
                showAlert('Error: ' + result.error, 'error');
            }
        })
        .catch(error => {
            showAlert('Error creating playlist: ' + error, 'error');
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
"""

# AI Recommendations Template
RECOMMENDATIONS_TEMPLATE = """
{% extends "base.html" %}
{% block content %}
<h2>AI Recommendations</h2>
<p style="margin: 20px 0; color: #6c757d;">
    Get personalized music recommendations based on your listening history.
</p>

<div id="alert-container"></div>

<div style="margin: 30px 0;">
    <button class="btn btn-primary" onclick="getRecommendations()">Get New Recommendations</button>
</div>

<div id="loading" style="display: none; text-align: center; padding: 40px;">
    <p>Generating recommendations...</p>
</div>

<div id="recommendations-container"></div>

<script>
    function getRecommendations() {
        document.getElementById('loading').style.display = 'block';
        document.getElementById('recommendations-container').innerHTML = '';
        
        fetch('/api/recommendations?limit=10&days=30')
            .then(response => response.json())
            .then(recommendations => {
                document.getElementById('loading').style.display = 'none';
                
                if (recommendations.error) {
                    showAlert('Error: ' + recommendations.error, 'error');
                    return;
                }
                
                if (recommendations.length === 0) {
                    showAlert('No recommendations available. Make sure you have listening history and AI API key configured.', 'info');
                    return;
                }
                
                const container = document.getElementById('recommendations-container');
                recommendations.forEach(rec => {
                    const card = document.createElement('div');
                    card.className = 'song-item';
                    card.style.marginBottom = '15px';
                    card.innerHTML = `
                        <div class="song-info">
                            <div class="song-title">${escapeHtml(rec.title)}</div>
                            <div class="song-artist">${escapeHtml(rec.artist)}${rec.album ? ' • ' + escapeHtml(rec.album) : ''}</div>
                            <div style="margin-top: 8px; color: #6c757d; font-size: 0.9em;">${escapeHtml(rec.reason)}</div>
                        </div>
                    `;
                    container.appendChild(card);
                });
                
                showAlert('Generated ' + recommendations.length + ' recommendations!', 'success');
            })
            .catch(error => {
                document.getElementById('loading').style.display = 'none';
                showAlert('Error getting recommendations: ' + error, 'error');
            });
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
</script>
{% endblock %}
"""

# Film Recommendations Template
FILM_RECOMMENDATIONS_TEMPLATE = """
{% extends "base.html" %}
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
"""

# Admin Settings Template
ADMIN_TEMPLATE = """
{% extends "base.html" %}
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
"""
