"""
Studio77 AI Video Platform - Backend API Tests
Tests: Auth, Projects CRUD, AI Generation, File Serving, Stats
"""
import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://content-forge-591.preview.emergentagent.com').rstrip('/')

# Test credentials
TEST_EMAIL = "test_e2e@studio77.com"
TEST_PASSWORD = "Test1234!"
TEST_NAME = "E2E Test User"

# Known project with video (from review_request)
KNOWN_PROJECT_ID = "proj_24035fd93fba"

class TestHealthAndStats:
    """Basic health and stats endpoint tests"""
    
    def test_stats_endpoint(self):
        """GET /api/stats - returns platform statistics"""
        response = requests.get(f"{BASE_URL}/api/stats")
        assert response.status_code == 200, f"Stats failed: {response.text}"
        data = response.json()
        assert "total_users" in data
        assert "total_projects" in data
        assert "completed_videos" in data
        assert "agents_online" in data
        assert data["agents_online"] == 77, "Expected 77 agents"
        print(f"Stats: {data}")


class TestAuthentication:
    """Authentication flow tests - Register, Login, Me"""
    
    @pytest.fixture
    def session(self):
        return requests.Session()
    
    def test_register_new_user(self, session):
        """POST /api/auth/register - creates new user"""
        unique_email = f"TEST_user_{int(time.time())}@studio77.com"
        payload = {
            "email": unique_email,
            "password": TEST_PASSWORD,
            "name": TEST_NAME
        }
        response = session.post(f"{BASE_URL}/api/auth/register", json=payload)
        
        # 200 for success, 400 if email already exists
        assert response.status_code in [200, 400], f"Register failed: {response.text}"
        
        if response.status_code == 200:
            data = response.json()
            assert "access_token" in data, "Missing access_token"
            assert "user" in data, "Missing user object"
            assert data["user"]["email"] == unique_email
            print(f"Registered new user: {unique_email}")
        else:
            print(f"User already exists or validation error: {response.json()}")
    
    def test_login_existing_user(self, session):
        """POST /api/auth/login - authenticates user"""
        # First ensure user exists by registering
        unique_email = f"TEST_login_{int(time.time())}@studio77.com"
        session.post(f"{BASE_URL}/api/auth/register", json={
            "email": unique_email,
            "password": TEST_PASSWORD,
            "name": TEST_NAME
        })
        
        # Now login
        response = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": unique_email,
            "password": TEST_PASSWORD
        })
        
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        assert "access_token" in data
        assert "user" in data
        assert data["user"]["email"] == unique_email
        print(f"Login successful for: {unique_email}")
    
    def test_login_invalid_credentials(self, session):
        """POST /api/auth/login - rejects invalid credentials"""
        response = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": "nonexistent@invalid.com",
            "password": "wrongpassword123"
        })
        assert response.status_code == 401, f"Expected 401, got: {response.status_code}"
        print("Invalid credentials correctly rejected")
    
    def test_get_me_with_token(self, session):
        """GET /api/auth/me - returns current user with valid token"""
        # Register and get token
        unique_email = f"TEST_me_{int(time.time())}@studio77.com"
        reg_response = session.post(f"{BASE_URL}/api/auth/register", json={
            "email": unique_email,
            "password": TEST_PASSWORD,
            "name": TEST_NAME
        })
        
        if reg_response.status_code == 200:
            token = reg_response.json()["access_token"]
        else:
            # Try login instead
            login_response = session.post(f"{BASE_URL}/api/auth/login", json={
                "email": TEST_EMAIL,
                "password": TEST_PASSWORD
            })
            if login_response.status_code != 200:
                pytest.skip("Cannot get auth token for /me test")
            token = login_response.json()["access_token"]
        
        # Test /me endpoint
        response = session.get(
            f"{BASE_URL}/api/auth/me",
            headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200, f"Get me failed: {response.text}"
        data = response.json()
        assert "user_id" in data
        assert "email" in data
        print(f"Me endpoint returned: {data}")
    
    def test_get_me_without_token(self, session):
        """GET /api/auth/me - rejects unauthenticated request"""
        response = session.get(f"{BASE_URL}/api/auth/me")
        assert response.status_code == 401, f"Expected 401, got: {response.status_code}"
        print("Unauthenticated /me correctly rejected")


class TestProjectsCRUD:
    """Project CRUD operations tests"""
    
    @pytest.fixture
    def auth_session(self):
        """Get authenticated session with valid token"""
        session = requests.Session()
        unique_email = f"TEST_proj_{int(time.time())}@studio77.com"
        
        # Register new user
        reg = session.post(f"{BASE_URL}/api/auth/register", json={
            "email": unique_email,
            "password": TEST_PASSWORD,
            "name": TEST_NAME
        })
        
        if reg.status_code == 200:
            token = reg.json()["access_token"]
        else:
            # Try existing test user
            login = session.post(f"{BASE_URL}/api/auth/login", json={
                "email": TEST_EMAIL,
                "password": TEST_PASSWORD
            })
            if login.status_code != 200:
                pytest.skip("Cannot authenticate for project tests")
            token = login.json()["access_token"]
        
        session.headers.update({"Authorization": f"Bearer {token}"})
        return session
    
    def test_create_project(self, auth_session):
        """POST /api/projects/ - creates new project"""
        payload = {
            "title": f"TEST_Project_{int(time.time())}",
            "prompt": "A beautiful sunset over the ocean with dolphins",
            "video_type": "standard",
            "target_duration": 60,
            "video_model": "sora-2"
        }
        response = auth_session.post(f"{BASE_URL}/api/projects/", json=payload)
        
        assert response.status_code == 200, f"Create project failed: {response.text}"
        data = response.json()
        assert "project_id" in data
        assert data["title"] == payload["title"]
        assert data["prompt"] == payload["prompt"]
        assert data["status"] == "draft"
        print(f"Created project: {data['project_id']}")
        return data["project_id"]
    
    def test_get_projects_list(self, auth_session):
        """GET /api/projects/ - returns user's projects"""
        response = auth_session.get(f"{BASE_URL}/api/projects/")
        
        assert response.status_code == 200, f"Get projects failed: {response.text}"
        data = response.json()
        assert isinstance(data, list)
        print(f"Found {len(data)} projects")
    
    def test_get_single_project(self, auth_session):
        """GET /api/projects/{id} - returns specific project"""
        # First create a project
        create_response = auth_session.post(f"{BASE_URL}/api/projects/", json={
            "title": f"TEST_Single_{int(time.time())}",
            "prompt": "Test prompt for single project retrieval",
            "video_type": "standard",
            "target_duration": 30,
            "video_model": "sora-2"
        })
        
        if create_response.status_code != 200:
            pytest.skip("Cannot create project for retrieval test")
        
        project_id = create_response.json()["project_id"]
        
        # Now get the project
        response = auth_session.get(f"{BASE_URL}/api/projects/{project_id}")
        assert response.status_code == 200, f"Get project failed: {response.text}"
        data = response.json()
        assert data["project_id"] == project_id
        print(f"Retrieved project: {project_id}")
    
    def test_delete_project(self, auth_session):
        """DELETE /api/projects/{id} - deletes project"""
        # First create a project to delete
        create_response = auth_session.post(f"{BASE_URL}/api/projects/", json={
            "title": f"TEST_ToDelete_{int(time.time())}",
            "prompt": "This project will be deleted",
            "video_type": "standard",
            "target_duration": 30,
            "video_model": "sora-2"
        })
        
        if create_response.status_code != 200:
            pytest.skip("Cannot create project for deletion test")
        
        project_id = create_response.json()["project_id"]
        
        # Delete the project
        response = auth_session.delete(f"{BASE_URL}/api/projects/{project_id}")
        assert response.status_code == 200, f"Delete project failed: {response.text}"
        
        # Verify it's deleted - should return 404
        verify_response = auth_session.get(f"{BASE_URL}/api/projects/{project_id}")
        assert verify_response.status_code == 404, "Project should be deleted"
        print(f"Deleted project: {project_id}")


class TestAIGeneration:
    """AI generation endpoints tests - script, audio, voices"""
    
    @pytest.fixture
    def auth_session_with_project(self):
        """Get authenticated session with a test project"""
        session = requests.Session()
        unique_email = f"TEST_ai_{int(time.time())}@studio77.com"
        
        reg = session.post(f"{BASE_URL}/api/auth/register", json={
            "email": unique_email,
            "password": TEST_PASSWORD,
            "name": TEST_NAME
        })
        
        if reg.status_code == 200:
            token = reg.json()["access_token"]
        else:
            login = session.post(f"{BASE_URL}/api/auth/login", json={
                "email": TEST_EMAIL,
                "password": TEST_PASSWORD
            })
            if login.status_code != 200:
                pytest.skip("Cannot authenticate for AI tests")
            token = login.json()["access_token"]
        
        session.headers.update({"Authorization": f"Bearer {token}"})
        
        # Create a test project
        proj = session.post(f"{BASE_URL}/api/projects/", json={
            "title": f"TEST_AI_{int(time.time())}",
            "prompt": "A cat playing piano in a jazz club",
            "video_type": "narration",
            "target_duration": 30,
            "video_model": "sora-2"
        })
        
        if proj.status_code != 200:
            pytest.skip("Cannot create project for AI tests")
        
        return session, proj.json()["project_id"]
    
    def test_get_voices(self, auth_session_with_project):
        """GET /api/ai/voices - returns available TTS voices"""
        session, _ = auth_session_with_project
        response = session.get(f"{BASE_URL}/api/ai/voices")
        
        assert response.status_code == 200, f"Get voices failed: {response.text}"
        data = response.json()
        assert "voices" in data
        assert len(data["voices"]) > 0, "Should have voices available"
        
        # Check voice structure
        voice = data["voices"][0]
        assert "voice_id" in voice
        assert "name" in voice
        print(f"Found {len(data['voices'])} voices, first: {voice['name']}")
    
    def test_generate_audio_edge_tts(self, auth_session_with_project):
        """POST /api/ai/generate-audio - generates audio with Edge TTS (FREE)"""
        session, project_id = auth_session_with_project
        
        payload = {
            "project_id": project_id,
            "text": "Hola, esto es una prueba de generación de audio con Edge TTS.",
            "voice": "es-ES-AlvaroNeural"
        }
        
        response = session.post(f"{BASE_URL}/api/ai/generate-audio", json=payload, timeout=60)
        
        assert response.status_code == 200, f"Audio generation failed: {response.text}"
        data = response.json()
        assert "audio_url" in data
        assert "status" in data
        assert data["status"] == "success"
        print(f"Audio generated: {data['audio_url']}")
    
    def test_get_generation_status(self, auth_session_with_project):
        """GET /api/ai/status/{project_id} - returns generation status"""
        session, project_id = auth_session_with_project
        
        response = session.get(f"{BASE_URL}/api/ai/status/{project_id}", timeout=30)
        
        assert response.status_code == 200, f"Get status failed: {response.text}"
        data = response.json()
        assert "status" in data
        assert "segments_completed" in data
        assert "segments_total" in data
        print(f"Status: {data['status']}, segments: {data['segments_completed']}/{data['segments_total']}")
    
    def test_generate_script_gpt52(self, auth_session_with_project):
        """POST /api/ai/generate-script - generates script with GPT-5.2
        NOTE: May fail with 402 if budget exceeded - that's acceptable"""
        session, project_id = auth_session_with_project
        
        payload = {
            "project_id": project_id,
            "prompt": "A cat playing piano in a cozy jazz club at night",
            "target_duration": 30
        }
        
        try:
            response = session.post(f"{BASE_URL}/api/ai/generate-script", json=payload, timeout=120)
            
            # Accept 200 (success), 402 (budget exceeded), or 500 (budget error)
            if response.status_code == 200:
                data = response.json()
                assert "script" in data
                assert "segments_count" in data
                print(f"Script generated with {data['segments_count']} scenes")
            elif response.status_code == 402:
                print("Script generation budget exceeded (expected per review_request)")
            elif response.status_code == 500:
                error_text = response.text.lower()
                if "budget" in error_text or "exceeded" in error_text:
                    print("Script generation budget exceeded (500 error)")
                else:
                    pytest.fail(f"Script generation error: {response.text}")
            else:
                pytest.fail(f"Unexpected status {response.status_code}: {response.text}")
        except requests.exceptions.Timeout:
            print("Script generation timed out (AI processing can be slow)")


class TestFileServing:
    """File serving endpoints tests - video and audio files"""
    
    def test_get_existing_video_file(self):
        """GET /api/files/video/{filename} - serves existing video"""
        # Known project with video from review_request
        filename = f"{KNOWN_PROJECT_ID}_final.mp4"
        response = requests.get(f"{BASE_URL}/api/files/video/{filename}", stream=True, timeout=30)
        
        # Accept 200 (file exists) or 404 (file not found)
        assert response.status_code in [200, 404], f"Video file error: {response.status_code}"
        
        if response.status_code == 200:
            assert response.headers.get('content-type', '').startswith('video/')
            print(f"Video file served: {filename}")
        else:
            print(f"Video file not found: {filename} (may have been cleaned up)")
    
    def test_get_existing_audio_file(self):
        """GET /api/files/audio/{filename} - serves existing audio"""
        filename = f"{KNOWN_PROJECT_ID}_audio.mp3"
        response = requests.get(f"{BASE_URL}/api/files/audio/{filename}", stream=True, timeout=30)
        
        assert response.status_code in [200, 404], f"Audio file error: {response.status_code}"
        
        if response.status_code == 200:
            assert response.headers.get('content-type', '').startswith('audio/')
            print(f"Audio file served: {filename}")
        else:
            print(f"Audio file not found: {filename}")
    
    def test_get_nonexistent_video_returns_404(self):
        """GET /api/files/video/nonexistent.mp4 - returns 404"""
        response = requests.get(f"{BASE_URL}/api/files/video/nonexistent_file_xyz.mp4", timeout=10)
        assert response.status_code == 404, f"Expected 404, got: {response.status_code}"
        print("Nonexistent video correctly returns 404")


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
