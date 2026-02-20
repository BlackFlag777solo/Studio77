from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, Response, UploadFile, File, BackgroundTasks
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Literal
import uuid
from datetime import datetime, timezone, timedelta
import jwt
import bcrypt
import httpx
import base64
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'your-secret-key-change-in-production')
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 168  # 7 days

# Create the main app
app = FastAPI(title="77 Agents AI Video Generator")

# Create routers
api_router = APIRouter(prefix="/api")
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
projects_router = APIRouter(prefix="/projects", tags=["Projects"])
ai_router = APIRouter(prefix="/ai", tags=["AI Generation"])

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create directories for generated content
GENERATED_DIR = ROOT_DIR / "generated"
GENERATED_DIR.mkdir(exist_ok=True)
VIDEOS_DIR = GENERATED_DIR / "videos"
VIDEOS_DIR.mkdir(exist_ok=True)
AUDIO_DIR = GENERATED_DIR / "audio"
AUDIO_DIR.mkdir(exist_ok=True)

# ============ MODELS ============

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    created_at: datetime

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class ProjectCreate(BaseModel):
    title: str
    prompt: str
    video_type: Literal["standard", "music", "narration"] = "standard"

class ProjectResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project_id: str
    user_id: str
    title: str
    prompt: str
    video_type: str
    status: str
    script: Optional[str] = None
    audio_url: Optional[str] = None
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class GenerateScriptRequest(BaseModel):
    project_id: str
    prompt: str

class GenerateAudioRequest(BaseModel):
    project_id: str
    text: str
    voice_id: str = "21m00Tcm4TlvDq8ikWAM"  # Default ElevenLabs voice

class GenerateVideoRequest(BaseModel):
    project_id: str
    prompt: str
    duration: int = 4
    size: str = "1280x720"

# ============ HELPER FUNCTIONS ============

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())

def create_token(user_id: str) -> str:
    payload = {
        "user_id": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(request: Request) -> dict:
    # Check cookie first
    session_token = request.cookies.get("session_token")
    
    # Then check Authorization header
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.split(" ")[1]
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Check if it's a JWT token
    try:
        payload = jwt.decode(session_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("user_id")
        user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
        if user:
            return user
    except jwt.PyJWTError:
        pass
    
    # Check if it's a session token from Google OAuth
    session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    # Check expiry
    expires_at = session.get("expires_at")
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")
    
    user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user

# ============ AUTH ENDPOINTS ============

@auth_router.post("/register", response_model=TokenResponse)
async def register(user_data: UserCreate):
    # Check if user exists
    existing = await db.users.find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    hashed_password = hash_password(user_data.password)
    
    user_doc = {
        "user_id": user_id,
        "email": user_data.email,
        "name": user_data.name,
        "password": hashed_password,
        "picture": None,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user_doc)
    
    token = create_token(user_id)
    user_response = UserResponse(
        user_id=user_id,
        email=user_data.email,
        name=user_data.name,
        picture=None,
        created_at=datetime.now(timezone.utc)
    )
    
    return TokenResponse(access_token=token, user=user_response)

@auth_router.post("/login", response_model=TokenResponse)
async def login(user_data: UserLogin):
    user = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if not user or not user.get("password"):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(user_data.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_token(user["user_id"])
    
    created_at = user.get("created_at")
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)
    
    user_response = UserResponse(
        user_id=user["user_id"],
        email=user["email"],
        name=user["name"],
        picture=user.get("picture"),
        created_at=created_at
    )
    
    return TokenResponse(access_token=token, user=user_response)

@auth_router.post("/session")
async def exchange_session(request: Request, response: Response):
    """Exchange session_id from Google OAuth for a session token"""
    body = await request.json()
    session_id = body.get("session_id")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    
    # Call Emergent Auth API
    async with httpx.AsyncClient() as client:
        try:
            res = await client.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": session_id}
            )
            if res.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid session")
            
            data = res.json()
        except Exception as e:
            logger.error(f"Error calling auth API: {e}")
            raise HTTPException(status_code=500, detail="Auth service error")
    
    # Find or create user
    email = data.get("email")
    user = await db.users.find_one({"email": email}, {"_id": 0})
    
    if not user:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        user = {
            "user_id": user_id,
            "email": email,
            "name": data.get("name", "User"),
            "picture": data.get("picture"),
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.users.insert_one(user)
    else:
        # Update existing user info
        await db.users.update_one(
            {"email": email},
            {"$set": {"name": data.get("name"), "picture": data.get("picture")}}
        )
        user["name"] = data.get("name")
        user["picture"] = data.get("picture")
    
    # Store session
    session_token = data.get("session_token")
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    await db.user_sessions.insert_one({
        "user_id": user["user_id"],
        "session_token": session_token,
        "expires_at": expires_at.isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 60 * 60
    )
    
    created_at = user.get("created_at")
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)
    
    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "name": user["name"],
        "picture": user.get("picture"),
        "created_at": created_at.isoformat() if created_at else None
    }

@auth_router.get("/me", response_model=UserResponse)
async def get_me(user: dict = Depends(get_current_user)):
    created_at = user.get("created_at")
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)
    
    return UserResponse(
        user_id=user["user_id"],
        email=user["email"],
        name=user["name"],
        picture=user.get("picture"),
        created_at=created_at
    )

@auth_router.post("/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    
    response.delete_cookie(key="session_token", path="/")
    return {"message": "Logged out successfully"}

# ============ PROJECTS ENDPOINTS ============

@projects_router.post("/", response_model=ProjectResponse)
async def create_project(project: ProjectCreate, user: dict = Depends(get_current_user)):
    project_id = f"proj_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    project_doc = {
        "project_id": project_id,
        "user_id": user["user_id"],
        "title": project.title,
        "prompt": project.prompt,
        "video_type": project.video_type,
        "status": "draft",
        "script": None,
        "audio_url": None,
        "video_url": None,
        "thumbnail_url": None,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    await db.projects.insert_one(project_doc)
    
    return ProjectResponse(
        project_id=project_id,
        user_id=user["user_id"],
        title=project.title,
        prompt=project.prompt,
        video_type=project.video_type,
        status="draft",
        created_at=now,
        updated_at=now
    )

@projects_router.get("/", response_model=List[ProjectResponse])
async def get_projects(user: dict = Depends(get_current_user)):
    projects = await db.projects.find(
        {"user_id": user["user_id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    result = []
    for p in projects:
        created_at = p.get("created_at")
        updated_at = p.get("updated_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        if isinstance(updated_at, str):
            updated_at = datetime.fromisoformat(updated_at)
        
        result.append(ProjectResponse(
            project_id=p["project_id"],
            user_id=p["user_id"],
            title=p["title"],
            prompt=p["prompt"],
            video_type=p["video_type"],
            status=p["status"],
            script=p.get("script"),
            audio_url=p.get("audio_url"),
            video_url=p.get("video_url"),
            thumbnail_url=p.get("thumbnail_url"),
            created_at=created_at,
            updated_at=updated_at
        ))
    
    return result

@projects_router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str, user: dict = Depends(get_current_user)):
    project = await db.projects.find_one(
        {"project_id": project_id, "user_id": user["user_id"]},
        {"_id": 0}
    )
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    created_at = project.get("created_at")
    updated_at = project.get("updated_at")
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)
    if isinstance(updated_at, str):
        updated_at = datetime.fromisoformat(updated_at)
    
    return ProjectResponse(
        project_id=project["project_id"],
        user_id=project["user_id"],
        title=project["title"],
        prompt=project["prompt"],
        video_type=project["video_type"],
        status=project["status"],
        script=project.get("script"),
        audio_url=project.get("audio_url"),
        video_url=project.get("video_url"),
        thumbnail_url=project.get("thumbnail_url"),
        created_at=created_at,
        updated_at=updated_at
    )

@projects_router.delete("/{project_id}")
async def delete_project(project_id: str, user: dict = Depends(get_current_user)):
    result = await db.projects.delete_one(
        {"project_id": project_id, "user_id": user["user_id"]}
    )
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return {"message": "Project deleted successfully"}

# ============ AI GENERATION ENDPOINTS ============

@ai_router.post("/generate-script")
async def generate_script(req: GenerateScriptRequest, user: dict = Depends(get_current_user)):
    """Generate a video script using GPT-5.2"""
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    
    # Verify project ownership
    project = await db.projects.find_one(
        {"project_id": req.project_id, "user_id": user["user_id"]},
        {"_id": 0}
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="AI service not configured")
    
    try:
        chat = LlmChat(
            api_key=api_key,
            session_id=f"script_{req.project_id}",
            system_message="""You are a professional video scriptwriter. Create engaging, creative scripts for AI-generated videos.
            The script should be visual and descriptive, suitable for video generation AI.
            Keep it concise but impactful. Include scene descriptions and any narration text.
            Format: Start with [SCENE] markers for each scene, followed by description and [NARRATION] for voice-over text."""
        ).with_model("openai", "gpt-5.2")
        
        user_message = UserMessage(
            text=f"Create a video script for the following concept: {req.prompt}"
        )
        
        script = await chat.send_message(user_message)
        
        # Update project with script
        await db.projects.update_one(
            {"project_id": req.project_id},
            {
                "$set": {
                    "script": script,
                    "status": "script_ready",
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }
            }
        )
        
        return {"script": script, "status": "success"}
    
    except Exception as e:
        logger.error(f"Script generation error: {e}")
        raise HTTPException(status_code=500, detail=f"Script generation failed: {str(e)}")

@ai_router.post("/generate-audio")
async def generate_audio(req: GenerateAudioRequest, user: dict = Depends(get_current_user)):
    """Generate audio using ElevenLabs"""
    from elevenlabs import ElevenLabs
    from elevenlabs.types import VoiceSettings
    
    # Verify project ownership
    project = await db.projects.find_one(
        {"project_id": req.project_id, "user_id": user["user_id"]},
        {"_id": 0}
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="ElevenLabs not configured")
    
    try:
        eleven_client = ElevenLabs(api_key=api_key)
        
        voice_settings = VoiceSettings(
            stability=0.5,
            similarity_boost=0.75,
            style=0.0,
            use_speaker_boost=True
        )
        
        audio_generator = eleven_client.text_to_speech.convert(
            text=req.text,
            voice_id=req.voice_id,
            model_id="eleven_multilingual_v2",
            voice_settings=voice_settings
        )
        
        # Collect audio data
        audio_data = b""
        for chunk in audio_generator:
            audio_data += chunk
        
        # Save audio file
        audio_filename = f"{req.project_id}_audio.mp3"
        audio_path = AUDIO_DIR / audio_filename
        with open(audio_path, "wb") as f:
            f.write(audio_data)
        
        audio_url = f"/api/files/audio/{audio_filename}"
        
        # Update project
        await db.projects.update_one(
            {"project_id": req.project_id},
            {
                "$set": {
                    "audio_url": audio_url,
                    "status": "audio_ready",
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }
            }
        )
        
        return {"audio_url": audio_url, "status": "success"}
    
    except Exception as e:
        logger.error(f"Audio generation error: {e}")
        raise HTTPException(status_code=500, detail=f"Audio generation failed: {str(e)}")

@ai_router.post("/generate-video")
async def generate_video(req: GenerateVideoRequest, background_tasks: BackgroundTasks, user: dict = Depends(get_current_user)):
    """Generate video using Sora 2"""
    # Verify project ownership
    project = await db.projects.find_one(
        {"project_id": req.project_id, "user_id": user["user_id"]},
        {"_id": 0}
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Update status to generating
    await db.projects.update_one(
        {"project_id": req.project_id},
        {
            "$set": {
                "status": "generating_video",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
        }
    )
    
    # Start video generation in background
    background_tasks.add_task(
        generate_video_task,
        req.project_id,
        req.prompt,
        req.duration,
        req.size
    )
    
    return {"status": "generating", "message": "Video generation started. This may take several minutes."}

async def generate_video_task(project_id: str, prompt: str, duration: int, size: str):
    """Background task for video generation"""
    from emergentintegrations.llm.openai.video_generation import OpenAIVideoGeneration
    
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        logger.error("EMERGENT_LLM_KEY not configured")
        await db.projects.update_one(
            {"project_id": project_id},
            {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        return
    
    try:
        video_gen = OpenAIVideoGeneration(api_key=api_key)
        
        video_filename = f"{project_id}_video.mp4"
        video_path = str(VIDEOS_DIR / video_filename)
        
        video_bytes = video_gen.text_to_video(
            prompt=prompt,
            model="sora-2",
            size=size,
            duration=duration,
            max_wait_time=600
        )
        
        if video_bytes:
            video_gen.save_video(video_bytes, video_path)
            video_url = f"/api/files/video/{video_filename}"
            
            await db.projects.update_one(
                {"project_id": project_id},
                {
                    "$set": {
                        "video_url": video_url,
                        "status": "completed",
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }
                }
            )
            logger.info(f"Video generated successfully: {video_path}")
        else:
            await db.projects.update_one(
                {"project_id": project_id},
                {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}}
            )
            logger.error("Video generation returned no data")
    
    except Exception as e:
        logger.error(f"Video generation error: {e}")
        await db.projects.update_one(
            {"project_id": project_id},
            {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}}
        )

@ai_router.get("/voices")
async def get_voices(user: dict = Depends(get_current_user)):
    """Get available ElevenLabs voices"""
    from elevenlabs import ElevenLabs
    
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        # Return default voices if not configured
        return {
            "voices": [
                {"voice_id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel", "labels": {"accent": "American"}},
                {"voice_id": "AZnzlk1XvdvUeBnXmlld", "name": "Domi", "labels": {"accent": "American"}},
                {"voice_id": "EXAVITQu4vr4xnSDxMaL", "name": "Bella", "labels": {"accent": "American"}},
                {"voice_id": "ErXwobaYiN019PkySvjV", "name": "Antoni", "labels": {"accent": "American"}},
                {"voice_id": "MF3mGyEYCl7XYWbV9V6O", "name": "Elli", "labels": {"accent": "American"}},
            ]
        }
    
    try:
        eleven_client = ElevenLabs(api_key=api_key)
        voices_response = eleven_client.voices.get_all()
        
        voices = []
        for voice in voices_response.voices[:10]:  # Limit to 10 voices
            voices.append({
                "voice_id": voice.voice_id,
                "name": voice.name,
                "labels": voice.labels or {}
            })
        
        return {"voices": voices}
    except Exception as e:
        logger.error(f"Error fetching voices: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch voices")

@ai_router.get("/status/{project_id}")
async def get_generation_status(project_id: str, user: dict = Depends(get_current_user)):
    """Get the current generation status of a project"""
    project = await db.projects.find_one(
        {"project_id": project_id, "user_id": user["user_id"]},
        {"_id": 0, "status": 1, "video_url": 1, "audio_url": 1}
    )
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return {
        "status": project.get("status"),
        "video_url": project.get("video_url"),
        "audio_url": project.get("audio_url")
    }

# ============ FILE SERVING ENDPOINTS ============

files_router = APIRouter(prefix="/files", tags=["Files"])

@files_router.get("/video/{filename}")
async def get_video(filename: str):
    file_path = VIDEOS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(file_path, media_type="video/mp4")

@files_router.get("/audio/{filename}")
async def get_audio(filename: str):
    file_path = AUDIO_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Audio not found")
    return FileResponse(file_path, media_type="audio/mpeg")

# ============ STATS ENDPOINT ============

@api_router.get("/stats")
async def get_stats():
    """Get platform statistics"""
    total_users = await db.users.count_documents({})
    total_projects = await db.projects.count_documents({})
    completed_videos = await db.projects.count_documents({"status": "completed"})
    
    return {
        "total_users": total_users,
        "total_projects": total_projects,
        "completed_videos": completed_videos,
        "agents_online": 77  # Always 77 agents online!
    }

# ============ INCLUDE ROUTERS ============

api_router.include_router(auth_router)
api_router.include_router(projects_router)
api_router.include_router(ai_router)
api_router.include_router(files_router)
app.include_router(api_router)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
