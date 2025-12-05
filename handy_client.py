"""
The Handy API Client
Communicates with The Handy device via REST API v2
"""

import requests
import time
from typing import Optional, Dict, Any
from enum import IntEnum


class HandyMode(IntEnum):
    """Device modes"""
    HAMP = 0  # Handy Automatic Mode Protocol
    HSSP = 1  # Handy Synced Stream Protocol
    HDSP = 2  # Handy Direct Streaming Protocol
    MAINTENANCE = 3
    HBSP = 4


class HandyClient:
    """Client for controlling The Handy device"""
    
    def __init__(self, connection_key: str, base_url: str = "https://www.handyfeeling.com/api/handy/v2"):
        """
        Initialize Handy client
        
        Args:
            connection_key: Device connection key from Handy app
            base_url: API base URL
        """
        self.connection_key = connection_key
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'X-Connection-Key': connection_key,
            'Content-Type': 'application/json'
        })
        
        # State
        self.connected = False
        self.current_mode = None
        self.current_speed = 0
        self.device_info = {}
        
    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Make HTTP request to Handy API
        
        Args:
            method: HTTP method (GET, PUT, POST)
            endpoint: API endpoint
            data: Request payload
            
        Returns:
            Response data
            
        Raises:
            Exception: On API error
        """
        url = f"{self.base_url}/{endpoint}"
        
        try:
            if method == 'GET':
                response = self.session.get(url, timeout=10)
            elif method == 'PUT':
                response = self.session.put(url, json=data, timeout=10)
            elif method == 'POST':
                response = self.session.post(url, json=data, timeout=10)
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            # Check for errors
            if response.status_code == 502:
                raise Exception("Device not connected to internet")
            elif response.status_code == 504:
                raise Exception("Device timeout")
            elif response.status_code >= 400:
                raise Exception(f"API error {response.status_code}: {response.text}")
            
            return response.json()
            
        except requests.exceptions.Timeout:
            raise Exception("Request timeout - device may be offline")
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network error: {e}")
    
    def get_info(self) -> Dict[str, Any]:
        """
        Get device information
        
        Returns:
            Device info including firmware version, model, etc.
        """
        response = self._make_request('GET', 'info')
        self.device_info = response
        return response
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current device status
        
        Returns:
            Current mode, connected status, etc.
        """
        response = self._make_request('GET', 'status')
        return response
    
    def connect(self) -> bool:
        """
        Test connection to device
        
        Returns:
            True if connected successfully
        """
        try:
            info = self.get_info()
            status = self.get_status()
            
            self.connected = True
            self.current_mode = status.get('mode')
            
            print(f"✓ Connected to The Handy")
            print(f"  Model: {info.get('model', 'Unknown')}")
            print(f"  Firmware: {info.get('fwVersion', 'Unknown')}")
            print(f"  Current mode: {self.current_mode}")
            
            return True
            
        except Exception as e:
            print(f"✗ Failed to connect: {e}")
            self.connected = False
            return False
    
    def set_mode(self, mode: HandyMode) -> bool:
        """
        Set device mode
        
        Args:
            mode: Target mode (HAMP, HSSP, HDSP, etc.)
            
        Returns:
            True if mode set successfully
        """
        try:
            response = self._make_request('PUT', 'mode', {'mode': mode})
            
            result = response.get('result')
            if result == 0:  # SUCCESS_NEW_MODE
                print(f"✓ Mode changed to {mode.name}")
                self.current_mode = mode
                return True
            elif result == 1:  # SUCCESS_SAME_MODE
                print(f"✓ Already in {mode.name} mode")
                self.current_mode = mode
                return True
            else:
                print(f"✗ Failed to set mode: result={result}")
                return False
                
        except Exception as e:
            print(f"✗ Error setting mode: {e}")
            return False
    
    def hamp_start(self) -> bool:
        """
        Start HAMP motion
        
        Returns:
            True if started successfully
        """
        try:
            response = self._make_request('PUT', 'hamp/start')
            result = response.get('result')
            
            if result in [0, 1]:  # SUCCESS_NEW_STATE or SUCCESS_SAME_STATE
                print("✓ HAMP motion started")
                return True
            else:
                print(f"✗ Failed to start: result={result}")
                return False
                
        except Exception as e:
            print(f"✗ Error starting HAMP: {e}")
            return False
    
    def hamp_stop(self) -> bool:
        """
        Stop HAMP motion
        
        Returns:
            True if stopped successfully
        """
        try:
            response = self._make_request('PUT', 'hamp/stop')
            result = response.get('result')
            
            if result in [0, 1]:  # SUCCESS_NEW_STATE or SUCCESS_SAME_STATE
                print("✓ HAMP motion stopped")
                self.current_speed = 0
                return True
            else:
                print(f"✗ Failed to stop: result={result}")
                return False
                
        except Exception as e:
            print(f"✗ Error stopping HAMP: {e}")
            return False
    
    def set_speed(self, speed_percent: int) -> bool:
        """
        Set stroke speed (HAMP mode)
        
        Args:
            speed_percent: Speed from 0-100%
            
        Returns:
            True if speed set successfully
        """
        # Clamp speed to valid range
        speed_percent = max(0, min(100, speed_percent))
        
        try:
            response = self._make_request('PUT', 'hamp/velocity', {'velocity': speed_percent})
            result = response.get('result')
            
            if result in [0, 1, 2]:  # ACCEPTED, ROUNDED_DOWN, ROUNDED_UP
                self.current_speed = speed_percent
                return True
            else:
                print(f"✗ Failed to set speed: result={result}")
                return False
                
        except Exception as e:
            print(f"✗ Error setting speed: {e}")
            return False
    
    def set_stroke_zone(self, min_percent: int = 0, max_percent: int = 100) -> bool:
        """
        Set stroke zone (slide range)
        
        Args:
            min_percent: Minimum position (0-100%)
            max_percent: Maximum position (0-100%)
            
        Returns:
            True if zone set successfully
        """
        # Validate range
        min_percent = max(0, min(100, min_percent))
        max_percent = max(0, min(100, max_percent))
        
        if min_percent >= max_percent:
            print("✗ Invalid range: min must be less than max")
            return False
        
        try:
            # Try consolidated endpoint with min and max
            response = self._make_request('PUT', 'slide', {'min': min_percent, 'max': max_percent})
            
            if response.get('result') is not None:
                print(f"✓ Stroke zone set: {min_percent}% - {max_percent}%")
                return True
            else:
                return False
                
        except Exception as e:
            print(f"✗ Error setting stroke zone: {e}")
            return False
    
    def get_slide_settings(self) -> Dict[str, int]:
        """
        Get current slide settings
        
        Returns:
            Dict with 'min' and 'max' positions
        """
        try:
            response = self._make_request('GET', 'slide')
            return {
                'min': response.get('min', 0),
                'max': response.get('max', 100)
            }
        except Exception as e:
            print(f"✗ Error getting slide settings: {e}")
            return {'min': 0, 'max': 100}
    
    def emergency_stop(self) -> bool:
        """
        Emergency stop - immediately stop all motion
        
        Returns:
            True if stopped successfully
        """
        print("🚨 EMERGENCY STOP")
        return self.hamp_stop()
    
    def disconnect(self):
        """Clean up and disconnect"""
        if self.connected:
            try:
                self.hamp_stop()
            except:
                pass
        
        self.session.close()
        self.connected = False
        print("✓ Disconnected from The Handy")


# Example usage
if __name__ == "__main__":
    # Test with your connection key
    CONNECTION_KEY = "YOUR_CONNECTION_KEY_HERE"
    
    client = HandyClient(CONNECTION_KEY)
    
    if client.connect():
        # Set to HAMP mode
        client.set_mode(HandyMode.HAMP)
        
        # Set stroke zone (full range)
        client.set_stroke_zone(0, 100)
        
        # Start motion at 50% speed
        client.set_speed(50)
        client.hamp_start()
        
        # Run for 5 seconds
        time.sleep(5)
        
        # Stop
        client.hamp_stop()
        
        # Disconnect
        client.disconnect()
