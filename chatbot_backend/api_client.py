import os
import requests
import json
import urllib3
import logging

# Disable warnings for unverified HTTPS requests if the API uses self-signed certs
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)

class APIClient:
    def __init__(self, email, password, base_url="https://app.thaihunginfotech.com/api"):
        self.email = email
        self.password = password
        self.base_url = base_url
        self.access_token = None
        
    def login(self):
        """Authenticates with the API and stores the access token."""
        url = f"{self.base_url}/auth/login"
        payload = {
            "email": self.email,
            "password": self.password
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0"
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, verify=False, timeout=10)
            response.raise_for_status()
            data = response.json()
            if data.get("success") and "data" in data and "access_token" in data["data"]:
                self.access_token = data["data"]["access_token"]
                logger.info("Successfully authenticated with the ERP API.")
                return True
            else:
                logger.error(f"Login failed: {data.get('message')}")
                return False
        except Exception as e:
            logger.error(f"Error during login: {e}")
            return False

    def _get_headers(self):
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0"
        }

    def get_data(self, endpoint, params=None):
        """Generic method to fetch data from GET endpoints."""
        return self._make_request("GET", endpoint, params=params)

    def post_data(self, endpoint, data=None, files=None, is_json=True):
        """Generic method to send data to POST endpoints."""
        if is_json and not files:
            return self._make_request("POST", endpoint, json=data)
        else:
            return self._make_request("POST", endpoint, data=data, files=files)

    def patch_data(self, endpoint, data=None, files=None, is_json=True):
        """Generic method to send data to PATCH endpoints."""
        if is_json and not files:
            return self._make_request("PATCH", endpoint, json=data)
        else:
            return self._make_request("PATCH", endpoint, data=data, files=files)

    def put_data(self, endpoint, data=None, files=None, is_json=True):
        """Generic method to send data to PUT endpoints."""
        if is_json and not files:
            return self._make_request("PUT", endpoint, json=data)
        else:
            return self._make_request("PUT", endpoint, data=data, files=files)

    def delete_data(self, endpoint):
        """Generic method to call DELETE endpoints."""
        return self._make_request("DELETE", endpoint)

    def _convert_utc_to_local(self, data):
        """Recursively convert UTC strings (like 2026-03-01T17:00:00.000000Z) to Vietnam time (+7)"""
        import re
        from datetime import datetime, timedelta

        if isinstance(data, dict):
            return {k: self._convert_utc_to_local(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._convert_utc_to_local(item) for item in data]
        elif isinstance(data, str):
            # Nhận dạng chuỗi thời gian định dạng ISO UTC (kết thúc bằng Z)
            if 'T' in data and data.endswith('Z') and len(data) > 18:
                try:
                    base_str = data.split('.')[0] if '.' in data else data[:-1]
                    dt = datetime.strptime(base_str, "%Y-%m-%dT%H:%M:%S")
                    dt_local = dt + timedelta(hours=7)
                    # Trả về chuỗi ngày giờ dễ nhìn cho AI (VD: 2026-03-02 00:00:00)
                    return dt_local.strftime("%Y-%m-%d %H:%M:%S")
                except ValueError:
                    pass
        return data

    def _make_request(self, method, endpoint, **kwargs):
        """Internal helper to handle authentication and requests."""
        if not self.access_token:
            success = self.login()
            if not success:
                return {"error": "Authentication failed. Cannot call API."}
                
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        try:
            for attempt in range(2):
                # Ensure we don't send Content-Type header if sending files, 
                # as requests will set the correct boundary automatically.
                headers = self._get_headers()
                if "files" in kwargs and kwargs["files"]:
                    if "Content-Type" in headers:
                        del headers["Content-Type"]
                
                response = requests.request(method, url, headers=headers, verify=False, timeout=20, **kwargs)
                
                if response.status_code == 401 and attempt == 0:
                    logger.warning("Token might be expired, attempting to re-login...")
                    self.login()
                    continue
                
                if response.status_code == 204: # No Content
                    return {"success": True, "message": "Operation successful (204 No Content)."}
                    
                if not response.ok:
                    try:
                        error_data = response.json()
                        return {"error": f"API Error {response.status_code}", "details": error_data}
                    except:
                        return {"error": f"API Error {response.status_code}", "message": response.text[:500]}

                json_data = response.json()
                return self._convert_utc_to_local(json_data)
                
        except Exception as e:
            logger.error(f"Error during {method} request to {endpoint}: {e}")
            return {"error": f"Failed to {method} data from {endpoint}: {str(e)}"}
