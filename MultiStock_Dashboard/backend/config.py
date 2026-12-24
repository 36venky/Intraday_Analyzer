"""
Backend configuration
"""
import logging
import os

# Suppress Streamlit warnings
os.environ['STREAMLIT_SERVER_HEADLESS'] = 'true'

# Configure logging
logging.getLogger('streamlit').setLevel(logging.ERROR)
logging.getLogger('streamlit.runtime.caching.cache_data_api').setLevel(logging.ERROR)
logging.getLogger('streamlit.runtime.scriptrunner_utils.script_run_context').setLevel(logging.ERROR)

# API Configuration
API_PORT = int(os.getenv('API_PORT', 8001))
API_HOST = os.getenv('API_HOST', '0.0.0.0')
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

# CORS
CORS_ORIGINS = os.getenv('CORS_ORIGINS', 'http://localhost:5174,http://localhost:3000').split(',')
