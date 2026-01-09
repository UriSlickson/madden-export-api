# Madden Export API

API endpoint to receive JSON exports from the Madden Companion App for use with the Mistress LIV Discord Bot.

## Features

- Receives exports from Madden Companion App
- Stores standings, rosters, schedules, and stats
- Provides API endpoints to retrieve data
- Parses playoff seeding information

## Endpoints

### Receive Data (from Companion App)
- `POST /{platform}/{leagueId}/leagueteams` - Standings
- `POST /{platform}/{leagueId}/team/{teamId}/roster` - Team roster
- `POST /{platform}/{leagueId}/week/{weekType}/{weekNumber}/{dataType}` - Schedules
- `POST /{platform}/{leagueId}/team/{teamId}/stats` - Team stats
- `POST /{platform}/{leagueId}/freeagents/roster` - Free agents

### Retrieve Data
- `GET /api/standings` - Get latest standings
- `GET /api/standings/parsed` - Get parsed standings
- `GET /api/playoff-seeds` - Get playoff seeding info
- `GET /api/rosters/{teamId}` - Get team roster
- `GET /api/exports` - List all export files

## Deployment

Deploy to Railway:
1. Connect GitHub repository
2. Railway will auto-detect Python and deploy
3. Use the generated URL in Madden Companion App

## Usage with Companion App

1. Get your Railway deployment URL (e.g., `https://madden-export-api.up.railway.app`)
2. Open Madden Companion App
3. Go to Settings > Export URL
4. Enter your Railway URL
5. Export data from your league

## Environment Variables

- `PORT` - Server port (set automatically by Railway)
- `DATA_DIR` - Directory for storing export files (default: `/app/data`)
