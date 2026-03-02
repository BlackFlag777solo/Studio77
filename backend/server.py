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
import asyncio
import subprocess
import time

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'your-secret-key-change-in-production')
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 168

# Create the main app
app = FastAPI(title="Studio77 AI Video Generator")

# Create routers
api_router = APIRouter(prefix="/api")
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
projects_router = APIRouter(prefix="/projects", tags=["Projects"])
ai_router = APIRouter(prefix="/ai", tags=["AI Generation"])

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Create directories
GENERATED_DIR = ROOT_DIR / "generated"
GENERATED_DIR.mkdir(exist_ok=True)
VIDEOS_DIR = GENERATED_DIR / "videos"
VIDEOS_DIR.mkdir(exist_ok=True)
AUDIO_DIR = GENERATED_DIR / "audio"
AUDIO_DIR.mkdir(exist_ok=True)
SEGMENTS_DIR = GENERATED_DIR / "segments"
SEGMENTS_DIR.mkdir(exist_ok=True)

# Video generation config
MAX_VIDEO_DURATION = 15 * 60  # 15 minutes
SORA_CLIP_DURATION = 12  # Sora 2 max per clip
VEO_CLIP_DURATION = 8   # Veo 3.1 max per clip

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
    target_duration: int = 60
    video_model: Literal["sora-2", "veo-3.1"] = "sora-2"  # Choice of AI model

class ProjectResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project_id: str
    user_id: str
    title: str
    prompt: str
    video_type: str
    target_duration: int
    video_model: str
    status: str
    script: Optional[str] = None
    audio_url: Optional[str] = None
    video_url: Optional[str] = None
    segments_completed: int = 0
    segments_total: int = 0
    created_at: datetime
    updated_at: datetime

class GenerateScriptRequest(BaseModel):
    project_id: str
    prompt: str
    target_duration: int = 60

class GenerateAudioRequest(BaseModel):
    project_id: str
    text: str
    voice: str = "es-ES-AlvaroNeural"  # Default Spanish male voice (FREE)

class GenerateVideoRequest(BaseModel):
    project_id: str
    prompt: str
    target_duration: int = 60
    size: str = "1280x720"
    video_model: Literal["sora-2", "veo-3.1"] = "sora-2"

# ============ HELPER FUNCTIONS ============

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())

def create_token(user_id: str) -> str:
    payload = {"user_id": user_id, "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(request: Request) -> dict:
    session_token = request.cookies.get("session_token")
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.split(" ")[1]
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        payload = jwt.decode(session_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user = await db.users.find_one({"user_id": payload.get("user_id")}, {"_id": 0})
        if user:
            return user
    except jwt.PyJWTError:
        pass
    
    session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")
    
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

def calculate_segments(target_duration: int, model: str = "sora-2") -> List[int]:
    """Calculate optimal segment durations based on the model used."""
    target_duration = min(target_duration, MAX_VIDEO_DURATION)
    clip_duration = SORA_CLIP_DURATION if model == "sora-2" else VEO_CLIP_DURATION
    
    segments = []
    remaining = target_duration
    
    while remaining > 0:
        if remaining >= clip_duration:
            segments.append(clip_duration)
            remaining -= clip_duration
        elif remaining >= 4:
            segments.append(min(remaining, clip_duration))
            remaining = 0
        else:
            if len(segments) == 0:
                segments.append(4)
            break
    
    return segments

async def concatenate_videos(video_paths: List[str], output_path: str) -> bool:
    """Concatenate multiple video files using ffmpeg."""
    if not video_paths:
        return False
    
    if len(video_paths) == 1:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, lambda: subprocess.run(['cp', video_paths[0], output_path], check=True))
        return True
    
    try:
        list_file = SEGMENTS_DIR / f"concat_list_{uuid.uuid4().hex[:8]}.txt"
        with open(list_file, 'w') as f:
            for path in video_paths:
                f.write(f"file '{path}'\n")
        
        cmd = [
            'ffmpeg', '-y', '-f', 'concat', '-safe', '0',
            '-i', str(list_file),
            '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
            '-c:a', 'aac', '-b:a', '192k',
            '-movflags', '+faststart',
            output_path
        ]
        
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, lambda: subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        )
        list_file.unlink(missing_ok=True)
        
        if result.returncode != 0:
            logger.error(f"FFmpeg concat error: {result.stderr}")
            return False
        return True
    except Exception as e:
        logger.error(f"Video concatenation error: {e}")
        return False

async def merge_audio_video(video_path: str, audio_path: str, output_path: str) -> bool:
    """Merge audio track with video."""
    try:
        cmd = [
            'ffmpeg', '-y', '-i', video_path, '-i', audio_path,
            '-c:v', 'copy', '-c:a', 'aac', '-map', '0:v:0', '-map', '1:a:0',
            '-shortest', output_path
        ]
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, lambda: subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        )
        return result.returncode == 0
    except Exception as e:
        logger.error(f"Audio-video merge error: {e}")
        return False

# ============ AUTH ENDPOINTS ============

@auth_router.post("/register", response_model=TokenResponse)
async def register(user_data: UserCreate):
    existing = await db.users.find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user_doc = {
        "user_id": user_id, "email": user_data.email, "name": user_data.name,
        "password": hash_password(user_data.password), "picture": None, "role": "user",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.users.insert_one(user_doc)
    
    return TokenResponse(
        access_token=create_token(user_id),
        user=UserResponse(user_id=user_id, email=user_data.email, name=user_data.name, created_at=datetime.now(timezone.utc))
    )

@auth_router.post("/login", response_model=TokenResponse)
async def login(user_data: UserLogin):
    user = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if not user or not user.get("password") or not verify_password(user_data.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    created_at = user.get("created_at")
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)
    
    return TokenResponse(
        access_token=create_token(user["user_id"]),
        user=UserResponse(user_id=user["user_id"], email=user["email"], name=user["name"], picture=user.get("picture"), created_at=created_at)
    )

@auth_router.post("/session")
async def exchange_session(request: Request, response: Response):
    body = await request.json()
    session_id = body.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    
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
    
    email = data.get("email")
    user = await db.users.find_one({"email": email}, {"_id": 0})
    
    if not user:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        user = {"user_id": user_id, "email": email, "name": data.get("name", "User"), "picture": data.get("picture"), "role": "user", "created_at": datetime.now(timezone.utc).isoformat()}
        await db.users.insert_one(user)
    else:
        await db.users.update_one({"email": email}, {"$set": {"name": data.get("name"), "picture": data.get("picture")}})
        user["name"] = data.get("name")
        user["picture"] = data.get("picture")
    
    session_token = data.get("session_token")
    await db.user_sessions.insert_one({"user_id": user["user_id"], "session_token": session_token, "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(), "created_at": datetime.now(timezone.utc).isoformat()})
    
    response.set_cookie(key="session_token", value=session_token, httponly=True, secure=True, samesite="none", path="/", max_age=7*24*60*60)
    
    created_at = user.get("created_at")
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)
    return {"user_id": user["user_id"], "email": user["email"], "name": user["name"], "picture": user.get("picture"), "created_at": created_at.isoformat() if created_at else None}

@auth_router.get("/me", response_model=UserResponse)
async def get_me(user: dict = Depends(get_current_user)):
    created_at = user.get("created_at")
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)
    return UserResponse(user_id=user["user_id"], email=user["email"], name=user["name"], picture=user.get("picture"), created_at=created_at)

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
    target_duration = min(project.target_duration, MAX_VIDEO_DURATION)
    
    project_doc = {
        "project_id": project_id, "user_id": user["user_id"], "title": project.title,
        "prompt": project.prompt, "video_type": project.video_type, "target_duration": target_duration,
        "video_model": project.video_model, "status": "draft", "script": None, "audio_url": None,
        "video_url": None, "segments_completed": 0, "segments_total": 0,
        "created_at": now.isoformat(), "updated_at": now.isoformat()
    }
    await db.projects.insert_one(project_doc)
    
    return ProjectResponse(project_id=project_id, user_id=user["user_id"], title=project.title, prompt=project.prompt,
                          video_type=project.video_type, target_duration=target_duration, video_model=project.video_model,
                          status="draft", segments_completed=0, segments_total=0, created_at=now, updated_at=now)

@projects_router.get("/", response_model=List[ProjectResponse])
async def get_projects(user: dict = Depends(get_current_user)):
    projects = await db.projects.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(100)
    
    result = []
    for p in projects:
        created_at = p.get("created_at")
        updated_at = p.get("updated_at")
        if isinstance(created_at, str): created_at = datetime.fromisoformat(created_at)
        if isinstance(updated_at, str): updated_at = datetime.fromisoformat(updated_at)
        
        result.append(ProjectResponse(
            project_id=p["project_id"], user_id=p["user_id"], title=p["title"], prompt=p["prompt"],
            video_type=p["video_type"], target_duration=p.get("target_duration", 60),
            video_model=p.get("video_model", "sora-2"), status=p["status"], script=p.get("script"),
            audio_url=p.get("audio_url"), video_url=p.get("video_url"),
            segments_completed=p.get("segments_completed", 0), segments_total=p.get("segments_total", 0),
            created_at=created_at, updated_at=updated_at
        ))
    return result

@projects_router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str, user: dict = Depends(get_current_user)):
    project = await db.projects.find_one({"project_id": project_id, "user_id": user["user_id"]}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    created_at = project.get("created_at")
    updated_at = project.get("updated_at")
    if isinstance(created_at, str): created_at = datetime.fromisoformat(created_at)
    if isinstance(updated_at, str): updated_at = datetime.fromisoformat(updated_at)
    
    return ProjectResponse(
        project_id=project["project_id"], user_id=project["user_id"], title=project["title"],
        prompt=project["prompt"], video_type=project["video_type"], target_duration=project.get("target_duration", 60),
        video_model=project.get("video_model", "sora-2"), status=project["status"], script=project.get("script"),
        audio_url=project.get("audio_url"), video_url=project.get("video_url"),
        segments_completed=project.get("segments_completed", 0), segments_total=project.get("segments_total", 0),
        created_at=created_at, updated_at=updated_at
    )

@projects_router.delete("/{project_id}")
async def delete_project(project_id: str, user: dict = Depends(get_current_user)):
    result = await db.projects.delete_one({"project_id": project_id, "user_id": user["user_id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    await db.video_segments.delete_many({"project_id": project_id})
    return {"message": "Project deleted successfully"}

# ============ AI GENERATION ENDPOINTS ============

@ai_router.post("/generate-script")
async def generate_script(req: GenerateScriptRequest, user: dict = Depends(get_current_user)):
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    
    project = await db.projects.find_one({"project_id": req.project_id, "user_id": user["user_id"]}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="AI service not configured")
    
    video_model = project.get("video_model", "sora-2")
    segments = calculate_segments(req.target_duration, video_model)
    num_segments = len(segments)
    
    try:
        chat = LlmChat(
            api_key=api_key, session_id=f"script_{req.project_id}",
            system_message=f"""You are a professional video scriptwriter for AI-generated videos.
Create a script divided into exactly {num_segments} SCENES for a {req.target_duration} second video.

FORMAT:
[SCENE 1]
VISUAL: Detailed description for AI video generation (cinematic, specific, describe motion and lighting)
NARRATION: Voiceover text for this scene

Continue for all {num_segments} scenes. Each scene is {segments[0]} seconds."""
        ).with_model("openai", "gpt-5.2")
        
        script = await chat.send_message(UserMessage(text=f"Create a {num_segments}-scene video script for: {req.prompt}"))
        
        await db.projects.update_one(
            {"project_id": req.project_id},
            {"$set": {"script": script, "target_duration": req.target_duration, "segments_total": num_segments, "status": "script_ready", "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        
        return {"script": script, "status": "success", "segments_count": num_segments}
    except Exception as e:
        error_str = str(e)
        logger.error(f"Script generation error: {error_str}")
        if "budget" in error_str.lower() or "exceeded" in error_str.lower():
            raise HTTPException(status_code=402, detail="Budget exceeded. Add balance: Profile → Universal Key → Add Balance")
        raise HTTPException(status_code=500, detail=f"Script generation failed: {error_str}")

@ai_router.post("/generate-audio")
async def generate_audio(req: GenerateAudioRequest, user: dict = Depends(get_current_user)):
    """Generate audio using Edge TTS (FREE - Microsoft Neural Voices)"""
    import edge_tts
    
    project = await db.projects.find_one({"project_id": req.project_id, "user_id": user["user_id"]}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    try:
        # Map voice names to Edge TTS voices
        voice_map = {
            "es-male": "es-ES-AlvaroNeural",
            "es-female": "es-ES-ElviraNeural",
            "es-mx-male": "es-MX-JorgeNeural",
            "es-mx-female": "es-MX-DaliaNeural",
            "en-male": "en-US-GuyNeural",
            "en-female": "en-US-JennyNeural",
            "en-uk-male": "en-GB-RyanNeural",
            "en-uk-female": "en-GB-SoniaNeural",
        }
        
        # Get the voice or use default Spanish male
        voice = voice_map.get(req.voice, req.voice if "-" in req.voice else "es-ES-AlvaroNeural")
        
        audio_filename = f"{req.project_id}_audio.mp3"
        audio_path = AUDIO_DIR / audio_filename
        
        # Generate audio with Edge TTS
        communicate = edge_tts.Communicate(req.text, voice)
        await communicate.save(str(audio_path))
        
        audio_url = f"/api/files/audio/{audio_filename}"
        
        await db.projects.update_one(
            {"project_id": req.project_id}, 
            {"$set": {"audio_url": audio_url, "status": "audio_ready", "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        
        logger.info(f"Audio generated successfully with Edge TTS: {audio_filename}")
        return {"audio_url": audio_url, "status": "success", "voice": voice}
    
    except Exception as e:
        error_str = str(e)
        logger.error(f"Audio generation error: {error_str}")
        raise HTTPException(status_code=500, detail=f"Audio generation failed: {error_str}")

@ai_router.post("/generate-video")
async def generate_video(req: GenerateVideoRequest, background_tasks: BackgroundTasks, user: dict = Depends(get_current_user)):
    project = await db.projects.find_one({"project_id": req.project_id, "user_id": user["user_id"]}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    video_model = req.video_model
    target_duration = min(req.target_duration, MAX_VIDEO_DURATION)
    segment_durations = calculate_segments(target_duration, video_model)
    num_segments = len(segment_durations)
    
    script = project.get("script", "")
    scene_prompts = parse_script_scenes(script, req.prompt, num_segments)
    
    segments = []
    for i, (duration, prompt) in enumerate(zip(segment_durations, scene_prompts)):
        segment_id = f"seg_{uuid.uuid4().hex[:8]}"
        segment = {"segment_id": segment_id, "project_id": req.project_id, "sequence": i, "prompt": prompt,
                   "duration": duration, "size": req.size, "video_model": video_model, "status": "pending", "video_path": None,
                   "created_at": datetime.now(timezone.utc).isoformat()}
        await db.video_segments.insert_one(segment)
        segments.append(segment)
    
    await db.projects.update_one({"project_id": req.project_id}, {"$set": {"status": "generating_video", "segments_total": num_segments, "segments_completed": 0, "video_model": video_model, "updated_at": datetime.now(timezone.utc).isoformat()}})
    
    background_tasks.add_task(generate_video_segments_task, req.project_id, segments, req.size, video_model)
    
    model_name = "Sora 2" if video_model == "sora-2" else "Gemini Veo 3.1"
    return {"status": "generating", "message": f"Generando {num_segments} segmentos con {model_name}. Duración: {target_duration}s", "segments_total": num_segments, "video_model": video_model}

def parse_script_scenes(script: str, default_prompt: str, num_segments: int) -> List[str]:
    import re
    prompts = []
    scene_pattern = r'\[SCENE\s*\d*\][\s\S]*?VISUAL:\s*([\s\S]*?)(?=NARRATION:|$|\[SCENE)'
    matches = re.findall(scene_pattern, script, re.IGNORECASE)
    for match in matches:
        if match.strip(): prompts.append(match.strip()[:500])
    while len(prompts) < num_segments:
        prompts.append(f"{default_prompt} - Part {len(prompts) + 1}")
    return prompts[:num_segments]

async def generate_video_segments_task(project_id: str, segments: List[dict], size: str, video_model: str):
    """Background task for generating multiple video segments with either Sora 2 or Gemini Veo."""
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    
    if video_model == "veo-3.1" and not gemini_key:
        logger.error("GEMINI_API_KEY not configured for Veo")
        await db.projects.update_one({"project_id": project_id}, {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}})
        return
    
    if video_model == "sora-2" and not api_key:
        logger.error("EMERGENT_LLM_KEY not configured for Sora")
        await db.projects.update_one({"project_id": project_id}, {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}})
        return
    
    completed_segments = []
    
    for segment in segments:
        max_retries = 2
        for attempt in range(max_retries):
            try:
                logger.info(f"Generating segment {segment['sequence']+1}/{len(segments)} with {video_model} (attempt {attempt+1})")
                await db.video_segments.update_one({"segment_id": segment["segment_id"]}, {"$set": {"status": "generating"}})
                
                segment_filename = f"{project_id}_seg_{segment['sequence']:03d}.mp4"
                segment_path = str(SEGMENTS_DIR / segment_filename)
                
                if video_model == "veo-3.1":
                    success = await generate_with_veo(gemini_key, segment["prompt"], segment_path, size, segment["duration"])
                else:
                    success = await generate_with_sora(api_key, segment["prompt"], segment_path, size, segment["duration"])
                
                if success:
                    await db.video_segments.update_one({"segment_id": segment["segment_id"]}, {"$set": {"status": "completed", "video_path": segment_path}})
                    completed_segments.append(segment_path)
                    await db.projects.update_one({"project_id": project_id}, {"$set": {"segments_completed": len(completed_segments), "updated_at": datetime.now(timezone.utc).isoformat()}})
                    logger.info(f"Segment {segment['sequence']+1} completed")
                    break
                elif attempt < max_retries - 1:
                    logger.warning(f"Segment {segment['sequence']+1} failed, retrying...")
                    await asyncio.sleep(5)
                else:
                    await db.video_segments.update_one({"segment_id": segment["segment_id"]}, {"$set": {"status": "error"}})
            except Exception as e:
                logger.error(f"Segment {segment['sequence']+1} error (attempt {attempt+1}): {e}")
                if attempt >= max_retries - 1:
                    await db.video_segments.update_one({"segment_id": segment["segment_id"]}, {"$set": {"status": "error"}})
    
    # Concatenate all completed segments (even if some failed)
    if completed_segments:
        try:
            completed_segments.sort()
            final_video_filename = f"{project_id}_video.mp4"
            final_video_path = str(VIDEOS_DIR / final_video_filename)
            
            success = await concatenate_videos(completed_segments, final_video_path)
            
            if success:
                video_url = f"/api/files/video/{final_video_filename}"
                
                project = await db.projects.find_one({"project_id": project_id}, {"_id": 0})
                if project and project.get("audio_url"):
                    audio_path = AUDIO_DIR / f"{project_id}_audio.mp3"
                    if audio_path.exists():
                        merged_filename = f"{project_id}_final.mp4"
                        merged_path = str(VIDEOS_DIR / merged_filename)
                        if await merge_audio_video(final_video_path, str(audio_path), merged_path):
                            video_url = f"/api/files/video/{merged_filename}"
                
                final_status = "completed" if len(completed_segments) == len(segments) else "completed_partial"
                await db.projects.update_one({"project_id": project_id}, {"$set": {"video_url": video_url, "status": final_status, "updated_at": datetime.now(timezone.utc).isoformat()}})
                logger.info(f"Project {project_id} {final_status} with {len(completed_segments)}/{len(segments)} segments")
            else:
                await db.projects.update_one({"project_id": project_id}, {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}})
        except Exception as e:
            logger.error(f"Concatenation error: {e}")
            await db.projects.update_one({"project_id": project_id}, {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}})
    else:
        await db.projects.update_one({"project_id": project_id}, {"$set": {"status": "error", "updated_at": datetime.now(timezone.utc).isoformat()}})

async def generate_with_sora(api_key: str, prompt: str, output_path: str, size: str, duration: int) -> bool:
    """Generate video using OpenAI Sora 2 via emergentintegrations."""
    try:
        from emergentintegrations.llm.openai.video_generation import OpenAIVideoGeneration
        video_gen = OpenAIVideoGeneration(api_key=api_key)
        loop = asyncio.get_event_loop()
        video_bytes = await loop.run_in_executor(
            None, lambda: video_gen.text_to_video(prompt=prompt, model="sora-2", size=size, duration=duration, max_wait_time=900)
        )
        if video_bytes:
            await loop.run_in_executor(None, lambda: video_gen.save_video(video_bytes, output_path))
            return True
        return False
    except Exception as e:
        logger.error(f"Sora generation error: {e}")
        error_str = str(e)
        if "budget" in error_str.lower() or "exceeded" in error_str.lower() or "insufficient" in error_str.lower():
            logger.error("BUDGET EXCEEDED - User needs to add balance")
        return False

async def generate_with_veo(api_key: str, prompt: str, output_path: str, size: str, duration: int) -> bool:
    """Generate video using Google Gemini Veo 3.1."""
    try:
        from google import genai
        from google.genai import types
        
        client = genai.Client(api_key=api_key)
        
        aspect_ratio = "16:9"
        if "1024x1792" in size or "9:16" in size:
            aspect_ratio = "9:16"
        
        resolution = "720p"
        if "1920" in size or "1080" in size:
            resolution = "1080p"
        elif "3840" in size or "4k" in size.lower():
            resolution = "4k"
        
        config = types.GenerateVideosConfig(
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            number_of_videos=1,
        )
        
        loop = asyncio.get_event_loop()
        
        operation = await loop.run_in_executor(
            None, lambda: client.models.generate_videos(
                model="veo-3.1-generate-preview",
                prompt=prompt,
                config=config,
            )
        )
        
        max_polls = 180
        poll_count = 0
        while not operation.done and poll_count < max_polls:
            await asyncio.sleep(10)
            operation = await loop.run_in_executor(None, lambda: client.operations.get(operation))
            poll_count += 1
            if poll_count % 6 == 0:
                logger.info(f"Veo generation in progress... ({poll_count * 10}s)")
        
        if not operation.done:
            logger.error("Veo generation timeout")
            return False
        
        generated_video = operation.response.generated_videos[0]
        await loop.run_in_executor(None, lambda: client.files.download(file=generated_video.video))
        await loop.run_in_executor(None, lambda: generated_video.video.save(output_path))
        
        return True
    except Exception as e:
        logger.error(f"Veo generation error: {e}")
        return False

@ai_router.get("/voices")
async def get_voices(user: dict = Depends(get_current_user)):
    """Get available Edge TTS voices (FREE - Microsoft Neural)"""
    return {"voices": [
        # Spanish voices
        {"voice_id": "es-ES-AlvaroNeural", "name": "Alvaro", "description": "Español España - Masculino", "lang": "es"},
        {"voice_id": "es-ES-ElviraNeural", "name": "Elvira", "description": "Español España - Femenino", "lang": "es"},
        {"voice_id": "es-MX-JorgeNeural", "name": "Jorge", "description": "Español México - Masculino", "lang": "es"},
        {"voice_id": "es-MX-DaliaNeural", "name": "Dalia", "description": "Español México - Femenino", "lang": "es"},
        {"voice_id": "es-AR-TomasNeural", "name": "Tomás", "description": "Español Argentina - Masculino", "lang": "es"},
        {"voice_id": "es-CO-GonzaloNeural", "name": "Gonzalo", "description": "Español Colombia - Masculino", "lang": "es"},
        # English voices
        {"voice_id": "en-US-GuyNeural", "name": "Guy", "description": "English US - Male", "lang": "en"},
        {"voice_id": "en-US-JennyNeural", "name": "Jenny", "description": "English US - Female", "lang": "en"},
        {"voice_id": "en-US-AriaNeural", "name": "Aria", "description": "English US - Female Natural", "lang": "en"},
        {"voice_id": "en-GB-RyanNeural", "name": "Ryan", "description": "English UK - Male", "lang": "en"},
        {"voice_id": "en-GB-SoniaNeural", "name": "Sonia", "description": "English UK - Female", "lang": "en"},
        # Portuguese
        {"voice_id": "pt-BR-AntonioNeural", "name": "Antonio", "description": "Português Brasil - Masculino", "lang": "pt"},
        {"voice_id": "pt-BR-FranciscaNeural", "name": "Francisca", "description": "Português Brasil - Feminino", "lang": "pt"},
    ]}

@ai_router.get("/status/{project_id}")
async def get_generation_status(project_id: str, user: dict = Depends(get_current_user)):
    project = await db.projects.find_one({"project_id": project_id, "user_id": user["user_id"]}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    segments = await db.video_segments.find({"project_id": project_id}, {"_id": 0}).sort("sequence", 1).to_list(100)
    
    return {
        "status": project.get("status"), "video_url": project.get("video_url"), "audio_url": project.get("audio_url"),
        "segments_completed": project.get("segments_completed", 0), "segments_total": project.get("segments_total", 0),
        "video_model": project.get("video_model", "sora-2"),
        "segments": [{"sequence": s["sequence"], "status": s["status"], "duration": s["duration"]} for s in segments]
    }

# ============ FILE SERVING ============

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

# ============ STATS ============

@api_router.get("/stats")
async def get_stats():
    return {
        "total_users": await db.users.count_documents({}),
        "total_projects": await db.projects.count_documents({}),
        "completed_videos": await db.projects.count_documents({"status": "completed"}),
        "agents_online": 77
    }

# ============ INCLUDE ROUTERS ============

api_router.include_router(auth_router)
api_router.include_router(projects_router)
api_router.include_router(ai_router)
api_router.include_router(files_router)
app.include_router(api_router)

app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','), allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
