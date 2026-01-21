#!/bin/bash
# Script to run the FaceID API server

# Activate virtual environment and set PYTHONPATH
source venv/bin/activate
export PYTHONPATH=/Users/sunnatulloganiev/Downloads/face_recognition_backup_full:$PYTHONPATH

# Run the FaceID API
python3 ./faceid/faceid_api.py
