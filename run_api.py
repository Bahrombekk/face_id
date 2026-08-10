#!/usr/bin/env python3
"""
Startup script for Face Recognition API with Swagger documentation
"""
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import and run the API
if __name__ == "__main__":
    from faceid.faceid_api import app, socketio, config

    print("=" * 60)
    print("🚀 Face Recognition API with Swagger Documentation")
    print("=" * 60)
    print(f"📡 Server: http://localhost:8000")
    print(f"📚 Swagger UI: http://localhost:8000/api/docs")
    print(f"📄 OpenAPI Spec: http://localhost:8000/apispec.json")
    print(f"🤖 Model: {config.INSIGHTFACE_MODEL}")
    print("=" * 60)

    # Create required directories
    os.makedirs(config.DATASET_DIR, exist_ok=True)
    os.makedirs(config.ALIGNED_DIR, exist_ok=True)

    # Start the server
    socketio.run(app, host="0.0.0.0", port=8000, debug=False)
