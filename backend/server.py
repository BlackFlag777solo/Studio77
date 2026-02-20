from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, Response, BackgroundTasks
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
import subprocess
import json
import math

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
SEGMENTS_DIR = GENERATED_DIR / "segments"
SEGMENTS_DIR.mkdir(exist_ok=True)

# ============ VIDEO GENERATION CONFIG ============
# Sora 2 supports: 4, 8, 12 seconds per clip
MAX_CLIP_DURATION = 12  # seconds
MAX_VIDEO_DURATION = 15 * 60  # 15 minutes in seconds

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
    target_duration: int = 60  # Target duration in seconds (default 1 minute)

class ProjectResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project_id: str
    user_id: str
    title: str
    prompt: str
    video_type: str
    target_duration: int
    status: str
    script: Optional[str] = None
    audio_url: Optional[str] = None
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    segments_completed: int = 0
    segments_total: int = 0
    created_at: datetime
    updated_at: datetime

class GenerateScriptRequest(BaseModel):
    project_id: str
    prompt: str
    target_duration: int = 60  # seconds

class GenerateAudioRequest(BaseModel):
    project_id: str
    text: str
    voice: str = "nova"  # OpenAI TTS voice
    model: str = "tts-1-hd"  # High quality

class GenerateVideoRequest(BaseModel):
    project_id: str
    prompt: str
    target_duration: int = 60  # seconds (up to 15 minutes = 900)
    size: str = "1280x720"

class VideoSegment(BaseModel):
    segment_id: str
    project_id: str
    sequence: int
    prompt: str
    duration: int
    status: str
    video_path: Optional[str] = None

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

def calculate_segments(target_duration: int) -> List[int]:
    """
    Calculate optimal segment durations for a target video length.
    Sora 2 supports: 4, 8, 12 seconds per clip.
    Returns list of segment durations.
    """
    if target_duration <= 0:
        return [4]
    
    # Cap at maximum duration (15 minutes)
    target_duration = min(target_duration, MAX_VIDEO_DURATION)
    
    segments = []
    remaining = target_duration
    
    while remaining > 0:
        if remaining >= 12:
            segments.append(12)
            remaining -= 12
        elif remaining >= 8:
            segments.append(8)
            remaining -= 8
        elif remaining >= 4:
            segments.append(4)
            remaining -= 4
        else:
            # For remaining < 4 seconds, use 4 second clip
            if len(segments) == 0:
                segments.append(4)
            break
    
    return segments

async def concatenate_videos(video_paths: List[str], output_path: str) -> bool:
    """
    Concatenate multiple video files using ffmpeg.
    """
    if not video_paths:
        return False
    
    if len(video_paths) == 1:
        # Just copy the single video
        subprocess.run(['cp', video_paths[0], output_path], check=True)
        return True
    
    try:
        # Create a file list for ffmpeg
        list_file = SEGMENTS_DIR / f"concat_list_{uuid.uuid4().hex[:8]}.txt"
        with open(list_file, 'w') as f:
            for path in video_paths:
                f.write(f"file '{path}'\n")
        
        # Concatenate using ffmpeg
        cmd = [
            'ffmpeg', '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', str(list_file),
            '-c', 'copy',
            output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        # Clean up list file
        list_file.unlink(missing_ok=True)
        
        if result.returncode != 0:
            logger.error(f"FFmpeg concat error: {result.stderr}")
            return False
        
        return True
    except Exception as e:
        logger.error(f"Video concatenation error: {e}")
        return False

async def merge_audio_video(video_path: str, audio_path: str, output_path: str) -> bool:
    """
    Merge audio track with video using ffmpeg.
    """
    try:
        cmd = [
            'ffmpeg', '-y',
            '-i', video_path,
            '-i', audio_path,
            '-c:v', 'copy',
            '-c:a', 'aac',
            '-map', '0:v:0',
            '-map', '1:a:0',
            '-shortest',
            output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            logger.error(f"FFmpeg merge error: {result.stderr}")
            return False
        
        return True
    except Exception as e:
        logger.error(f"Audio-video merge error: {e}")
        return False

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
        "role": "user",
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
    async with httpx.AsyncClient() as http_client:
        try:
            res = await http_client.get(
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
            "role": "user",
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
    
    # Validate target duration (max 15 minutes)
    target_duration = min(project.target_duration, MAX_VIDEO_DURATION)
    
    project_doc = {
        "project_id": project_id,
        "user_id": user["user_id"],
        "title": project.title,
        "prompt": project.prompt,
        "video_type": project.video_type,
        "target_duration": target_duration,
        "status": "draft",
        "script": None,
        "audio_url": None,
        "video_url": None,
        "thumbnail_url": None,
        "segments_completed": 0,
        "segments_total": 0,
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
        target_duration=target_duration,
        status="draft",
        segments_completed=0,
        segments_total=0,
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
            target_duration=p.get("target_duration", 60),
            status=p["status"],
            script=p.get("script"),
            audio_url=p.get("audio_url"),
            video_url=p.get("video_url"),
            thumbnail_url=p.get("thumbnail_url"),
            segments_completed=p.get("segments_completed", 0),
            segments_total=p.get("segments_total", 0),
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
        target_duration=project.get("target_duration", 60),
        status=project["status"],
        script=project.get("script"),
        audio_url=project.get("audio_url"),
        video_url=project.get("video_url"),
        thumbnail_url=project.get("thumbnail_url"),
        segments_completed=project.get("segments_completed", 0),
        segments_total=project.get("segments_total", 0),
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
    
    # Also delete segments
    await db.video_segments.delete_many({"project_id": project_id})
    
    return {"message": "Project deleted successfully"}

# ============ AI GENERATION ENDPOINTS ============

@ai_router.post("/generate-script")
async def generate_script(req: GenerateScriptRequest, user: dict = Depends(get_current_user)):
    """Generate a video script using GPT-5.2 optimized for segment generation"""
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
    
    # Calculate number of segments needed
    segments = calculate_segments(req.target_duration)
    num_segments = len(segments)
    
    try:
        chat = LlmChat(
            api_key=api_key,
            session_id=f"script_{req.project_id}",
            system_message=f"""You are a professional video scriptwriter for AI-generated videos.
            
You must create a script divided into exactly {num_segments} SCENES.
Each scene will be converted to a {segments[0]}-12 second video clip.

FORMAT YOUR RESPONSE EXACTLY LIKE THIS:

[SCENE 1]
VISUAL: Detailed description of what appears on screen (be specific, cinematic, Sora 2 compatible)
NARRATION: The voiceover text for this scene (if any)

[SCENE 2]
VISUAL: ...
NARRATION: ...

Continue for all {num_segments} scenes.

IMPORTANT RULES:
- Each VISUAL description must be self-contained and vivid
- Write for AI video generation (describe motion, lighting, camera angles)
- Narration should match the visual timing
- Keep each scene focused on ONE key moment
- Make it cinematic and engaging
- Total video duration target: {req.target_duration} seconds"""
        ).with_model("openai", "gpt-5.2")
        
        user_message = UserMessage(
            text=f"Create a {num_segments}-scene video script for: {req.prompt}"
        )
        
        script = await chat.send_message(user_message)
        
        # Update project with script and segment info
        await db.projects.update_one(
            {"project_id": req.project_id},
            {
                "$set": {
                    "script": script,
                    "target_duration": req.target_duration,
                    "segments_total": num_segments,
                    "status": "script_ready",
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }
            }
        )
        
        return {
            "script": script, 
            "status": "success",
            "segments_count": num_segments,
            "target_duration": req.target_duration
        }
    
    except Exception as e:
        error_str = str(e)
        logger.error(f"Script generation error: {error_str}")
        
        # Handle specific error cases
        if "budget" in error_str.lower() or "exceeded" in error_str.lower():
            raise HTTPException(
                status_code=402, 
                detail="Budget exceeded. Please add more balance to your Universal Key in Profile → Universal Key → Add Balance"
            )
        elif "401" in error_str or "unauthorized" in error_str.lower():
            raise HTTPException(
                status_code=401,
                detail="API key invalid or expired. Please check your Universal Key configuration."
            )
        
        raise HTTPException(status_code=500, detail=f"Script generation failed: {error_str}")

@ai_router.post("/generate-audio")
async def generate_audio(req: GenerateAudioRequest, user: dict = Depends(get_current_user)):
    """Generate audio using OpenAI TTS (HD quality)"""
    from emergentintegrations.llm.openai import OpenAITextToSpeech
    
    # Verify project ownership
    project = await db.projects.find_one(
        {"project_id": req.project_id, "user_id": user["user_id"]},
        {"_id": 0}
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="TTS service not configured")
    
    try:
        tts = OpenAITextToSpeech(api_key=api_key)
        
        # Split text if too long (4096 char limit)
        text = req.text
        audio_chunks = []
        
        while text:
            chunk = text[:4000]  # Leave some margin
            text = text[4000:]
            
            # Find a good break point
            if text and chunk[-1] not in '.!?\n':
                last_period = chunk.rfind('.')
                last_newline = chunk.rfind('\n')
                break_point = max(last_period, last_newline)
                if break_point > 0:
                    text = chunk[break_point+1:] + text
                    chunk = chunk[:break_point+1]
            
            audio_bytes = await tts.generate_speech(
                text=chunk.strip(),
                model=req.model,  # tts-1-hd for high quality
                voice=req.voice,
                response_format="mp3"
            )
            audio_chunks.append(audio_bytes)
        
        # Combine audio chunks if multiple
        if len(audio_chunks) == 1:
            final_audio = audio_chunks[0]
        else:
            # Save chunks and concatenate with ffmpeg
            chunk_files = []
            for i, chunk in enumerate(audio_chunks):
                chunk_path = AUDIO_DIR / f"{req.project_id}_chunk_{i}.mp3"
                with open(chunk_path, "wb") as f:
                    f.write(chunk)
                chunk_files.append(str(chunk_path))
            
            # Create concat file
            concat_file = AUDIO_DIR / f"{req.project_id}_concat.txt"
            with open(concat_file, 'w') as f:
                for path in chunk_files:
                    f.write(f"file '{path}'\n")
            
            final_path = AUDIO_DIR / f"{req.project_id}_audio.mp3"
            subprocess.run([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0',
                '-i', str(concat_file), '-c', 'copy', str(final_path)
            ], check=True)
            
            # Read final audio
            with open(final_path, 'rb') as f:
                final_audio = f.read()
            
            # Cleanup chunks
            for path in chunk_files:
                Path(path).unlink(missing_ok=True)
            concat_file.unlink(missing_ok=True)
        
        # Save final audio file
        audio_filename = f"{req.project_id}_audio.mp3"
        audio_path = AUDIO_DIR / audio_filename
        with open(audio_path, "wb") as f:
            f.write(final_audio)
        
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
        error_str = str(e)
        logger.error(f"Audio generation error: {error_str}")
        
        # Handle specific error cases
        if "budget" in error_str.lower() or "exceeded" in error_str.lower():
            raise HTTPException(
                status_code=402, 
                detail="Budget exceeded. Please add more balance to your Universal Key in Profile → Universal Key → Add Balance"
            )
        elif "401" in error_str or "unauthorized" in error_str.lower():
            raise HTTPException(
                status_code=401,
                detail="API key invalid or expired. Please check your Universal Key configuration."
            )
        elif "unusual_activity" in error_str.lower() or "abuse" in error_str.lower():
            raise HTTPException(
                status_code=403,
                detail="Service temporarily unavailable. Please try again later or contact support."
            )
        
        raise HTTPException(status_code=500, detail=f"Audio generation failed: {error_str}")

@ai_router.post("/generate-video")
async def generate_video(req: GenerateVideoRequest, background_tasks: BackgroundTasks, user: dict = Depends(get_current_user)):
    """Generate video using Sora 2 with multi-segment support for long videos"""
    # Verify project ownership
    project = await db.projects.find_one(
        {"project_id": req.project_id, "user_id": user["user_id"]},
        {"_id": 0}
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Calculate segments
    target_duration = min(req.target_duration, MAX_VIDEO_DURATION)
    segment_durations = calculate_segments(target_duration)
    num_segments = len(segment_durations)
    
    # Parse script for scene prompts
    script = project.get("script", "")
    scene_prompts = parse_script_scenes(script, req.prompt, num_segments)
    
    # Create segment records
    segments = []
    for i, (duration, prompt) in enumerate(zip(segment_durations, scene_prompts)):
        segment_id = f"seg_{uuid.uuid4().hex[:8]}"
        segment = {
            "segment_id": segment_id,
            "project_id": req.project_id,
            "sequence": i,
            "prompt": prompt,
            "duration": duration,
            "size": req.size,
            "status": "pending",
            "video_path": None,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.video_segments.insert_one(segment)
        segments.append(segment)
    
    # Update project status
    await db.projects.update_one(
        {"project_id": req.project_id},
        {
            "$set": {
                "status": "generating_video",
                "segments_total": num_segments,
                "segments_completed": 0,
                "target_duration": target_duration,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
        }
    )
    
    # Start video generation in background
    background_tasks.add_task(
        generate_video_segments_task,
        req.project_id,
        segments,
        req.size
    )
    
    return {
        "status": "generating",
        "message": f"Generando {num_segments} segmentos de video. Duración total: {target_duration}s",
        "segments_total": num_segments,
        "target_duration": target_duration
    }

def parse_script_scenes(script: str, default_prompt: str, num_segments: int) -> List[str]:
    """Parse script to extract scene visual descriptions"""
    import re
    
    prompts = []
    
    # Try to find [SCENE X] blocks
    scene_pattern = r'\[SCENE\s*\d*\][\s\S]*?VISUAL:\s*([\s\S]*?)(?=NARRATION:|$|\[SCENE)'
    matches = re.findall(scene_pattern, script, re.IGNORECASE)
    
    for match in matches:
        prompt = match.strip()
        if prompt:
            prompts.append(prompt[:500])  # Limit prompt length
    
    # If we didn't find enough scenes, use default prompt variations
    while len(prompts) < num_segments:
        variation = f"{default_prompt} - Part {len(prompts) + 1}"
        prompts.append(variation)
    
    return prompts[:num_segments]

async def generate_video_segments_task(project_id: str, segments: List[dict], size: str):
    """Background task for generating multiple video segments"""
    from emergentintegrations.llm.openai.video_generation import OpenAIVideoGeneration
    
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        logger.error("EMERGENT_LLM_KEY not configured")
        await db.projects.update_one(
            {"project_id": project_id},
            {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        return
    
    completed_segments = []
    
    for segment in segments:
        try:
            logger.info(f"Generating segment {segment['sequence']+1}/{len(segments)} for project {project_id}")
            
            # Update segment status
            await db.video_segments.update_one(
                {"segment_id": segment["segment_id"]},
                {"$set": {"status": "generating"}}
            )
            
            video_gen = OpenAIVideoGeneration(api_key=api_key)
            
            segment_filename = f"{project_id}_seg_{segment['sequence']:03d}.mp4"
            segment_path = str(SEGMENTS_DIR / segment_filename)
            
            video_bytes = video_gen.text_to_video(
                prompt=segment["prompt"],
                model="sora-2",
                size=size,
                duration=segment["duration"],
                max_wait_time=900  # 15 minutes timeout per segment
            )
            
            if video_bytes:
                video_gen.save_video(video_bytes, segment_path)
                
                # Update segment record
                await db.video_segments.update_one(
                    {"segment_id": segment["segment_id"]},
                    {"$set": {"status": "completed", "video_path": segment_path}}
                )
                
                completed_segments.append(segment_path)
                
                # Update project progress
                await db.projects.update_one(
                    {"project_id": project_id},
                    {
                        "$set": {
                            "segments_completed": len(completed_segments),
                            "updated_at": datetime.now(timezone.utc).isoformat()
                        }
                    }
                )
                
                logger.info(f"Segment {segment['sequence']+1} completed: {segment_path}")
            else:
                await db.video_segments.update_one(
                    {"segment_id": segment["segment_id"]},
                    {"$set": {"status": "error"}}
                )
                logger.error(f"Segment {segment['sequence']+1} generation returned no data")
        
        except Exception as e:
            logger.error(f"Segment {segment['sequence']+1} generation error: {e}")
            await db.video_segments.update_one(
                {"segment_id": segment["segment_id"]},
                {"$set": {"status": "error"}}
            )
    
    # Concatenate all completed segments
    if completed_segments:
        try:
            # Sort by sequence number
            completed_segments.sort()
            
            final_video_filename = f"{project_id}_video.mp4"
            final_video_path = str(VIDEOS_DIR / final_video_filename)
            
            success = await concatenate_videos(completed_segments, final_video_path)
            
            if success:
                video_url = f"/api/files/video/{final_video_filename}"
                
                # Check if we have audio to merge
                project = await db.projects.find_one({"project_id": project_id}, {"_id": 0})
                if project and project.get("audio_url"):
                    audio_path = AUDIO_DIR / f"{project_id}_audio.mp3"
                    if audio_path.exists():
                        merged_filename = f"{project_id}_final.mp4"
                        merged_path = str(VIDEOS_DIR / merged_filename)
                        
                        merge_success = await merge_audio_video(
                            final_video_path,
                            str(audio_path),
                            merged_path
                        )
                        
                        if merge_success:
                            video_url = f"/api/files/video/{merged_filename}"
                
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
                logger.info(f"Project {project_id} completed successfully")
            else:
                await db.projects.update_one(
                    {"project_id": project_id},
                    {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}}
                )
        except Exception as e:
            logger.error(f"Video concatenation error: {e}")
            await db.projects.update_one(
                {"project_id": project_id},
                {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}}
            )
    else:
        await db.projects.update_one(
            {"project_id": project_id},
            {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}}
        )

@ai_router.get("/voices")
async def get_voices(user: dict = Depends(get_current_user)):
    """Get available OpenAI TTS voices"""
    voices = [
        {"voice_id": "alloy", "name": "Alloy", "description": "Neutral, balanced"},
        {"voice_id": "ash", "name": "Ash", "description": "Clear, articulate"},
        {"voice_id": "coral", "name": "Coral", "description": "Warm, friendly"},
        {"voice_id": "echo", "name": "Echo", "description": "Smooth, calm"},
        {"voice_id": "fable", "name": "Fable", "description": "Expressive, storytelling"},
        {"voice_id": "nova", "name": "Nova", "description": "Energetic, upbeat"},
        {"voice_id": "onyx", "name": "Onyx", "description": "Deep, authoritative"},
        {"voice_id": "sage", "name": "Sage", "description": "Wise, measured"},
        {"voice_id": "shimmer", "name": "Shimmer", "description": "Bright, cheerful"}
    ]
    return {"voices": voices}

@ai_router.get("/status/{project_id}")
async def get_generation_status(project_id: str, user: dict = Depends(get_current_user)):
    """Get the current generation status of a project with segment details"""
    project = await db.projects.find_one(
        {"project_id": project_id, "user_id": user["user_id"]},
        {"_id": 0}
    )
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get segment details
    segments = await db.video_segments.find(
        {"project_id": project_id},
        {"_id": 0}
    ).sort("sequence", 1).to_list(100)
    
    return {
        "status": project.get("status"),
        "video_url": project.get("video_url"),
        "audio_url": project.get("audio_url"),
        "segments_completed": project.get("segments_completed", 0),
        "segments_total": project.get("segments_total", 0),
        "target_duration": project.get("target_duration", 60),
        "segments": [
            {
                "sequence": s["sequence"],
                "status": s["status"],
                "duration": s["duration"]
            } for s in segments
        ]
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
