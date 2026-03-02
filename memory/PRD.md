# Studio77 - AI Video Generation Platform

## Original Problem Statement
Build a free AI-powered website for creating hyper-realistic videos with audio from scripts. Key features: "swarm" of 77 AIs on a single prompt, copyright-free output, auto-upload to social media (YouTube, TikTok, Facebook, Instagram, X). Custom branding "CARBI DESIGNS", custom domain studio77.sytes.net.

## User Language
Spanish

## Tech Stack
- **Frontend**: React, Tailwind CSS, Shadcn/UI, Framer Motion
- **Backend**: FastAPI, Motor (MongoDB async), Pydantic
- **Database**: MongoDB
- **Video Processing**: ffmpeg (system)
- **AI Services**: GPT-5.2 (scripts), Sora 2 / Gemini Veo 3.1 (video), Edge TTS (free audio)

## Architecture
```
/app/backend/server.py          - All API routes + AI generation logic
/app/frontend/src/App.js        - React routing
/app/frontend/src/pages/        - LandingPage, LoginPage, RegisterPage, Dashboard, CreateProject, ProjectDetail
/app/frontend/src/contexts/     - AuthContext (JWT + Google Auth)
```

## What's Been Implemented
- [x] Full landing page with 77 agents branding
- [x] JWT auth (register/login) + Google OAuth
- [x] Multi-step creation wizard (4 steps: Idea → Script → Audio → Video)
- [x] Script generation with GPT-5.2
- [x] Audio generation with Edge TTS (FREE, no API key)
- [x] Video generation with Sora 2 and Gemini Veo 3.1
- [x] Long video support (up to 15 min) via segment splitting + ffmpeg concatenation
- [x] Audio-video merge with ffmpeg
- [x] Video/audio file serving and download
- [x] Project CRUD (create, read, list, delete)
- [x] Real-time generation status polling with segment progress
- [x] Partial completion handling (if some segments fail, concatenate the rest)
- [x] Retry logic for failed video segments (2 attempts per segment)
- [x] Async non-blocking video generation (run_in_executor for sync Sora/Veo/ffmpeg calls)
- [x] Google Analytics integration
- [x] "CARBI DESIGNS" signature in footer/sidebar
- [x] Social media share links on completed videos

## Testing Status (March 2, 2026)
- Backend: 17/17 tests passed (100%)
- Frontend: All UI flows verified working
- ffmpeg concatenation: Verified working manually
- Audio-video merge: Verified working

## Known Limitations
- Emergent LLM Key budget currently exceeded - video generation (Sora 2) and script generation (GPT-5.2) will fail until balance is added (Profile → Universal Key → Add Balance)
- Edge TTS audio generation works (free, no key needed)

## P0 - Resolved
- ffmpeg concatenation: Fixed async blocking (run_in_executor)
- Retry logic added for failed segments
- Partial completion handling (completed_partial status)

## P1 - Upcoming Tasks
- Custom domain setup (studio77.sytes.net via No-IP CNAME after deployment)

## P2 - Future Tasks
- Social media auto-upload API integration (YouTube, TikTok, Facebook, Instagram, X)
- Actual API integration for each platform (requires OAuth flows per platform)

## Key API Endpoints
- POST /api/auth/register, /api/auth/login, /api/auth/session
- GET /api/auth/me, POST /api/auth/logout
- POST /api/projects/, GET /api/projects/, GET /api/projects/{id}, DELETE /api/projects/{id}
- POST /api/ai/generate-script, /api/ai/generate-audio, /api/ai/generate-video
- GET /api/ai/voices, /api/ai/status/{project_id}
- GET /api/files/video/{filename}, /api/files/audio/{filename}
- GET /api/stats

## DB Collections
- users: {user_id, email, name, password, picture, role, created_at}
- projects: {project_id, user_id, title, prompt, video_type, target_duration, video_model, status, script, audio_url, video_url, segments_completed, segments_total, created_at, updated_at}
- video_segments: {segment_id, project_id, sequence, prompt, duration, size, video_model, status, video_path, created_at}
- user_sessions: {user_id, session_token, expires_at, created_at}
