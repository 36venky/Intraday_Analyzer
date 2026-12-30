import sys
import os
from pathlib import Path
import logging

# MUST BE SET BEFORE ANY STREAMLIT IMPORTS
os.environ['STREAMLIT_SERVER_HEADLESS'] = 'true'
os.environ['STREAMLIT_BROWSER_GATHER_USAGE_STATS'] = 'false'

# Suppress warnings and configure logging
import warnings
warnings.filterwarnings('ignore', category=UserWarning, module='streamlit')
warnings.filterwarnings('ignore', message='.*ScriptRunContext.*')
warnings.filterwarnings('ignore', message='.*MemoryCacheStorageManager.*')

# Configure logging to suppress streamlit warnings
logging.getLogger('streamlit').setLevel(logging.ERROR)
logging.getLogger('streamlit.runtime').setLevel(logging.ERROR)
logging.getLogger('streamlit.runtime.scriptrunner_utils').setLevel(logging.ERROR)
logging.getLogger('streamlit.runtime.caching').setLevel(logging.ERROR)

# Add parent directory to path to import existing modules
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import data, indicators, market, preferences  # Removed state

app = FastAPI(
    title="Multi-Stock Dashboard API",
    description="Backend API for real-time multi-stock monitoring",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5174", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(data.router, prefix="/api", tags=["Data"])
app.include_router(indicators.router, prefix="/api", tags=["Indicators"])
app.include_router(market.router, prefix="/api/market", tags=["Market"])
# app.include_router(state.router, prefix="/api", tags=["State"])  # Disabled - not used
app.include_router(preferences.router, prefix="/api", tags=["Preferences"])

@app.get("/")
async def root():
    return {
        "message": "Multi-Stock Dashboard API",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
#   cd MultiStock_Dashboard\frontend