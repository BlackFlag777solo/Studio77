# 77 Agents - AI Video Generator Platform

## Original Problem Statement
Plataforma web con inteligencia artificial capaz de crear vídeos con audio, videos de música, con calidad hiperrealistas a partir de un guión preestablecido. Totalmente gratuito. Un ejército de 77 IAs se encargan de generar el audio, el video, los modelos a gran velocidad. Copyright libre en todo el contenido.

## User Personas
1. **Creadores de Contenido**: YouTubers, TikTokers que necesitan videos virales rápidamente
2. **Social Media Marketers**: Profesionales que crean contenido para múltiples plataformas
3. **Emprendedores**: Personas que quieren crear contenido sin equipo de producción

## Core Requirements
- [x] Generación de video con Sora 2 (OpenAI)
- [x] Generación de voz con ElevenLabs
- [x] Generación de script con GPT-5.2
- [x] Autenticación (JWT + Google OAuth)
- [x] Dashboard con proyectos
- [x] Wizard de creación en 4 pasos
- [x] Descarga manual para redes sociales
- [x] Concepto "77 Agentes IA" visible en toda la UI

## Architecture
- **Frontend**: React + Tailwind CSS + Framer Motion + tsparticles
- **Backend**: FastAPI + MongoDB + Motor
- **Integrations**: 
  - OpenAI Sora 2 (video)
  - ElevenLabs (audio/voice)
  - GPT-5.2 (script generation)
  - Emergent Google Auth

## What's Been Implemented (Jan 2026)
- Landing page con partículas representando 77 agentes
- Registro/Login con email y Google OAuth
- Dashboard con widget "77/77 Agentes Online"
- Wizard de creación: Idea → Script → Audio → Video
- Generación de script con GPT-5.2
- Generación de audio con ElevenLabs
- Generación de video con Sora 2 (background task)
- Página de detalle de proyecto con descarga
- Links a redes sociales para publicación manual

## Prioritized Backlog

### P0 (Critical) - Done
- [x] Core authentication
- [x] Project CRUD
- [x] AI integrations (GPT, ElevenLabs, Sora)

### P1 (High) - Next
- [ ] Video+Audio merge (ffmpeg)
- [ ] Project thumbnail generation
- [ ] Better loading states during AI generation

### P2 (Medium) - Future
- [ ] Video gallery with filters
- [ ] User settings/preferences
- [ ] API key management (own keys)
- [ ] Batch video generation

### P3 (Low) - Ideas
- [ ] Social media API integrations (automatic upload)
- [ ] Collaborative projects
- [ ] Templates/presets
- [ ] Video editing capabilities

## Next Tasks
1. Implement video+audio merge using ffmpeg
2. Add thumbnail generation for projects
3. Improve UX during long AI generation processes
4. Add progress polling for video generation status
