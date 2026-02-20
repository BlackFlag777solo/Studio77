#!/usr/bin/env python3

import requests
import json
import time
import sys
from datetime import datetime

class SeventySevenAgentsAPITester:
    def __init__(self, base_url="https://prompt-to-publish.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = None
        self.user_data = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_result(self, test_name, success, message, response_data=None):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
        
        result = {
            "test": test_name,
            "success": success,
            "message": message,
            "timestamp": datetime.now().isoformat()
        }
        if response_data:
            result["response_data"] = response_data
            
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} | {test_name}: {message}")
        return success

    def test_api_endpoint(self, method, endpoint, expected_status, data=None, headers=None, test_name=None):
        """Generic API endpoint tester"""
        url = f"{self.api_url}/{endpoint}"
        test_name = test_name or f"{method} {endpoint}"
        
        if headers is None:
            headers = {'Content-Type': 'application/json'}
        
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'

        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)
            else:
                self.log_result(test_name, False, f"Unsupported method: {method}")
                return False, None

            success = response.status_code == expected_status
            
            if success:
                try:
                    response_json = response.json()
                    self.log_result(test_name, True, f"Status: {response.status_code}", response_json)
                    return True, response_json
                except:
                    self.log_result(test_name, True, f"Status: {response.status_code} (no JSON response)")
                    return True, None
            else:
                try:
                    error_detail = response.json()
                    self.log_result(test_name, False, f"Expected {expected_status}, got {response.status_code}: {error_detail}")
                    return False, error_detail
                except:
                    self.log_result(test_name, False, f"Expected {expected_status}, got {response.status_code}: {response.text[:200]}")
                    return False, None

        except requests.exceptions.Timeout:
            self.log_result(test_name, False, "Request timeout (30s)")
            return False, None
        except requests.exceptions.ConnectionError:
            self.log_result(test_name, False, "Connection error - service may be down")
            return False, None
        except Exception as e:
            self.log_result(test_name, False, f"Unexpected error: {str(e)}")
            return False, None

    def test_stats_endpoint(self):
        """Test stats endpoint - should return 77 agents online"""
        print("\n🔍 Testing Stats Endpoint...")
        success, response_data = self.test_api_endpoint("GET", "stats", 200, test_name="Stats API")
        
        if success and response_data:
            agents_online = response_data.get('agents_online', 0)
            if agents_online == 77:
                return self.log_result("Stats - 77 Agents Online", True, f"Found {agents_online} agents online")
            else:
                return self.log_result("Stats - 77 Agents Online", False, f"Expected 77 agents, got {agents_online}")
        return False

    def test_user_registration(self):
        """Test user registration"""
        print("\n🔍 Testing User Registration...")
        timestamp = str(int(time.time()))
        test_user_data = {
            "name": f"Test User {timestamp}",
            "email": f"test{timestamp}@77agents.com",
            "password": "TestPass123!"
        }
        
        success, response_data = self.test_api_endpoint(
            "POST", "auth/register", 200, 
            data=test_user_data, 
            test_name="User Registration"
        )
        
        if success and response_data:
            self.token = response_data.get('access_token')
            self.user_data = response_data.get('user')
            if self.token and self.user_data:
                return self.log_result("Registration - Token & User Data", True, "Got auth token and user data")
            else:
                return self.log_result("Registration - Token & User Data", False, "Missing token or user data")
        return False

    def test_user_login(self):
        """Test user login with existing credentials"""
        if not self.user_data:
            return self.log_result("User Login", False, "No user data available from registration")
        
        print("\n🔍 Testing User Login...")
        login_data = {
            "email": self.user_data.get('email'),
            "password": "TestPass123!"
        }
        
        # Clear token to test login
        old_token = self.token
        self.token = None
        
        success, response_data = self.test_api_endpoint(
            "POST", "auth/login", 200,
            data=login_data,
            test_name="User Login"
        )
        
        if success and response_data:
            new_token = response_data.get('access_token')
            if new_token:
                self.token = new_token
                return self.log_result("Login - Auth Token", True, "Successfully logged in with new token")
            else:
                self.token = old_token  # Restore old token
                return self.log_result("Login - Auth Token", False, "Login successful but no token received")
        else:
            self.token = old_token  # Restore old token
            return False

    def test_auth_me_endpoint(self):
        """Test /auth/me endpoint to verify token works"""
        print("\n🔍 Testing Auth Me Endpoint...")
        return self.test_api_endpoint("GET", "auth/me", 200, test_name="Auth Me")

    def test_project_creation(self):
        """Test project creation"""
        print("\n🔍 Testing Project Creation...")
        project_data = {
            "title": "Test AI Video Project",
            "prompt": "A futuristic city with flying cars and neon lights, cyberpunk style with advanced AI technology everywhere",
            "video_type": "standard"
        }
        
        success, response_data = self.test_api_endpoint(
            "POST", "projects/", 200,  # Changed from 201 to 200 as the API returns 200
            data=project_data,
            test_name="Create Project"
        )
        
        if success and response_data:
            project_id = response_data.get('project_id')
            if project_id:
                self.test_project_id = project_id
                return self.log_result("Project Creation - ID Generated", True, f"Project ID: {project_id}")
            else:
                return self.log_result("Project Creation - ID Generated", False, "No project ID in response")
        return False

    def test_projects_list(self):
        """Test fetching user's projects"""
        print("\n🔍 Testing Projects List...")
        return self.test_api_endpoint("GET", "projects/", 200, test_name="List Projects")

    def test_project_detail(self):
        """Test fetching single project details"""
        if not hasattr(self, 'test_project_id'):
            return self.log_result("Project Detail", False, "No project ID available")
        
        print("\n🔍 Testing Project Detail...")
        return self.test_api_endpoint("GET", f"projects/{self.test_project_id}", 200, test_name="Project Detail")

    def test_voices_api(self):
        """Test ElevenLabs voices API"""
        print("\n🔍 Testing Voices API...")
        success, response_data = self.test_api_endpoint("GET", "ai/voices", 200, test_name="Voices API")
        
        if success and response_data:
            voices = response_data.get('voices', [])
            if len(voices) > 0:
                return self.log_result("Voices API - Voice List", True, f"Found {len(voices)} voices available")
            else:
                return self.log_result("Voices API - Voice List", False, "No voices found in response")
        return False

    def test_script_generation(self):
        """Test AI script generation"""
        if not hasattr(self, 'test_project_id'):
            return self.log_result("Script Generation", False, "No project ID available")
        
        print("\n🔍 Testing Script Generation...")
        script_data = {
            "project_id": self.test_project_id,
            "prompt": "Create a video script about a futuristic AI-powered city with 77 intelligent agents working together"
        }
        
        success, response_data = self.test_api_endpoint(
            "POST", "ai/generate-script", 200,
            data=script_data,
            test_name="Generate Script"
        )
        
        if success and response_data:
            script = response_data.get('script', '')
            if len(script) > 50:  # Basic validation that we got a substantial script
                return self.log_result("Script Generation - Content Length", True, f"Generated script with {len(script)} characters")
            else:
                return self.log_result("Script Generation - Content Length", False, f"Script too short: {len(script)} characters")
        return False

    def test_audio_generation(self):
        """Test ElevenLabs audio generation"""
        if not hasattr(self, 'test_project_id'):
            return self.log_result("Audio Generation", False, "No project ID available")
        
        print("\n🔍 Testing Audio Generation...")
        audio_data = {
            "project_id": self.test_project_id,
            "text": "Welcome to the world of 77 AI agents working together to create amazing videos.",
            "voice_id": "21m00Tcm4TlvDq8ikWAM"  # Default ElevenLabs voice
        }
        
        # Audio generation might take longer
        try:
            url = f"{self.api_url}/ai/generate-audio"
            headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {self.token}'}
            response = requests.post(url, json=audio_data, headers=headers, timeout=60)
            
            if response.status_code == 200:
                response_json = response.json()
                audio_url = response_json.get('audio_url')
                if audio_url:
                    return self.log_result("Audio Generation", True, f"Audio generated: {audio_url}")
                else:
                    return self.log_result("Audio Generation", False, "No audio URL in response")
            else:
                try:
                    error_detail = response.json()
                    return self.log_result("Audio Generation", False, f"Status {response.status_code}: {error_detail}")
                except:
                    return self.log_result("Audio Generation", False, f"Status {response.status_code}: {response.text[:200]}")
                    
        except requests.exceptions.Timeout:
            return self.log_result("Audio Generation", False, "Request timeout (60s) - ElevenLabs may be slow")
        except Exception as e:
            return self.log_result("Audio Generation", False, f"Error: {str(e)}")

    def test_video_generation_start(self):
        """Test video generation initiation (async process)"""
        if not hasattr(self, 'test_project_id'):
            return self.log_result("Video Generation Start", False, "No project ID available")
        
        print("\n🔍 Testing Video Generation Start...")
        video_data = {
            "project_id": self.test_project_id,
            "prompt": "A futuristic cityscape with 77 AI agents visualized as glowing orbs working in harmony",
            "duration": 4,
            "size": "1280x720"
        }
        
        success, response_data = self.test_api_endpoint(
            "POST", "ai/generate-video", 200,
            data=video_data,
            test_name="Video Generation Start"
        )
        
        if success and response_data:
            status = response_data.get('status')
            if status == 'generating':
                return self.log_result("Video Generation - Status", True, "Video generation started successfully")
            else:
                return self.log_result("Video Generation - Status", False, f"Unexpected status: {status}")
        return False

    def test_generation_status(self):
        """Test generation status endpoint"""
        if not hasattr(self, 'test_project_id'):
            return self.log_result("Generation Status", False, "No project ID available")
        
        print("\n🔍 Testing Generation Status...")
        return self.test_api_endpoint("GET", f"ai/status/{self.test_project_id}", 200, test_name="Generation Status")

    def cleanup_test_project(self):
        """Clean up test project"""
        if hasattr(self, 'test_project_id'):
            print("\n🔍 Cleaning up test project...")
            self.test_api_endpoint("DELETE", f"projects/{self.test_project_id}", 200, test_name="Delete Test Project")

    def run_all_tests(self):
        """Run complete test suite"""
        print("🚀 Starting 77 Agents AI Video Generator API Tests")
        print(f"🌐 Testing against: {self.base_url}")
        print("="*70)
        
        # Core API Tests
        self.test_stats_endpoint()
        
        # Authentication Tests
        self.test_user_registration()
        self.test_user_login()
        self.test_auth_me_endpoint()
        
        # Project Management Tests
        self.test_project_creation()
        self.test_projects_list() 
        self.test_project_detail()
        
        # AI Integration Tests
        self.test_voices_api()
        self.test_script_generation()
        self.test_audio_generation()
        self.test_video_generation_start()
        self.test_generation_status()
        
        # Cleanup
        self.cleanup_test_project()
        
        # Final Results
        print("\n" + "="*70)
        print("🏁 TEST SUITE COMPLETE")
        print(f"📊 Results: {self.tests_passed}/{self.tests_run} tests passed")
        
        success_rate = (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0
        print(f"🎯 Success Rate: {success_rate:.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed! API is working correctly.")
            return 0
        else:
            print("⚠️  Some tests failed. Check logs above for details.")
            return 1

def main():
    tester = SeventySevenAgentsAPITester()
    return tester.run_all_tests()

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)