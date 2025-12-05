"""
Heart Rate Monitor Server with AI-Controlled Edging
Reads heart rate data from ESP32 via serial and broadcasts via WebSocket
Controls The Handy device using AI-based edging algorithm
"""

import asyncio
import json
import re
import serial
import websockets
from datetime import datetime
from pathlib import Path
import sys

# Import Handy and AI modules
from handy_client import HandyClient, HandyMode
from ai_controller import AIController, ControlMode

class HeartRateServer:
    def __init__(self, config_file='config.json'):
        # Load configuration
        with open(config_file, 'r') as f:
            self.config = json.load(f)
        
        self.serial_port = self.config['serial_port']
        self.baud_rate = self.config['baud_rate']
        self.websocket_port = self.config['websocket_port']
        self.data_dir = Path(self.config['data_directory'])
        
        # Create data directory if it doesn't exist
        self.data_dir.mkdir(exist_ok=True)
        
        # State
        self.clients = set()
        self.recording = False
        self.current_session_file = None
        self.serial_connection = None
        self.latest_heart_rate = 0
        self.sensor_contact = False
        
        # Handy and AI components
        self.handy_client = None
        self.ai_controller = None
        self.ai_active = False
        self.control_loop_task = None
        
        # Pattern to extract heart rate from serial output
        # Matches: "❤️  Herzfrequenz: 75 bpm"
        self.hr_pattern = re.compile(r'Herzfrequenz:\s*(\d+)\s*bpm')
        self.contact_pattern = re.compile(r'Sensor:\s*(.*?)(?:\||$)')
    
    async def connect_serial(self):
        """Connect to ESP32 via serial port"""
        try:
            self.serial_connection = serial.Serial(
                port=self.serial_port,
                baudrate=self.baud_rate,
                timeout=1
            )
            print(f"✓ Connected to {self.serial_port} at {self.baud_rate} baud")
            return True
        except serial.SerialException as e:
            print(f"✗ Failed to connect to {self.serial_port}: {e}")
            return False
    
    def parse_serial_line(self, line):
        """Parse a line from serial output"""
        try:
            # Extract heart rate
            hr_match = self.hr_pattern.search(line)
            if hr_match:
                self.latest_heart_rate = int(hr_match.group(1))
                
                # Extract sensor contact status
                contact_match = self.contact_pattern.search(line)
                if contact_match:
                    contact_text = contact_match.group(1).strip()
                    self.sensor_contact = 'OK' in contact_text or 'Kontakt' in contact_text
                else:
                    self.sensor_contact = True  # Assume contact if not specified
                
                return True
        except Exception as e:
            print(f"Error parsing line: {e}")
        return False
    
    async def read_serial(self):
        """Continuously read from serial port"""
        while True:
            try:
                if self.serial_connection and self.serial_connection.in_waiting:
                    line = self.serial_connection.readline().decode('utf-8', errors='ignore').strip()
                    if line:
                        print(f"Serial: {line}")
                        if self.parse_serial_line(line):
                            # Broadcast to all connected clients
                            await self.broadcast_data()
                            
                            # Record if recording is active
                            if self.recording and self.current_session_file:
                                self.record_data()
                
                await asyncio.sleep(0.1)
            except Exception as e:
                print(f"Serial read error: {e}")
                await asyncio.sleep(1)
    
    def record_data(self):
        """Record current data to CSV file"""
        try:
            timestamp = datetime.now().isoformat()
            with open(self.current_session_file, 'a', encoding='utf-8') as f:
                f.write(f"{timestamp},{self.latest_heart_rate},{self.sensor_contact}\n")
        except Exception as e:
            print(f"Recording error: {e}")
    
    async def broadcast_data(self):
        """Broadcast current heart rate to all connected clients"""
        if self.clients:
            message = json.dumps({
                'type': 'heartrate',
                'value': self.latest_heart_rate,
                'sensor_contact': self.sensor_contact,
                'timestamp': datetime.now().isoformat(),
                'recording': self.recording
            })
            
            # Send to all clients
            websockets.broadcast(self.clients, message)
    
    def start_recording(self):
        """Start a new recording session"""
        if not self.recording:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = self.data_dir / f"heart_rate_{timestamp}.csv"
            self.current_session_file = filename
            
            # Write CSV header
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("Timestamp,Heart Rate (bpm),Sensor Contact\n")
            
            self.recording = True
            print(f"✓ Recording started: {filename}")
            return str(filename)
        return None
    
    def stop_recording(self):
        """Stop current recording session"""
        if self.recording:
            self.recording = False
            filename = str(self.current_session_file)
            print(f"✓ Recording stopped: {filename}")
            return filename
        return None
    
    async def handle_client(self, websocket):
        """Handle WebSocket client connection"""
        self.clients.add(websocket)
        print(f"✓ Client connected. Total clients: {len(self.clients)}")
        
        try:
            # Send current state to new client
            await websocket.send(json.dumps({
                'type': 'status',
                'connected': self.serial_connection is not None,
                'recording': self.recording,
                'heartrate': self.latest_heart_rate
            }))
            
            # Handle incoming messages
            async for message in websocket:
                try:
                    data = json.loads(message)
                    command = data.get('command')
                    
                    if command == 'start_recording':
                        filename = self.start_recording()
                        await websocket.send(json.dumps({
                            'type': 'recording_started',
                            'filename': filename
                        }))
                    
                    elif command == 'stop_recording':
                        filename = self.stop_recording()
                        await websocket.send(json.dumps({
                            'type': 'recording_stopped',
                            'filename': filename
                        }))
                    
                    elif command == 'get_status':
                        await websocket.send(json.dumps({
                            'type': 'status',
                            'connected': self.serial_connection is not None,
                            'recording': self.recording,
                            'heartrate': self.latest_heart_rate
                        }))
                    
                    # Handy commands
                    elif command == 'handy_connect':
                        await self.handle_handy_connect(websocket, data)
                    
                    elif command == 'handy_disconnect':
                        await self.handle_handy_disconnect(websocket)
                    
                    elif command == 'ai_start':
                        await self.handle_ai_start(websocket, data)
                    
                    elif command == 'ai_stop':
                        await self.handle_ai_stop(websocket)
                    
                    elif command == 'ai_trigger_orgasm':
                        await self.handle_ai_trigger_orgasm(websocket)
                    elif command == 'ai_report_orgasm':
                        await self.handle_ai_report_orgasm(websocket)
                    
                    elif command == 'ai_set_threshold':
                        await self.handle_ai_set_threshold(websocket, data)
                    
                    elif command == 'set_max_speed':
                        await self.handle_set_max_speed(websocket, data)
                    
                    elif command == 'set_stroke_length':
                        await self.handle_set_stroke_length(websocket, data)
                    
                    elif command == 'get_ai_config':
                        await self.handle_get_ai_config(websocket)
                    
                    elif command == 'manual_control':
                        await self.handle_manual_control(websocket, data)
                
                except json.JSONDecodeError:
                    print(f"Invalid JSON received: {message}")
        
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.remove(websocket)
            print(f"✗ Client disconnected. Total clients: {len(self.clients)}")
    
    # ===== Handy Control Methods =====
    async def handle_handy_connect(self, websocket, data):
        """Connect to The Handy device"""
        try:
            connection_key = data.get('connection_key')
            if not connection_key:
                await websocket.send(json.dumps({
                    'type': 'handy_error',
                    'error': 'Connection key required'
                }))
                return
            
            # Create Handy client
            handy_config = self.config.get('handy', {})
            base_url = handy_config.get('api_base_url', 'https://www.handyfeeling.com/api/handy/v2')
            
            self.handy_client = HandyClient(connection_key, base_url)
            
            # Connect
            if self.handy_client.connect():
                # Set to HAMP mode
                self.handy_client.set_mode(HandyMode.HAMP)
                
                # Initialize AI controller
                ai_config = self.config.get('ai', {})
                ai_config['safety_max_speed'] = handy_config.get('safety_max_speed', 80)
                self.ai_controller = AIController(ai_config)
                
                await websocket.send(json.dumps({
                    'type': 'handy_connected',
                    'info': self.handy_client.device_info
                }))
                
                # Broadcast status to all clients
                await self.broadcast_handy_status()
            else:
                await websocket.send(json.dumps({
                    'type': 'handy_error',
                    'error': 'Failed to connect to device'
                }))
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'handy_error',
                'error': str(e)
            }))
    
    async def handle_handy_disconnect(self, websocket):
        """Disconnect from The Handy"""
        try:
            if self.ai_active:
                await self.handle_ai_stop(websocket)
            
            if self.handy_client:
                self.handy_client.disconnect()
                self.handy_client = None
            
            self.ai_controller = None
            
            await websocket.send(json.dumps({
                'type': 'handy_disconnected'
            }))
            
            await self.broadcast_handy_status()
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'handy_error',
                'error': str(e)
            }))
    
    async def handle_ai_start(self, websocket, data):
        """Start AI control"""
        try:
            if not self.handy_client or not self.ai_controller:
                await websocket.send(json.dumps({
                    'type': 'ai_error',
                    'error': 'Handy not connected'
                }))
                return
            
            mode = data.get('mode', 'edging')
            control_mode = ControlMode.EDGING if mode == 'edging' else ControlMode.LEARNING
            
            # Start AI session with handy_client for stroke zone setup
            self.ai_controller.start_session(control_mode, self.handy_client)
            self.ai_active = True
            
            # Start device
            self.handy_client.hamp_start()
            
            # Start control loop
            if not self.control_loop_task or self.control_loop_task.done():
                self.control_loop_task = asyncio.create_task(self.ai_control_loop())
            
            await websocket.send(json.dumps({
                'type': 'ai_started',
                'mode': mode
            }))
            
            await self.broadcast_ai_status()
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'ai_error',
                'error': str(e)
            }))
    
    async def handle_ai_stop(self, websocket):
        """Stop AI control"""
        try:
            self.ai_active = False
            
            if self.ai_controller:
                self.ai_controller.stop_session()
            
            if self.handy_client:
                self.handy_client.hamp_stop()
            
            if self.control_loop_task:
                self.control_loop_task.cancel()
                self.control_loop_task = None
            
            await websocket.send(json.dumps({
                'type': 'ai_stopped'
            }))
            
            await self.broadcast_ai_status()
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'ai_error',
                'error': str(e)
            }))
    
    async def handle_ai_trigger_orgasm(self, websocket):
        """Trigger orgasm sequence"""
        try:
            if not self.ai_controller or not self.ai_active:
                await websocket.send(json.dumps({
                    'type': 'ai_error',
                    'error': 'AI not active'
                }))
                return
            
            self.ai_controller.trigger_orgasm()
            
            await websocket.send(json.dumps({
                'type': 'orgasm_triggered'
            }))
            
            await self.broadcast_ai_status()
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'ai_error',
                'error': str(e)
            }))
    
    async def handle_ai_report_orgasm(self, websocket):
        """User reported orgasm - update learning and cooldown"""
        try:
            if self.ai_controller:
                # Pass current HR if available
                current_hr = self.latest_heart_rate if self.latest_heart_rate else 0
                self.ai_controller.report_orgasm(current_hr)
                await self.broadcast_ai_status()
        except Exception as e:
            print(f"Error handling orgasm report: {e}")

    async def handle_ai_set_threshold(self, websocket, data):
        """Set AI threshold"""
        try:
            if not self.ai_controller:
                await websocket.send(json.dumps({
                    'type': 'ai_error',
                    'error': 'AI controller not initialized'
                }))
                return
            
            threshold = data.get('threshold')
            if threshold:
                self.ai_controller.set_threshold(int(threshold))
                
                await websocket.send(json.dumps({
                    'type': 'threshold_set',
                    'threshold': threshold
                }))
                
                await self.broadcast_ai_status()
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'ai_error',
                'error': str(e)
            }))
    
    async def handle_manual_control(self, websocket, data):
        """Manual speed control"""
        try:
            if not self.handy_client:
                await websocket.send(json.dumps({
                    'type': 'handy_error',
                    'error': 'Handy not connected'
                }))
                return
            
            speed = data.get('speed', 0)
            self.handy_client.set_speed(int(speed))
            
            await websocket.send(json.dumps({
                'type': 'speed_set',
                'speed': speed
            }))
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'handy_error',
                'error': str(e)
            }))
    
    async def handle_set_max_speed(self, websocket, data):
        """Set maximum speed limit"""
        try:
            if not self.ai_controller:
                await websocket.send(json.dumps({
                    'type': 'ai_error',
                    'error': 'AI controller not initialized'
                }))
                return
            
            max_speed = data.get('max_speed')
            if max_speed is not None:
                self.ai_controller.set_max_speed(int(max_speed))
                
                await websocket.send(json.dumps({
                    'type': 'config_updated',
                    'config': self.ai_controller.get_config()
                }))
                
                await self.broadcast_ai_status()
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'ai_error',
                'error': str(e)
            }))
    
    async def handle_set_stroke_length(self, websocket, data):
        """Set maximum stroke length"""
        try:
            if not self.ai_controller:
                await websocket.send(json.dumps({
                    'type': 'ai_error',
                    'error': 'AI controller not initialized'
                }))
                return
            
            stroke_length = data.get('stroke_length')
            if stroke_length is not None:
                self.ai_controller.set_stroke_length(int(stroke_length))
                
                # Also update Handy device
                if self.handy_client:
                    self.handy_client.set_stroke_zone(0, int(stroke_length))
                
                await websocket.send(json.dumps({
                    'type': 'config_updated',
                    'config': self.ai_controller.get_config()
                }))
                
                await self.broadcast_ai_status()
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'ai_error',
                'error': str(e)
            }))
    
    async def handle_get_ai_config(self, websocket):
        """Get current AI configuration"""
        try:
            if not self.ai_controller:
                await websocket.send(json.dumps({
                    'type': 'ai_error',
                    'error': 'AI controller not initialized'
                }))
                return
            
            config = self.ai_controller.get_config()
            
            await websocket.send(json.dumps({
                'type': 'ai_config',
                'config': config
            }))
        
        except Exception as e:
            await websocket.send(json.dumps({
                'type': 'ai_error',
                'error': str(e)
            }))

    
    async def ai_control_loop(self):
        """AI control loop - runs continuously while AI is active"""
        try:
            while self.ai_active:
                if self.ai_controller and self.handy_client and self.latest_heart_rate > 0:
                    # Update AI with current heart rate
                    target_speed = self.ai_controller.update(self.latest_heart_rate)
                    
                    # Set device speed
                    self.handy_client.set_speed(target_speed)
                    print(f"DEBUG: Sending speed: {int(target_speed)}%")
                    
                    # Broadcast AI status
                    await self.broadcast_ai_status()
                
                await asyncio.sleep(0.5)  # Update every 500ms
        
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"AI control loop error: {e}")
            self.ai_active = False
    
    async def broadcast_handy_status(self):
        """Broadcast Handy connection status"""
        if self.clients:
            message = json.dumps({
                'type': 'handy_status',
                'connected': self.handy_client is not None,
                'info': self.handy_client.device_info if self.handy_client else {}
            })
            websockets.broadcast(self.clients, message)
    
    async def broadcast_ai_status(self):
        """Broadcast AI controller status"""
        if self.clients and self.ai_controller:
            status = self.ai_controller.get_status()
            zones = self.ai_controller.get_zone_info()
            
            message = json.dumps({
                'type': 'ai_status',
                'active': self.ai_active,
                'status': status,
                'zones': zones
            })
            websockets.broadcast(self.clients, message)
    
    async def start(self):
        """Start the server"""
        print("\n╔════════════════════════════════════════════╗")
        print("║  Heart Rate Monitor Server                 ║")
        print("╚════════════════════════════════════════════╝\n")
        
        # Connect to serial port
        if not await self.connect_serial():
            print("\n⚠ Warning: Could not connect to serial port.")
            print(f"   Please check that ESP32 is connected to {self.serial_port}")
            print("   You can change the port in config.json\n")
        
        # Start serial reader task
        asyncio.create_task(self.read_serial())
        
        # Start WebSocket server
        print(f"Starting WebSocket server on port {self.websocket_port}...")
        async with websockets.serve(self.handle_client, "localhost", self.websocket_port):
            print(f"✓ WebSocket server running on ws://localhost:{self.websocket_port}")
            print(f"✓ Data will be saved to: {self.data_dir.absolute()}")
            print("\nServer is ready! Open index.html in your browser.\n")
            await asyncio.Future()  # Run forever

def main():
    try:
        server = HeartRateServer()
        asyncio.run(server.start())
    except KeyboardInterrupt:
        print("\n\n✓ Server stopped by user")
    except Exception as e:
        print(f"\n✗ Server error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
