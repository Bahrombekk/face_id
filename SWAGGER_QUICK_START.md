# Swagger Documentation - Quick Start Guide

## Accessing Swagger UI

Once your Face Recognition API is running, you can access the interactive Swagger documentation:

**URL:** `http://localhost:8000/api/docs`

## What is Swagger UI?

Swagger UI provides an interactive interface where you can:
- ✅ View all available API endpoints
- ✅ See detailed request/response schemas
- ✅ Test endpoints directly from your browser
- ✅ View example requests and responses
- ✅ Understand error codes and responses

## Quick Navigation

### Swagger UI Sections

The documentation is organized into 6 main categories:

1. **Health & Status** - System health checks and mode management
2. **Face Enrollment** - Register new faces in the database
3. **Face Recognition** - Identify and verify faces
4. **Face Analysis** - Emotion detection and face comparison
5. **User Management** - Manage enrolled users
6. **Database Operations** - Clear and manage database

### How to Test Endpoints

1. **Click on an endpoint** to expand it
2. **Click "Try it out"** button
3. **Fill in the parameters** (request body, path params, etc.)
4. **Click "Execute"** to send the request
5. **View the response** below

### Example: Testing Face Enrollment

1. Navigate to `http://localhost:8000/api/docs`
2. Find the **Face Enrollment** section
3. Click on **POST /api/enroll/single**
4. Click **"Try it out"**
5. Enter JSON request body:
```json
{
  "user_id": "test_user",
  "image": "data:image/jpeg;base64,YOUR_BASE64_IMAGE_HERE"
}
```
6. Click **"Execute"**
7. View the response

## Features of the Integrated Documentation

### 📋 Complete Endpoint Coverage

All 16 endpoints are fully documented:
- `/api/health` - Health check
- `/api/mode` - Get/Set operating mode
- `/api/enroll/single` - Single face enrollment
- `/api/enroll/from-json` - Bulk enrollment from JSON
- `/api/enroll/from-folder` - Bulk enrollment from folder
- `/api/recognize` - Face recognition
- `/api/check-face` - Check if face exists
- `/api/analyze-emotion` - Emotion analysis
- `/api/compare-faces` - Face comparison
- `/api/users` - List users
- `/api/users/<user_id>` - Delete user
- `/api/stats` - Database statistics
- `/api/clear-datasets` - Clear dataset folders
- `/api/clear-database` - Clear database

### 📝 Detailed Descriptions

Each endpoint includes:
- **Summary** - One-line description
- **Description** - Detailed explanation with use cases
- **Parameters** - Required and optional parameters
- **Request Schema** - Expected request format
- **Response Codes** - All possible HTTP status codes
- **Response Schema** - Expected response format
- **Examples** - Sample requests and responses

### 🏷️ Organized by Category

Endpoints are grouped into logical categories:
- Health & Status
- Face Enrollment
- Face Recognition
- Face Analysis
- User Management
- Database Operations

### 🔍 Interactive Testing

Test endpoints without writing code:
- Built-in request builder
- Automatic JSON formatting
- Real-time response display
- HTTP status code indicators

## API Information

The Swagger documentation displays:
- **API Title:** Face Recognition API
- **Version:** 1.0.0
- **Base URL:** http://localhost:8000
- **Protocol:** HTTP (use HTTPS in production)

## Tips for Using Swagger UI

### 1. Authentication (if added)
If you add authentication to your API, you can configure it in Swagger by clicking the **Authorize** button.

### 2. Base64 Image Encoding
For endpoints requiring images:
- Use online base64 encoders or
- Use command line: `base64 -i image.jpg` (Mac/Linux)
- Include data URI prefix: `data:image/jpeg;base64,` (optional)

### 3. Testing Different Scenarios

**Success Case:**
```json
{
  "user_id": "john_doe",
  "image": "data:image/jpeg;base64,/9j/..."
}
```

**Error Case (missing parameter):**
```json
{
  "user_id": "john_doe"
}
```
Response: `{"error": "user_id_and_image_required"}`

### 4. Understanding Response Codes

- **200** ✅ Success
- **400** ⚠️ Bad Request (check your parameters)
- **409** ⚠️ Conflict (e.g., face already exists)
- **500** ❌ Server Error (check logs)

## Common Workflows in Swagger UI

### Workflow 1: Health Check
1. Expand **GET /api/health**
2. Click **"Try it out"**
3. Click **"Execute"**
4. View system status

### Workflow 2: Enroll and Recognize
1. **Enroll:** Use **POST /api/enroll/single**
2. **Verify:** Use **GET /api/users** to see enrolled users
3. **Recognize:** Use **POST /api/recognize** with same/different image

### Workflow 3: Emotion Analysis
1. Expand **POST /api/analyze-emotion**
2. Provide base64-encoded image with a face
3. View emotion scores and dominant emotion

### Workflow 4: Compare Faces
1. Expand **POST /api/compare-faces**
2. Provide two base64-encoded face images
3. View similarity score and match result

## Advanced Features

### Downloading API Specification

Get the OpenAPI specification:
- **JSON Format:** `http://localhost:8000/apispec.json`
- Use this to generate client SDKs or import into other tools

### Schema Definitions

Click on schema models to see:
- Property names
- Data types
- Required fields
- Example values
- Descriptions

### Response Samples

Each endpoint shows sample responses for:
- Success cases (200)
- Error cases (400, 409, 500)
- Different scenarios

## Troubleshooting

### Swagger UI Not Loading
1. Ensure server is running: `python3 -m faceid.faceid_api`
2. Check URL: `http://localhost:8000/api/docs`
3. Check console for errors
4. Verify flasgger is installed: `pip list | grep flasgger`

### Endpoints Not Showing
1. Restart the server
2. Clear browser cache
3. Check terminal for startup errors

### Test Requests Failing
1. Check request format matches schema
2. Verify base64 encoding is correct
3. Check server logs for detailed errors
4. Ensure required fields are provided

## Integration with Other Tools

### Postman
1. Download spec: `http://localhost:8000/apispec.json`
2. Import into Postman: **Import** → **Link** → Paste URL
3. Use Postman collections for automated testing

### Code Generation
Use OpenAPI generators to create client libraries:
```bash
# Install OpenAPI Generator
npm install @openapitools/openapi-generator-cli -g

# Generate Python client
openapi-generator-cli generate \
  -i http://localhost:8000/apispec.json \
  -g python \
  -o ./python-client
```

### cURL Examples
Copy cURL commands directly from Swagger UI after executing requests.

## Best Practices

1. **Start Simple** - Test `/api/health` first
2. **Read Descriptions** - Understand what each endpoint does
3. **Check Examples** - Use provided examples as templates
4. **Validate Responses** - Compare actual responses with schemas
5. **Use Try It Out** - Interactive testing is faster than writing code

## Additional Resources

- **Full API Documentation:** See `API_DOCUMENTATION.md`
- **OpenAPI Spec:** `http://localhost:8000/apispec.json`
- **Source Code:** `faceid/faceid_api.py`

---

**Remember:** Swagger UI is your interactive playground for the API. Use it to explore, test, and understand all available endpoints!

**Last Updated:** 2025-12-26
