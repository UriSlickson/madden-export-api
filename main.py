"""
Madden Export API - Receives JSON exports from Madden Companion App
For use with Mistress LIV Discord Bot
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import json
import os
import httpx

app = FastAPI(
    title="Madden Export API",
    description="API endpoint to receive JSON exports from Madden Companion App",
    version="1.0.0"
)

# Enable CORS for all origins (needed for Companion App)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data storage directory
DATA_DIR = os.environ.get("DATA_DIR", "/app/data")
os.makedirs(DATA_DIR, exist_ok=True)

# Store latest export data in memory for quick access
latest_exports = {
    "standings": None,
    "rosters": {},  # team_id -> roster data
    "schedules": {},  # week -> schedule data
    "team_stats": {},
    "player_stats": {},
    "last_updated": None
}

# Webhook URL for Discord bot notifications (set via environment variable)
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", None)


def save_export(export_type: str, data: dict, identifier: str = None):
    """Save export data to file"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if identifier:
        filename = f"{export_type}_{identifier}_{timestamp}.json"
    else:
        filename = f"{export_type}_{timestamp}.json"
    
    filepath = os.path.join(DATA_DIR, filename)
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)
    
    # Also save as "latest" for easy access
    latest_filepath = os.path.join(DATA_DIR, f"{export_type}_latest.json")
    with open(latest_filepath, 'w') as f:
        json.dump(data, f, indent=2)
    
    return filepath


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "service": "Madden Export API",
        "version": "1.0.0",
        "last_updated": latest_exports.get("last_updated"),
        "message": "Ready to receive Madden Companion App exports"
    }


@app.get("/health")
async def health():
    """Health check for Railway"""
    return {"status": "healthy"}


# ==================== STANDINGS ====================
# Handle multiple endpoint formats used by Madden Companion App
@app.post("/{platform}/{leagueId}/leagueteams")
async def receive_standings(platform: str, leagueId: str, request: Request):
    """Receive league standings/team info from Companion App (leagueteams format)"""
    return await process_standings(platform, leagueId, request)

@app.post("/{platform}/{leagueId}/standings")
async def receive_standings_alt(platform: str, leagueId: str, request: Request):
    """Receive league standings/team info from Companion App (standings format)"""
    return await process_standings(platform, leagueId, request)

async def process_standings(platform: str, leagueId: str, request: Request):
    """Receive league standings/team info from Companion App"""
    try:
        data = await request.json()
        
        # Store in memory
        latest_exports["standings"] = data
        latest_exports["last_updated"] = datetime.now().isoformat()
        
        # Save to file
        save_export("standings", data)
        
        # Extract playoff seeding info if available
        if "leagueTeamInfoList" in data:
            teams = data["leagueTeamInfoList"]
            print(f"Received standings for {len(teams)} teams")
            
            # Parse standings for playoff seeding
            standings_info = []
            for team in teams:
                standings_info.append({
                    "teamId": team.get("teamId"),
                    "displayName": team.get("displayName"),
                    "divName": team.get("divName"),
                    "confName": team.get("confName"),  # AFC or NFC
                    "seed": team.get("seed", 0),
                    "playoffStatus": team.get("playoffStatus", 0),
                    "wins": team.get("wins", 0),
                    "losses": team.get("losses", 0),
                    "ties": team.get("ties", 0)
                })
            
            # Save parsed standings
            save_export("standings_parsed", {"teams": standings_info})
            
            # Notify Discord bot via webhook if configured
            if WEBHOOK_URL:
                try:
                    async with httpx.AsyncClient() as client:
                        await client.post(WEBHOOK_URL, json={
                            "content": f"📊 **Madden Export Received!**\nStandings updated for {len(teams)} teams.\nUse `/importstandings` to import playoff seedings.",
                            "username": "Madden Export API"
                        })
                except Exception as webhook_error:
                    print(f"Webhook notification failed: {webhook_error}")
        
        return {"status": "success", "message": "Standings received", "platform": platform, "leagueId": leagueId}
    
    except Exception as e:
        print(f"Error receiving standings: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== ROSTERS ====================
@app.post("/{platform}/{leagueId}/team/{teamId}/roster")
async def receive_roster(platform: str, leagueId: str, teamId: str, request: Request):
    """Receive team roster from Companion App"""
    try:
        data = await request.json()
        
        # Store in memory
        latest_exports["rosters"][teamId] = data
        latest_exports["last_updated"] = datetime.now().isoformat()
        
        # Save to file
        save_export("roster", data, teamId)
        
        if "rosterInfoList" in data:
            print(f"Received roster for team {teamId}: {len(data['rosterInfoList'])} players")
        
        return {"status": "success", "message": f"Roster received for team {teamId}"}
    
    except Exception as e:
        print(f"Error receiving roster: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== SCHEDULES ====================
@app.post("/{platform}/{leagueId}/week/{weekType}/{weekNumber}/{dataType}")
async def receive_schedule(platform: str, leagueId: str, weekType: str, weekNumber: str, dataType: str, request: Request):
    """Receive schedule/scores from Companion App"""
    try:
        data = await request.json()
        
        week_key = f"{weekType}_{weekNumber}"
        
        # Store in memory
        if week_key not in latest_exports["schedules"]:
            latest_exports["schedules"][week_key] = {}
        latest_exports["schedules"][week_key][dataType] = data
        latest_exports["last_updated"] = datetime.now().isoformat()
        
        # Save to file
        save_export(f"schedule_{dataType}", data, week_key)
        
        if "gameScheduleInfoList" in data:
            print(f"Received {dataType} for {week_key}: {len(data['gameScheduleInfoList'])} games")
        
        return {"status": "success", "message": f"Schedule data received for {week_key}"}
    
    except Exception as e:
        print(f"Error receiving schedule: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== TEAM STATS ====================
@app.post("/{platform}/{leagueId}/team/{teamId}/stats")
async def receive_team_stats(platform: str, leagueId: str, teamId: str, request: Request):
    """Receive team stats from Companion App"""
    try:
        data = await request.json()
        
        # Store in memory
        latest_exports["team_stats"][teamId] = data
        latest_exports["last_updated"] = datetime.now().isoformat()
        
        # Save to file
        save_export("team_stats", data, teamId)
        
        return {"status": "success", "message": f"Team stats received for team {teamId}"}
    
    except Exception as e:
        print(f"Error receiving team stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== PLAYER STATS ====================
@app.post("/{platform}/{leagueId}/team/{teamId}/stats/{statType}")
async def receive_player_stats(platform: str, leagueId: str, teamId: str, statType: str, request: Request):
    """Receive player stats from Companion App"""
    try:
        data = await request.json()
        
        # Store in memory
        if teamId not in latest_exports["player_stats"]:
            latest_exports["player_stats"][teamId] = {}
        latest_exports["player_stats"][teamId][statType] = data
        latest_exports["last_updated"] = datetime.now().isoformat()
        
        # Save to file
        save_export(f"player_stats_{statType}", data, teamId)
        
        return {"status": "success", "message": f"Player stats ({statType}) received for team {teamId}"}
    
    except Exception as e:
        print(f"Error receiving player stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== FREE AGENTS ====================
@app.post("/{platform}/{leagueId}/freeagents/roster")
async def receive_free_agents(platform: str, leagueId: str, request: Request):
    """Receive free agents list from Companion App"""
    try:
        data = await request.json()
        
        # Save to file
        save_export("free_agents", data)
        latest_exports["last_updated"] = datetime.now().isoformat()
        
        if "rosterInfoList" in data:
            print(f"Received free agents: {len(data['rosterInfoList'])} players")
        
        return {"status": "success", "message": "Free agents received"}
    
    except Exception as e:
        print(f"Error receiving free agents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== DATA RETRIEVAL ENDPOINTS ====================
@app.get("/api/standings")
async def get_standings():
    """Get latest standings data"""
    if latest_exports["standings"]:
        return latest_exports["standings"]
    
    # Try to load from file
    filepath = os.path.join(DATA_DIR, "standings_latest.json")
    if os.path.exists(filepath):
        with open(filepath, 'r') as f:
            return json.load(f)
    
    return {"error": "No standings data available"}


@app.get("/api/standings/parsed")
async def get_parsed_standings():
    """Get parsed standings with playoff seeding info"""
    filepath = os.path.join(DATA_DIR, "standings_parsed_latest.json")
    if os.path.exists(filepath):
        with open(filepath, 'r') as f:
            return json.load(f)
    
    return {"error": "No parsed standings data available"}


@app.get("/api/playoff-seeds")
async def get_playoff_seeds():
    """Get playoff seeding information formatted for Mistress LIV bot"""
    filepath = os.path.join(DATA_DIR, "standings_parsed_latest.json")
    if not os.path.exists(filepath):
        return {"error": "No standings data available"}
    
    with open(filepath, 'r') as f:
        data = json.load(f)
    
    teams = data.get("teams", [])
    
    # Separate by conference
    afc_teams = [t for t in teams if t.get("confName") == "AFC"]
    nfc_teams = [t for t in teams if t.get("confName") == "NFC"]
    
    # Sort by seed (if available) or by wins
    afc_teams.sort(key=lambda x: (x.get("seed", 99), -x.get("wins", 0)))
    nfc_teams.sort(key=lambda x: (x.get("seed", 99), -x.get("wins", 0)))
    
    return {
        "afc": [{"seed": i+1, "team": t.get("displayName"), "record": f"{t.get('wins')}-{t.get('losses')}"} 
                for i, t in enumerate(afc_teams[:16])],
        "nfc": [{"seed": i+1, "team": t.get("displayName"), "record": f"{t.get('wins')}-{t.get('losses')}"} 
                for i, t in enumerate(nfc_teams[:16])]
    }


@app.get("/api/rosters/{teamId}")
async def get_roster(teamId: str):
    """Get roster for a specific team"""
    if teamId in latest_exports["rosters"]:
        return latest_exports["rosters"][teamId]
    
    # Try to load from file
    filepath = os.path.join(DATA_DIR, f"roster_{teamId}_latest.json")
    if os.path.exists(filepath):
        with open(filepath, 'r') as f:
            return json.load(f)
    
    return {"error": f"No roster data available for team {teamId}"}


@app.get("/api/exports")
async def list_exports():
    """List all available export files"""
    files = []
    if os.path.exists(DATA_DIR):
        for f in os.listdir(DATA_DIR):
            if f.endswith('.json'):
                filepath = os.path.join(DATA_DIR, f)
                files.append({
                    "filename": f,
                    "size": os.path.getsize(filepath),
                    "modified": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat()
                })
    
    files.sort(key=lambda x: x["modified"], reverse=True)
    return {"files": files, "count": len(files)}


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
