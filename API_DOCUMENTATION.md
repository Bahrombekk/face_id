# Face Recognition API Documentation

A comprehensive REST API for face recognition, enrollment, emotion analysis, and face comparison using InsightFace deep learning models.

## Table of Contents

- [Getting Started](#getting-started)
- [Interactive API Documentation](#interactive-api-documentation)
- [API Endpoints Overview](#api-endpoints-overview)
- [Detailed Endpoint Documentation](#detailed-endpoint-documentation)
- [WebSocket Real-time Recognition](#websocket-real-time-recognition)
- [Error Handling](#error-handling)
- [Best Practices](#best-practices)

---

## Getting Started

### Installation

1. Install dependencies:

```bash
pip install -r requirements.server.txt
```

2. Start the server:

```bash
python3 -m faceid.faceid_api
```

The API will be available at `http://localhost:8000`

### Base URL

```
http://localhost:8000
```

---

## Interactive API Documentation

**Swagger UI is integrated!** Access the interactive documentation at:

```
http://localhost:8000/api/docs
```

The Swagger UI provides:

- Complete API reference with request/response examples
- Interactive testing interface - try endpoints directly from your browser
- Detailed schema definitions
- Response code explanations

---

## API Endpoints Overview

### Health & Status

| Endpoint      | Method | Description                         |
| ------------- | ------ | ----------------------------------- |
| `/api/health` | GET    | Check API health status             |
| `/api/mode`   | GET    | Get current operating mode          |
| `/api/mode`   | POST   | Set operating mode (HTTP/WebSocket) |

### Face Enrollment

| Endpoint                  | Method | Description                     |
| ------------------------- | ------ | ------------------------------- |
| `/api/enroll/single`      | POST   | Enroll a single face            |
| `/api/enroll/from-json`   | POST   | Bulk enroll from JSON with URLs |
| `/api/enroll/from-folder` | POST   | Bulk enroll from local folder   |

### Face Recognition

| Endpoint          | Method | Description                       |
| ----------------- | ------ | --------------------------------- |
| `/api/recognize`  | POST   | Identify a person from their face |
| `/api/check-face` | POST   | Check if face exists in database  |

### Face Analysis

| Endpoint               | Method | Description                     |
| ---------------------- | ------ | ------------------------------- |
| `/api/analyze-emotion` | POST   | Detect emotions from face       |
| `/api/compare-faces`   | POST   | Compare similarity of two faces |

### User Management

| Endpoint               | Method | Description             |
| ---------------------- | ------ | ----------------------- |
| `/api/users`           | GET    | List all enrolled users |
| `/api/users/<user_id>` | DELETE | Delete a specific user  |
| `/api/stats`           | GET    | Get database statistics |

### Database Operations

| Endpoint              | Method | Description                                      |
| --------------------- | ------ | ------------------------------------------------ |
| `/api/clear-datasets` | POST   | Clear dataset folders                            |
| `/api/clear-database` | POST   | Clear all face encodings (requires confirmation) |

---

## Detailed Endpoint Documentation

### 1. Health Check

**GET** `/api/health`

Check if the API is running and get system information.

**Response:**

```json
{
  "status": "OK",
  "model": "buffalo_l",
  "realtime_mode": false
}
```

---

### 2. Enroll Single Face

**POST** `/api/enroll/single`

Register a new face in the database.

**Request Body:**

```json
{
  "user_id": "john_doe_123",
  "image": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Success Response (200):**

```json
{
  "success": true,
  "user_id": "john_doe_123"
}
```

**Error Response (409) - Face Already Exists:**

```json
{
  "error": "FACE_ALREADY_EXISTS",
  "matched_user_id": "existing_user_456",
  "confidence": 0.92
}
```

**Error Response (400) - No Face Detected:**

```json
{
  "error": "FACE_NOT_FOUND"
}
```

**Features:**

- Automatically detects the largest face in the image
- Prevents duplicate enrollments
- Accepts base64 images with or without data URI prefix
- Returns matched user ID if face already exists

---

### 3. Recognize Face

**POST** `/api/recognize`

Identify a person from their face image.

**Request Body:**

```json
{
  "image": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Success Response (200) - Face Recognized:**

```json
{
  "recognized": true,
  "user_id": "john_doe_123",
  "confidence": 0.876,
  "bbox": [120, 80, 320, 280]
}
```

**Response (200) - Face Not Recognized:**

```json
{
  "recognized": false,
  "bbox": [120, 80, 320, 280]
}
```

**Notes:**

- Only works when `realtime_mode` is `false`
- Returns bounding box coordinates `[x1, y1, x2, y2]`
- Confidence score ranges from 0.5 to 1.0
- Processes the largest face if multiple faces are present

---

### 4. Analyze Emotion

**POST** `/api/analyze-emotion`

Detect emotions from a facial expression.

**Request Body:**

```json
{
  "image": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Success Response (200):**

```json
{
  "status": "OK",
  "dominant_emotion": "happy",
  "emotion": {
    "angry": 0.05,
    "disgust": 0.01,
    "fear": 0.02,
    "happy": 0.85,
    "sad": 0.03,
    "surprise": 0.02,
    "neutral": 0.02
  }
}
```

**Detected Emotions:**

- Happy
- Sad
- Angry
- Fearful
- Surprised
- Disgusted
- Neutral

---

### 5. Compare Two Faces

**POST** `/api/compare-faces`

Calculate similarity between two face images.

**Request Body:**

```json
{
  "image1": "data:image/jpeg;base64,/9j/4AAQSkZJRg...",
  "image2": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Success Response (200):**

```json
{
  "similarity_score": 0.8234,
  "probability_percent": 91.17,
  "same_person": true
}
```

**Metrics:**

- `similarity_score`: Cosine similarity (-1 to 1, higher = more similar)
- `probability_percent`: Similarity as percentage (0-100%)
- `same_person`: Boolean based on configured threshold

**Use Cases:**

- Identity verification (1:1 matching)
- Duplicate detection
- Face matching without database enrollment

---

### 6. Bulk Enrollment from JSON

**POST** `/api/enroll/from-json`

Enroll multiple users from a JSON array with photo URLs.

**Request Body:**

```json
[
  {
    "full_name": "John Doe",
    "photo": "https://example.com/photos/john_doe.jpg"
  },
  {
    "full_name": "Jane Smith",
    "photo": "https://example.com/photos/jane_smith.jpg"
  }
]
```

**Success Response (200):**

```json
{
  "total": 10,
  "added": ["John Doe", "Jane Smith"],
  "failed": ["Bob Johnson"],
  "details": [
    {
      "user_id": "Bob Johnson",
      "reason": "FACE_NOT_FOUND"
    }
  ]
}
```

**Features:**

- Downloads images from URLs automatically
- Continues processing even if some enrollments fail
- Returns detailed results for each user
- Prevents duplicate enrollments

---

### 7. Bulk Enrollment from Folder

**POST** `/api/enroll/from-folder`

Enroll multiple users from a local folder.

**Request Body:**

```json
{
  "folder_path": "/path/to/faces/folder"
}
```

**Success Response (200):**

```json
{
  "folder": "/path/to/faces/folder",
  "total_files": 25,
  "added_count": 20,
  "failed_count": 5,
  "added_users": ["user1", "user2", "user3"],
  "failed_users": ["user4", "user5"],
  "details": [
    {
      "user_id": "user4",
      "reason": "FACE_NOT_FOUND"
    }
  ]
}
```

**Requirements:**

- Folder must exist on the server
- Supported formats: `.jpg`, `.jpeg`, `.png`
- Filename (without extension) becomes the `user_id`
  - Example: `john_doe.jpg` → `user_id: "john_doe"`

---

### 8. List All Users

**GET** `/api/users`

Get a list of all enrolled users.

**Success Response (200):**

```json
[
  {
    "user_id": "john_doe_123",
    "faces": 1
  },
  {
    "user_id": "jane_smith_456",
    "faces": 1
  }
]
```

---

### 9. Delete User

**DELETE** `/api/users/<user_id>`

Remove a user from the database.

**Example:**

```
DELETE /api/users/john_doe_123
```

**Success Response (200):**

```json
{
  "deleted": true
}
```

**Warning:** This operation cannot be undone. The user will need to be re-enrolled.

---

### 10. Get Statistics

**GET** `/api/stats`

Retrieve database statistics.

**Success Response (200):**

```json
{
  "users": 150,
  "faces": 150
}
```

---

### 11. Clear Database

**POST** `/api/clear-database`

Delete all enrolled faces from the database.

**Request Body:**

```json
{
  "confirm": true
}
```

**Success Response (200):**

```json
{
  "status": "OK",
  "message": "Face embeddings database cleared",
  "users_removed": 150,
  "faces_removed": 150
}
```

**Safety Response (200) - Without Confirmation:**

```json
{
  "status": "SKIPPED",
  "message": "Database not cleared. Set confirm=true to proceed."
}
```

**⚠️ CRITICAL WARNING:**

- Deletes ALL enrolled users
- Operation CANNOT be undone
- Requires `confirm: true` parameter

---

## WebSocket Real-time Recognition

The API supports real-time face recognition via WebSocket.

### Enable Real-time Mode

**POST** `/api/mode`

```json
{
  "realtime_mode": true
}
```

### Connect to WebSocket

```javascript
const socket = io('http://localhost:8000');

// Send frame for recognition
socket.emit('frame', {
  image: 'base64_encoded_image_data',
});

// Listen for results
socket.on('result', (data) => {
  console.log(data);
  // {
  //   "recognized": true,
  //   "user_id": "john_doe_123",
  //   "confidence": 0.876,
  //   "bbox": [120, 80, 320, 280]
  // }
});

// Listen for errors
socket.on('error', (data) => {
  console.error(data.message);
});
```

**Notes:**

- Real-time mode disables HTTP `/api/recognize` endpoint
- Use for live video streaming recognition
- Lower latency than HTTP polling

---

## Error Handling

### Common Error Codes

| HTTP Code | Description                                      |
| --------- | ------------------------------------------------ |
| 200       | Success                                          |
| 400       | Bad Request - Missing parameters or invalid data |
| 409       | Conflict - Face already exists or mode conflict  |
| 500       | Internal Server Error                            |

### Common Error Messages

| Error                        | Meaning                                     |
| ---------------------------- | ------------------------------------------- |
| `user_id_and_image_required` | Missing required parameters                 |
| `image_required`             | Missing image parameter                     |
| `FACE_NOT_FOUND`             | No face detected in image                   |
| `FACE_ALREADY_EXISTS`        | Face already enrolled                       |
| `REALTIME_MODE_ENABLED`      | Cannot use HTTP recognize in WebSocket mode |
| `folder_path_required`       | Missing folder path                         |
| `folder_not_found`           | Folder doesn't exist                        |

---

## Best Practices

### Image Quality

- **Resolution:** 640x480 or higher recommended
- **Face Size:** Face should occupy at least 100x100 pixels
- **Lighting:** Well-lit, front-facing photos work best
- **Format:** JPEG or PNG, base64-encoded

### Enrollment

- Enroll with high-quality, clear face images
- Use front-facing photos with good lighting
- One face per image for best results
- Avoid sunglasses, masks, or obstructions

### Recognition

- Same lighting conditions as enrollment improve accuracy
- Multiple faces in frame: largest face is processed
- Confidence > 0.75 indicates strong match
- Consider re-enrollment if confidence consistently low

### Performance

- Use WebSocket mode for real-time applications
- Batch enroll users via `/api/enroll/from-folder` for efficiency
- Monitor `/api/stats` to track database size
- Clear unused users to maintain performance

### Security

- Implement authentication/authorization (not included in base API)
- Use HTTPS in production
- Validate file uploads
- Rate limit enrollment endpoints
- Require confirmation for destructive operations

---

## Technical Details

### Face Detection Model

- **Engine:** InsightFace
- **Model:** buffalo_l (configurable)
- **Detection Threshold:** Configurable in config
- **Embedding Size:** 512-dimensional vectors

### Similarity Calculation

- **Method:** Cosine similarity
- **Range:** -1 to 1 (higher = more similar)
- **Threshold:** Configurable tolerance for matching

### Database

- **Type:** LMDB (Lightning Memory-Mapped Database)
- **Storage:** Face embeddings (not raw images)
- **Performance:** O(n) search complexity

---

## Example Workflows

### Workflow 1: Single User Enrollment and Recognition

1. **Enroll a user:**

```bash
curl -X POST http://localhost:8000/api/enroll/single \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "alice",
    "image": "data:image/jpeg;base64,..."
  }'
```

2. **Recognize the user:**

```bash
curl -X POST http://localhost:8000/api/recognize \
  -H "Content-Type: application/json" \
  -d '{
    "image": "data:image/jpeg;base64,..."
  }'
```

### Workflow 2: Bulk Enrollment

1. **Prepare folder with images:**

```
/photos/
  ├── alice.jpg
  ├── bob.jpg
  └── charlie.jpg
```

2. **Bulk enroll:**

```bash
curl -X POST http://localhost:8000/api/enroll/from-folder \
  -H "Content-Type: application/json" \
  -d '{
    "folder_path": "/photos"
  }'
```

3. **Verify enrollment:**

```bash
curl http://localhost:8000/api/users
```

---

## Support

For issues or questions:

1. Check the [Swagger UI](http://localhost:8000/api/docs) for interactive documentation
2. Review error messages in API responses
3. Check logs for detailed error information

---

**Last Updated:** 2025-12-26
**API Version:** 1.0.0
