"""MQTT integration for Home Assistant."""

import json
from typing import Dict, Any, Optional
import threading
import time

try:
    import paho.mqtt.client as mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False

from src.config import settings
from src.listening_history import ListeningHistoryTracker


class MQTTPublisher:
    """Publish listening statistics to MQTT for Home Assistant."""
    
    def __init__(
        self,
        history_tracker: ListeningHistoryTracker,
        broker_host: Optional[str] = None,
        broker_port: int = 1883,
        username: Optional[str] = None,
        password: Optional[str] = None,
        topic_prefix: str = "jellyfin_playlists"
    ):
        if not MQTT_AVAILABLE:
            raise ImportError("paho-mqtt is required for MQTT integration. Install with: pip install paho-mqtt")
        
        self.history = history_tracker
        self.broker_host = broker_host or getattr(settings, 'mqtt_broker_host', 'localhost')
        self.broker_port = broker_port
        self.username = username or getattr(settings, 'mqtt_username', None)
        self.password = password or getattr(settings, 'mqtt_password', None)
        self.topic_prefix = topic_prefix
        
        self.client = None
        self.connected = False
        self._stop_event = threading.Event()
        self._publish_thread = None
    
    def connect(self):
        """Connect to MQTT broker."""
        self.client = mqtt.Client(client_id="jellyfin_smart_playlists")
        
        if self.username and self.password:
            self.client.username_pw_set(self.username, self.password)
        
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        
        try:
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_start()
            return True
        except Exception as e:
            print(f"Failed to connect to MQTT broker: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from MQTT broker."""
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
            self.connected = False
    
    def _on_connect(self, client, userdata, flags, rc):
        """Callback for when connected to MQTT broker."""
        if rc == 0:
            self.connected = True
            print("Connected to MQTT broker")
            # Publish initial state
            self.publish_all_stats()
        else:
            print(f"Failed to connect to MQTT broker with code: {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """Callback for when disconnected from MQTT broker."""
        self.connected = False
        if rc != 0:
            print(f"Unexpected MQTT disconnection: {rc}")
    
    def publish(self, topic: str, payload: Any, retain: bool = True):
        """
        Publish a message to MQTT.
        
        Args:
            topic: MQTT topic (will be prefixed)
            payload: Message payload (will be JSON encoded if dict)
            retain: Whether to retain the message
        """
        if not self.connected:
            return False
        
        full_topic = f"{self.topic_prefix}/{topic}"
        
        if isinstance(payload, dict):
            payload = json.dumps(payload)
        
        try:
            self.client.publish(full_topic, payload, qos=1, retain=retain)
            return True
        except Exception as e:
            print(f"Failed to publish to MQTT: {e}")
            return False
    
    def publish_listening_stats(self, days: Optional[int] = None):
        """Publish listening statistics."""
        stats = self.history.get_listening_stats(days=days)
        
        # Publish overall stats
        self.publish("stats/total_plays", stats['total_plays'])
        self.publish("stats/unique_songs", stats['unique_songs'])
        self.publish("stats/total_hours", round(stats['total_duration_hours'], 2))
        self.publish("stats/avg_plays_per_day", stats['avg_plays_per_day'])
        
        # Publish full stats as JSON
        self.publish("stats/summary", stats)
    
    def publish_most_played_songs(self, days: Optional[int] = None, limit: int = 10):
        """Publish most played songs."""
        songs = self.history.get_most_played_songs(days=days, limit=limit)
        
        # Publish as JSON array
        self.publish("most_played/songs", songs)
        
        # Publish top song separately for easy access
        if songs:
            top_song = songs[0]
            self.publish("most_played/top_song", {
                'title': top_song['title'],
                'artist': top_song['artist'],
                'play_count': top_song['play_count']
            })
    
    def publish_most_played_artists(self, days: Optional[int] = None, limit: int = 10):
        """Publish most played artists."""
        artists = self.history.get_most_played_artists(days=days, limit=limit)
        
        # Publish as JSON array
        self.publish("most_played/artists", artists)
        
        # Publish top artist separately
        if artists:
            top_artist = artists[0]
            self.publish("most_played/top_artist", {
                'artist': top_artist['artist'],
                'play_count': top_artist['play_count'],
                'unique_songs': top_artist['unique_songs']
            })
    
    def publish_recent_plays(self, days: int = 7, limit: int = 20):
        """Publish recent plays."""
        plays = self.history.get_recent_plays(days=days, limit=limit)
        
        # Publish as JSON array
        self.publish("recent_plays", plays)
        
        # Publish last played song
        if plays:
            last_play = plays[0]
            self.publish("last_played", {
                'title': last_play['title'],
                'artist': last_play['artist'],
                'played_at': last_play['played_at']
            })
    
    def publish_listening_trends(self, days: int = 30):
        """Publish listening trends."""
        trends = self.history.get_listening_trends(days=days)
        self.publish("trends/daily", trends)
    
    def publish_all_stats(self):
        """Publish all statistics."""
        # Overall stats
        self.publish_listening_stats(days=None)  # All time
        self.publish_listening_stats(days=30)    # Last 30 days
        self.publish_listening_stats(days=7)     # Last 7 days
        
        # Most played
        self.publish_most_played_songs(days=None, limit=10)
        self.publish_most_played_songs(days=30, limit=10)
        self.publish_most_played_artists(days=None, limit=10)
        self.publish_most_played_artists(days=30, limit=10)
        
        # Recent activity
        self.publish_recent_plays(days=7, limit=20)
        
        # Trends
        self.publish_listening_trends(days=30)
    
    def start_auto_publish(self, interval_seconds: int = 300):
        """
        Start automatic publishing of stats at regular intervals.
        
        Args:
            interval_seconds: Interval between publishes (default 5 minutes)
        """
        if self._publish_thread and self._publish_thread.is_alive():
            return
        
        self._stop_event.clear()
        self._publish_thread = threading.Thread(
            target=self._auto_publish_loop,
            args=(interval_seconds,),
            daemon=True
        )
        self._publish_thread.start()
    
    def stop_auto_publish(self):
        """Stop automatic publishing."""
        self._stop_event.set()
        if self._publish_thread:
            self._publish_thread.join(timeout=5)
    
    def _auto_publish_loop(self, interval_seconds: int):
        """Auto-publish loop."""
        while not self._stop_event.is_set():
            if self.connected:
                try:
                    self.publish_all_stats()
                except Exception as e:
                    print(f"Error publishing stats: {e}")
            
            # Wait for interval or stop event
            self._stop_event.wait(interval_seconds)
    
    def publish_now_playing(self, song_info: Dict[str, Any]):
        """
        Publish currently playing song.
        
        Args:
            song_info: Dictionary with song information
        """
        self.publish("now_playing", song_info, retain=False)
    
    def create_homeassistant_discovery(self):
        """
        Publish Home Assistant MQTT discovery messages.
        
        This allows Home Assistant to automatically discover sensors.
        """
        if not self.connected:
            return
        
        base_config = {
            "availability_topic": f"{self.topic_prefix}/status",
            "device": {
                "identifiers": ["jellyfin_smart_playlists"],
                "name": "Jellyfin Smart Playlists",
                "model": "Smart Playlist Generator",
                "manufacturer": "Custom"
            }
        }
        
        # Define sensors
        sensors = [
            {
                "name": "Total Plays",
                "unique_id": "jellyfin_total_plays",
                "state_topic": f"{self.topic_prefix}/stats/total_plays",
                "icon": "mdi:music-note"
            },
            {
                "name": "Unique Songs",
                "unique_id": "jellyfin_unique_songs",
                "state_topic": f"{self.topic_prefix}/stats/unique_songs",
                "icon": "mdi:music-box-multiple"
            },
            {
                "name": "Total Listening Hours",
                "unique_id": "jellyfin_total_hours",
                "state_topic": f"{self.topic_prefix}/stats/total_hours",
                "unit_of_measurement": "h",
                "icon": "mdi:clock"
            },
            {
                "name": "Average Plays Per Day",
                "unique_id": "jellyfin_avg_plays",
                "state_topic": f"{self.topic_prefix}/stats/avg_plays_per_day",
                "icon": "mdi:chart-line"
            },
            {
                "name": "Top Song",
                "unique_id": "jellyfin_top_song",
                "state_topic": f"{self.topic_prefix}/most_played/top_song",
                "value_template": "{{ value_json.title }} - {{ value_json.artist }}",
                "icon": "mdi:star"
            },
            {
                "name": "Top Artist",
                "unique_id": "jellyfin_top_artist",
                "state_topic": f"{self.topic_prefix}/most_played/top_artist",
                "value_template": "{{ value_json.artist }}",
                "icon": "mdi:account-music"
            },
            {
                "name": "Last Played",
                "unique_id": "jellyfin_last_played",
                "state_topic": f"{self.topic_prefix}/last_played",
                "value_template": "{{ value_json.title }} - {{ value_json.artist }}",
                "icon": "mdi:music-note-play"
            }
        ]
        
        # Publish discovery messages
        for sensor in sensors:
            config = {**base_config, **sensor}
            topic = f"homeassistant/sensor/jellyfin_playlists/{sensor['unique_id']}/config"
            self.client.publish(topic, json.dumps(config), qos=1, retain=True)
        
        # Publish availability
        self.publish("status", "online", retain=True)
