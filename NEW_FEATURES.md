# New Features Documentation

This document describes the new features added to the Jellyfin Smart Playlists system.

## Table of Contents

1. [Standard Playlists](#standard-playlists)
2. [Listening History Tracking](#listening-history-tracking)
3. [Dashboard](#dashboard)
4. [AI-Powered Recommendations](#ai-powered-recommendations)
5. [MQTT Integration for Home Assistant](#mqtt-integration-for-home-assistant)
6. [Configuration](#configuration)

---

## Standard Playlists

Automatically generate playlists based on predefined criteria and moods.

### Available Playlists

#### 1. Gentle Classical Work
- **Purpose**: Background music for focused work
- **Characteristics**: 
  - Classical music
  - Low tempo (60-100 BPM)
  - Low energy
  - Calm and non-distracting

#### 2. Gym Mix
- **Purpose**: High-energy workout music
- **Characteristics**:
  - High tempo (120-180 BPM)
  - High energy (>0.7)
  - Strong beat

#### 3. Early Morning
- **Purpose**: Gentle wake-up music
- **Characteristics**:
  - Moderate tempo (80-110 BPM)
  - Moderate energy (0.4-0.7)
  - Uplifting but calm

#### 4. Sunday Mornings
- **Purpose**: Relaxed weekend vibes
- **Characteristics**:
  - Slow to moderate tempo (70-100 BPM)
  - Low to moderate energy
  - Mellow, acoustic-friendly

#### 5. Sing Along
- **Purpose**: Popular songs you know and love
- **Characteristics**:
  - Songs with high play counts
  - Moderate to high energy
  - Clear vocals

#### 6. Rediscover
- **Purpose**: Rediscover old favorites
- **Characteristics**:
  - Songs not played in 90+ days
  - Similar to recently played favorites
  - Based on your listening patterns

### Usage

#### Web UI
1. Navigate to "Standard Playlists" in the menu
2. Click on any playlist card to generate it
3. The playlist will be created in your Jellyfin library

#### API
```bash
curl -X POST http://localhost:5000/api/standard-playlists/generate \
  -H "Content-Type: application/json" \
  -d '{"type": "rediscover", "length": 50}'
```

---

## Listening History Tracking

Track and analyze your music listening patterns over time.

### Features

- **Play Recording**: Automatically or manually record song plays
- **Statistics**: View total plays, unique songs, listening time
- **Trends**: Analyze listening patterns over time
- **Time Distribution**: See when you listen most (by hour/day)

### Recording Plays

#### Manual Recording (API)
```bash
curl -X POST http://localhost:5000/api/listening-history/record \
  -H "Content-Type: application/json" \
  -d '{
    "song_id": "abc123",
    "play_duration": 180,
    "completed": true,
    "source": "manual"
  }'
```

#### Programmatic Usage
```python
from src.listening_history import ListeningHistoryTracker
from src.database import Database

db = Database()
tracker = ListeningHistoryTracker(db)

# Record a play
tracker.record_play(
    song_id="abc123",
    play_duration=180,
    completed=True,
    source="jellyfin"
)

# Get statistics
stats = tracker.get_listening_stats(days=30)
print(f"Total plays: {stats['total_plays']}")
print(f"Unique songs: {stats['unique_songs']}")
print(f"Hours listened: {stats['total_duration_hours']}")
```

---

## Dashboard

Comprehensive visualization of your listening statistics and trends.

### Features

- **Overview Statistics**: Total plays, unique songs, listening hours
- **Top Content**: Most played songs and artists
- **Recent Activity**: Your recent listening history
- **Time-based Filtering**: View stats for all-time, 30 days, or 7 days

### Accessing the Dashboard

#### Web UI
Navigate to "Dashboard" in the menu to view your statistics.

#### API
```bash
# Get complete dashboard data
curl http://localhost:5000/api/dashboard
```

### Dashboard Data Structure

```json
{
  "overview": {
    "all_time": {
      "total_plays": 1234,
      "unique_songs": 567,
      "total_duration_hours": 89.5,
      "avg_plays_per_day": 12.3
    },
    "last_30_days": { ... },
    "last_7_days": { ... }
  },
  "top_content_30_days": {
    "songs": [...],
    "artists": [...]
  },
  "recent_activity": [...],
  "trends": {...}
}
```

---

## AI-Powered Recommendations

Get personalized music recommendations using Claude or OpenAI based on your listening history.

### Setup

1. **Get an API Key**:
   - **Claude**: Get from [Anthropic Console](https://console.anthropic.com/)
   - **OpenAI**: Get from [OpenAI Platform](https://platform.openai.com/)

2. **Configure in `.env`**:
```bash
# For Claude
JELLYFIN_CLAUDE_API_KEY=your_claude_api_key_here
JELLYFIN_AI_PROVIDER=claude

# OR for OpenAI
JELLYFIN_OPENAI_API_KEY=your_openai_api_key_here
JELLYFIN_AI_PROVIDER=openai
```

### Features

- **Context-Aware**: Analyzes your listening history
- **Personalized**: Based on your most played songs and artists
- **Discovery**: Recommends songs not in your library
- **Explanations**: Each recommendation includes reasoning

### Usage

#### Web UI
1. Navigate to "AI Recommendations"
2. Click "Get New Recommendations"
3. View personalized suggestions with explanations

#### API
```bash
# Get recommendations
curl "http://localhost:5000/api/recommendations?limit=10&days=30"
```

#### Programmatic Usage
```python
from src.ai_recommendations import AIRecommendationService
from src.database import Database
from src.listening_history import ListeningHistoryTracker

db = Database()
history = ListeningHistoryTracker(db)

service = AIRecommendationService(
    db=db,
    history_tracker=history,
    api_provider='claude',
    api_key='your_api_key'
)

# Get recommendations
recommendations = service.get_recommendations(limit=10, context_days=30)

for rec in recommendations:
    print(f"{rec['title']} by {rec['artist']}")
    print(f"Reason: {rec['reason']}\n")
```

---

## MQTT Integration for Home Assistant

Share your listening statistics with Home Assistant via MQTT.

### Setup

1. **Install MQTT Broker** (if not already installed):
```bash
# Using Mosquitto
sudo apt-get install mosquitto mosquitto-clients
```

2. **Configure in `.env`**:
```bash
JELLYFIN_MQTT_ENABLED=true
JELLYFIN_MQTT_BROKER_HOST=localhost
JELLYFIN_MQTT_BROKER_PORT=1883
JELLYFIN_MQTT_USERNAME=your_username  # Optional
JELLYFIN_MQTT_PASSWORD=your_password  # Optional
JELLYFIN_MQTT_TOPIC_PREFIX=jellyfin_playlists
JELLYFIN_MQTT_PUBLISH_INTERVAL=300  # 5 minutes
```

### Published Topics

The integration publishes to the following MQTT topics:

- `jellyfin_playlists/stats/total_plays` - Total number of plays
- `jellyfin_playlists/stats/unique_songs` - Number of unique songs
- `jellyfin_playlists/stats/total_hours` - Total listening hours
- `jellyfin_playlists/stats/avg_plays_per_day` - Average plays per day
- `jellyfin_playlists/most_played/songs` - Top songs (JSON array)
- `jellyfin_playlists/most_played/artists` - Top artists (JSON array)
- `jellyfin_playlists/most_played/top_song` - Current top song
- `jellyfin_playlists/most_played/top_artist` - Current top artist
- `jellyfin_playlists/recent_plays` - Recent plays (JSON array)
- `jellyfin_playlists/last_played` - Last played song
- `jellyfin_playlists/now_playing` - Currently playing song

### Home Assistant Auto-Discovery

The integration automatically creates Home Assistant sensors via MQTT discovery:

- **Total Plays** sensor
- **Unique Songs** sensor
- **Total Listening Hours** sensor
- **Average Plays Per Day** sensor
- **Top Song** sensor
- **Top Artist** sensor
- **Last Played** sensor

### Home Assistant Configuration

After enabling MQTT integration, sensors will automatically appear in Home Assistant. You can use them in automations, dashboards, etc.

#### Example Dashboard Card
```yaml
type: entities
title: Jellyfin Music Stats
entities:
  - entity: sensor.jellyfin_total_plays
  - entity: sensor.jellyfin_unique_songs
  - entity: sensor.jellyfin_total_listening_hours
  - entity: sensor.jellyfin_top_song
  - entity: sensor.jellyfin_top_artist
  - entity: sensor.jellyfin_last_played
```

#### Example Automation
```yaml
automation:
  - alias: "Notify on milestone plays"
    trigger:
      - platform: state
        entity_id: sensor.jellyfin_total_plays
    condition:
      - condition: template
        value_template: "{{ trigger.to_state.state | int % 1000 == 0 }}"
    action:
      - service: notify.mobile_app
        data:
          message: "Congratulations! You've reached {{ trigger.to_state.state }} total plays!"
```

### Programmatic Usage

```python
from src.mqtt_integration import MQTTPublisher
from src.listening_history import ListeningHistoryTracker
from src.database import Database

db = Database()
history = ListeningHistoryTracker(db)

# Initialize MQTT publisher
mqtt = MQTTPublisher(
    history_tracker=history,
    broker_host='localhost',
    broker_port=1883,
    username='your_username',
    password='your_password'
)

# Connect and setup
if mqtt.connect():
    # Create Home Assistant discovery messages
    mqtt.create_homeassistant_discovery()
    
    # Publish all stats
    mqtt.publish_all_stats()
    
    # Start auto-publishing every 5 minutes
    mqtt.start_auto_publish(interval_seconds=300)
    
    # Publish now playing
    mqtt.publish_now_playing({
        'title': 'Song Title',
        'artist': 'Artist Name',
        'album': 'Album Name'
    })
```

---

## Configuration

### Environment Variables

All new features can be configured via environment variables in `.env`:

```bash
# AI Recommendations
JELLYFIN_CLAUDE_API_KEY=your_claude_api_key_here
JELLYFIN_OPENAI_API_KEY=your_openai_api_key_here
JELLYFIN_AI_PROVIDER=claude  # or openai

# MQTT Integration
JELLYFIN_MQTT_ENABLED=false
JELLYFIN_MQTT_BROKER_HOST=localhost
JELLYFIN_MQTT_BROKER_PORT=1883
JELLYFIN_MQTT_USERNAME=
JELLYFIN_MQTT_PASSWORD=
JELLYFIN_MQTT_TOPIC_PREFIX=jellyfin_playlists
JELLYFIN_MQTT_PUBLISH_INTERVAL=300
```

### Python Configuration

```python
from src.config import settings

# Access configuration
print(settings.claude_api_key)
print(settings.mqtt_enabled)
print(settings.mqtt_broker_host)

# Update configuration
settings.mqtt_enabled = True
settings.save_to_file()
```

---

## API Reference

### Standard Playlists

#### GET `/api/standard-playlists`
Get list of available standard playlists.

**Response:**
```json
{
  "gentle_classical_work": "Gentle Classical Music for Work",
  "gym_mix": "High-Energy Gym Mix",
  "early_morning": "Early Morning Vibes",
  "sunday_mornings": "Relaxed Sunday Mornings",
  "sing_along": "Sing-Along Favorites",
  "rediscover": "Rediscover Old Favorites"
}
```

#### POST `/api/standard-playlists/generate`
Generate a standard playlist.

**Request:**
```json
{
  "type": "rediscover",
  "length": 50
}
```

**Response:**
```json
{
  "success": true,
  "song_count": 50,
  "playlist_id": "abc123"
}
```

### Dashboard

#### GET `/api/dashboard`
Get complete dashboard data including stats, top content, and trends.

### AI Recommendations

#### GET `/api/recommendations`
Get AI-powered recommendations.

**Query Parameters:**
- `limit` (int): Number of recommendations (default: 10)
- `days` (int): Days of history to consider (default: 30)

**Response:**
```json
[
  {
    "title": "Song Title",
    "artist": "Artist Name",
    "album": "Album Name",
    "reason": "Similar to your favorite artist..."
  }
]
```

### Listening History

#### POST `/api/listening-history/record`
Record a song play.

**Request:**
```json
{
  "song_id": "abc123",
  "play_duration": 180,
  "completed": true,
  "source": "manual"
}
```

**Response:**
```json
{
  "success": true
}
```

---

## Troubleshooting

### AI Recommendations Not Working

1. **Check API Key**: Ensure your API key is correctly set in `.env`
2. **Check Provider**: Verify `JELLYFIN_AI_PROVIDER` matches your API key (claude/openai)
3. **Check Listening History**: AI needs listening history to generate recommendations
4. **Check Logs**: Look for error messages in the console

### MQTT Not Connecting

1. **Check Broker**: Ensure MQTT broker is running (`mosquitto -v`)
2. **Check Credentials**: Verify username/password if authentication is enabled
3. **Check Network**: Ensure broker is accessible from the application
4. **Check Logs**: Look for MQTT connection errors in the console

### Standard Playlists Empty

1. **Analyze Library**: Ensure your library has been analyzed
2. **Check Criteria**: Some playlists require specific song characteristics
3. **Check Listening History**: "Rediscover" playlist requires listening history
4. **Adjust Length**: Try generating with a smaller length

---

## Future Enhancements

Potential future improvements:

- **Genre Detection**: Automatic genre classification for better playlist generation
- **Collaborative Filtering**: Recommendations based on similar users
- **Playlist Scheduling**: Automatically generate playlists at specific times
- **Advanced Analytics**: More detailed listening insights and visualizations
- **Mobile App**: Dedicated mobile interface
- **Voice Control**: Integration with voice assistants
- **Social Features**: Share playlists and recommendations with friends

---

## Support

For issues, questions, or feature requests, please refer to the main README.md or open an issue on the project repository.
