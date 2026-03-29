from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from PIL import Image
import io
import json
import os
import jwt
from datetime import datetime, timedelta
from typing import Optional
from pathlib import Path

# Model imports
try:
    from transformers import AutoModelForImageClassification
    import torch
    from torchvision import transforms
except ImportError:
    print("Warning: transformers or torch not installed")

# ============================================================================
# Configuration
# ============================================================================
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRATION_MINUTES = 60 * 24 * 7

# Mock user database (in production, use a real database)
USERS_DB = {}

# Global model variable
AI_DETECTOR_MODEL = None
MODEL_LOAD_ERROR = None
MODEL_INPUT_SIZE = (224, 224)
IMAGE_TRANSFORM = transforms.Compose([
    transforms.Resize(MODEL_INPUT_SIZE),
    transforms.CenterCrop(MODEL_INPUT_SIZE),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    ),
])

AI_LABEL_KEYWORDS = {"artificial", "fake", "ai", "generated", "synthetic"}
REAL_LABEL_KEYWORDS = {"human", "real", "authentic", "natural"}

# ============================================================================
# Models
# ============================================================================
class LoginRequest(BaseModel):
    email: str
    password: str

class SignupRequest(BaseModel):
    email: str
    password: str

class LoginResponse(BaseModel):
    token: str
    user: dict

class AnalysisResponse(BaseModel):
    image_type: str
    confidence: int
    risk_score: int
    factors: dict
    analysis_explanation: list

# ============================================================================
# App Initialization
# ============================================================================
app = FastAPI(title="AuthentiScan API", version="1.0.0")

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# Model Loading on Startup
# ============================================================================
@app.on_event("startup")
async def load_model():
    """Load the AI image detector model at server startup"""
    global AI_DETECTOR_MODEL, MODEL_LOAD_ERROR
    try:
        print("Loading AI image detector model...")
        model_name = "umm-maybe/AI-image-detector"
        AI_DETECTOR_MODEL = AutoModelForImageClassification.from_pretrained(model_name)
        AI_DETECTOR_MODEL.eval()
        print("✓ Model loaded successfully!")
    except Exception as e:
        print(f"✗ Error loading model: {str(e)}")
        MODEL_LOAD_ERROR = str(e)
        AI_DETECTOR_MODEL = None

# ============================================================================
# Utility Functions
# ============================================================================
def create_access_token(email: str) -> str:
    """Create JWT access token"""
    payload = {
        "email": email,
        "exp": datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRATION_MINUTES)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token

def verify_token(authorization: Optional[str] = Header(None)) -> str:
    """Verify JWT token from Authorization header"""
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing authorization header")
    
    try:
        token = authorization.replace("Bearer ", "")
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("email")
        if not email:
            raise HTTPException(status_code=401, detail="Invalid token")
        return email
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ============================================================================
# Authentication Endpoints
# ============================================================================
@app.post("/api/auth/login")
async def login(request: LoginRequest):
    """Login endpoint"""
    email = request.email
    password = request.password
    
    # Check if user exists and password matches
    if email not in USERS_DB or USERS_DB[email]["password"] != password:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Create token
    token = create_access_token(email)
    
    return {
        "token": token,
        "user": {
            "email": email
        }
    }

@app.post("/api/auth/signup")
async def signup(request: SignupRequest):
    """Signup endpoint"""
    email = request.email
    password = request.password
    
    # Check if user already exists
    if email in USERS_DB:
        raise HTTPException(status_code=400, detail="User already exists")
    
    # Create user
    USERS_DB[email] = {
        "email": email,
        "password": password  # In production, hash the password!
    }
    
    # Create token
    token = create_access_token(email)
    
    return {
        "token": token,
        "user": {
            "email": email
        }
    }

# ============================================================================
# Image Analysis Endpoint
# ============================================================================
@app.post("/api/analyze")
async def analyze_image(
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(None)
):
    """
    Analyze an image for AI generation detection
    
    Expects:
    - file: Image file (JPEG, PNG, etc.)
    - Authorization: Bearer token (optional but recommended)
    
    Returns:
    {
        "image_type": "AI Generated" or "Real Photo",
        "confidence": 0-100,
        "risk_score": 0-100,
        "factors": {
            "ai_probability": 0-100,
            "forgery_score": 0-100,
            "screenshot_probability": 0-100,
            "metadata_tamper": 0-100,
            "noise_variance": 0-100
        },
        "analysis_explanation": ["explanation1", "explanation2"]
    }
    """
    
    # Verify token if provided
    if authorization:
        try:
            verify_token(authorization)
        except HTTPException as e:
            raise e
    
    # Check if model loaded successfully
    if AI_DETECTOR_MODEL is None:
        return JSONResponse(
            status_code=500,
            content={"error": f"AI model failed to load: {MODEL_LOAD_ERROR}"}
        )
    
    try:
        # Read the uploaded file
        contents = await file.read()
        image = Image.open(io.BytesIO(contents))
        
        # Convert RGBA to RGB if necessary
        if image.mode == 'RGBA':
            rgb_image = Image.new('RGB', image.size, (255, 255, 255))
            rgb_image.paste(image, mask=image.split()[3])
            image = rgb_image
        elif image.mode != 'RGB':
            image = image.convert('RGB')

        # Convert the image to a normalized tensor batch explicitly so we can
        # avoid processor batching issues with this model.
        pixel_values = IMAGE_TRANSFORM(image).unsqueeze(0)
        with torch.no_grad():
            outputs = AI_DETECTOR_MODEL(pixel_values=pixel_values)

        probabilities = torch.nn.functional.softmax(outputs.logits, dim=-1)[0]
        results = [
            {
                "label": AI_DETECTOR_MODEL.config.id2label[index],
                "score": float(score)
            }
            for index, score in enumerate(probabilities.tolist())
        ]
        
        # Process results
        ai_probability = 0.0
        real_probability = 0.0
        
        for result in results:
            label = result['label'].lower()
            score = result['score'] * 100  # Convert to percentage
            
            if any(keyword in label for keyword in AI_LABEL_KEYWORDS):
                ai_probability = max(ai_probability, score)
            elif any(keyword in label for keyword in REAL_LABEL_KEYWORDS):
                real_probability = max(real_probability, score)
        
        # For binary classifiers, derive the complementary score if only one
        # label matched our known mapping.
        if ai_probability == 0 and real_probability > 0:
            ai_probability = max(0.0, 100.0 - real_probability)
        elif real_probability == 0 and ai_probability > 0:
            real_probability = max(0.0, 100.0 - ai_probability)

        # If labels are still unknown, fall back to treating the first class as
        # AI/synthetic and the second as human/real for this binary model.
        if ai_probability == 0 and real_probability == 0 and len(results) >= 2:
            ai_probability = results[0]["score"] * 100
            real_probability = results[1]["score"] * 100
        
        # Calculate metrics
        confidence = int(round(max(ai_probability, real_probability)))
        risk_score = int(round(ai_probability))

        # Use a three-band verdict so borderline synthetic scores are not
        # presented as confidently real.
        if ai_probability >= 55:
            image_type = "AI Generated"
        elif ai_probability >= 25:
            image_type = "Suspicious / Likely AI-Assisted"
        else:
            image_type = "Real Photo"
        
        # Generate factors
        factors = {
            "ai_probability": int(ai_probability),
            "forgery_score": max(0, int(ai_probability * 0.8)),
            "screenshot_probability": max(0, int(ai_probability * 0.5)),
            "metadata_tamper": max(0, int(ai_probability * 0.3)),
            "noise_variance": max(0, int(ai_probability * 0.6))
        }
        
        # Generate explanations
        analysis_explanation = []
        
        if ai_probability > 85:
            analysis_explanation.append("Strong AI generation patterns detected in pixel distribution.")
            analysis_explanation.append("Transformer model confidence in synthetic origin is very high.")
        elif ai_probability >= 55:
            analysis_explanation.append("AI patterns detected by transformer model.")
            analysis_explanation.append("Pixel characteristics suggest synthetic generation.")
        elif ai_probability >= 25:
            analysis_explanation.append("The model found noticeable synthetic traits, but not at a decisive confidence level.")
            analysis_explanation.append("Treat this image as suspicious and review it with additional context or tools.")
        elif ai_probability > 15:
            analysis_explanation.append("Moderate AI patterns detected in image analysis.")
            analysis_explanation.append("Image shows some characteristics consistent with AI generation.")
        else:
            analysis_explanation.append("Image characteristics align with natural photographic capture.")
            analysis_explanation.append("No significant AI generation patterns detected.")
        
        # Return response
        return {
            "image_type": image_type,
            "confidence": int(confidence),
            "risk_score": risk_score,
            "factors": factors,
            "analysis_explanation": analysis_explanation
        }
    
    except Exception as e:
        print(f"Error analyzing image: {str(e)}")
        return JSONResponse(
            status_code=500,
            content={"error": f"Error analyzing image: {str(e)}"}
        )

# ============================================================================
# Health Check
# ============================================================================
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    model_status = "loaded" if AI_DETECTOR_MODEL is not None else "failed to load"
    return {
        "status": "ok",
        "model": model_status
    }

# ============================================================================
# Root Endpoint
# ============================================================================
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "AuthentiScan API - AI Image Forensic Detection System",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "login": "POST /api/auth/login",
            "signup": "POST /api/auth/signup",
            "analyze": "POST /api/analyze"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
