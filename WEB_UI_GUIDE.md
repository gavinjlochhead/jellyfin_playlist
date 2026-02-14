# Jellyfin Smart Playlists - Web UI Guide

## Overview

The Jellyfin Smart Playlists application now includes a comprehensive web-based user interface built with Flask. This allows you to manage settings, analyze your library, and create playlists through an intuitive browser interface.

## Features

### 🎛️ Settings Management
- Configure Jellyfin connection (server URL, API key, or username/password)
- Adjust audio analysis parameters
- Customize playlist generation settings
- Fine-tune feature weights for similarity matching
- **No .env file required** - all settings are stored in `data/settings.json`

### 📊 Library Analysis
- Analyze your Jellyfin music library with real-time progress tracking
- Visual progress bar with detailed status updates
- Option to limit analysis for testing
- Automatic caching to avoid re-analyzing songs

### 🎵 Playlist Creation
- Search your library for seed songs
- Select multiple seed songs for playlist generation
- Choose from multiple generation strategies:
  - **Similar**: Stay close to seed songs
  - **Balanced**: Mix of similar and diverse (default)
  - **Exploratory**: More diverse selection
  - **Gradual**: Smooth transitions
- Customize playlist length
- Automatically creates playlist in Jellyfin

### 📈 Dashboard
- View statistics at a glance
- Track cached songs, playlists generated, and feedback entries
- Quick access to all features

## Getting Started

### Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

Or if using a virtual environment:
```bash
.venv/bin/pip install -r requirements.txt
```

### Running the Web UI

#### Default Mode (Web UI)
Simply run the main script without arguments:
```bash
python main.py
```

Or with virtual environment:
```bash
.venv/bin/python main.py
```

The web UI will start on `http://localhost:5000`

#### Custom Host/Port
Use the CLI command:
```bash
python main.py web --host 0.0.0.0 --port 8080
```

#### Debug Mode
```bash
python main.py web --debug
```

## Using the Web UI

### 1. Configure Settings

1. Navigate to the **Settings** page
2. Enter your Jellyfin server URL (e.g., `http://192.168.1.125:8096`)
3. Provide authentication:
   - **Recommended**: API Key (generate in Jellyfin Dashboard → API Keys)
   - **Alternative**: Username and Password
4. Adjust audio analysis and playlist generation settings as needed
5. Click **Save Settings**
6. Click **Test Connection** to verify your Jellyfin connection

### 2. Analyze Your Library

1. Navigate to the **Library Analysis** page
2. (Optional) Set a limit for testing (e.g., 100 songs)
3. Click **Start Analysis**
4. Watch the real-time progress bar and status updates
5. Analysis results are cached - subsequent runs will skip already-analyzed songs

### 3. Create a Playlist

1. Navigate to the **Create Playlist** page
2. Enter a name for your playlist
3. Search for seed songs using the search box
4. Click songs to add them as seeds (you can add multiple)
5. Choose your desired playlist length
6. Select a generation strategy
7. Click **Create Playlist**
8. The playlist will be created in your Jellyfin library

## Docker Deployment

The application is designed for easy Docker deployment with `main.py` as the single entry point.

### Dockerfile Example

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Copy application files
COPY requirements.txt .
COPY main.py .
COPY src/ ./src/

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Create data directory for persistent storage
RUN mkdir -p /app/data

# Expose port
EXPOSE 5000

# Run the web UI
CMD ["python", "main.py"]
```

### Docker Compose Example

```yaml
version: '3.8'

services:
  jellyfin-smart-playlists:
    build: .
    ports:
      - "5000:5000"
    volumes:
      - ./data:/app/data
    environment:
      - TZ=Europe/London
    restart: unless-stopped
```

### Building and Running

```bash
# Build the image
docker build -t jellyfin-smart-playlists .

# Run the container
docker run -d \
  -p 5000:5000 \
  -v $(pwd)/data:/app/data \
  --name jellyfin-smart-playlists \
  jellyfin-smart-playlists
```

## CLI Mode (Legacy)

The CLI commands are still available for automation and scripting:

```bash
# Analyze library
python main.py analyze --limit 100

# Search for songs
python main.py search "artist name"

# Create playlist
python main.py create --name "My Playlist" --seeds "id1,id2,id3"

# View statistics
python main.py stats
```

## Configuration Files

### Settings Storage
Settings are stored in `data/settings.json` instead of `.env`. The application will:
1. First try to load from `data/settings.json`
2. Fall back to `.env` if the JSON file doesn't exist
3. Use default values if neither exists

### Database
The SQLite database is stored in `data/jellyfin_playlists.db` (configurable in settings).

## API Endpoints

The web UI exposes several REST API endpoints:

- `GET /api/settings` - Get current settings
- `POST /api/settings` - Save settings
- `GET /api/test-connection` - Test Jellyfin connection
- `GET /api/stats` - Get application statistics
- `GET /api/search?q=query` - Search for songs
- `POST /api/analyze` - Start library analysis
- `POST /api/create-playlist` - Create a playlist

## WebSocket Events

Real-time updates are provided via WebSocket:

- `analysis_progress` - Progress updates during library analysis
- `analysis_error` - Error notifications

## Troubleshooting

### Connection Issues
- Verify your Jellyfin server is accessible
- Check that the API key is valid
- Ensure the server URL includes the protocol (http:// or https://)

### Analysis Fails
- Check that you have sufficient disk space for temporary files
- Verify librosa and audio dependencies are installed correctly
- Try analyzing a smaller subset first (use the limit option)

### Port Already in Use
Change the port:
```bash
python main.py web --port 8080
```

## Security Notes

- The web UI is designed for local/trusted network use
- API keys and passwords are stored in `data/settings.json`
- Consider using environment variables or secrets management in production
- Use HTTPS in production environments
- Restrict access using firewall rules or reverse proxy authentication

## Support

For issues, feature requests, or contributions, please refer to the main README.md and project documentation.
