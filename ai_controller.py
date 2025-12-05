"""
AI Controller for Edging System
Learns heart rate patterns and controls The Handy to maintain edge state
"""

import json
import time
import math
import random
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from collections import deque
from enum import Enum


class ControlMode(Enum):
    """AI control modes"""
    LEARNING = "learning"  # Learning user's patterns
    EDGING = "edging"      # Active edging control
    ORGASM = "orgasm"      # Climax sequence
    COOLDOWN = "cooldown"  # Post-orgasm cooldown
    MANUAL = "manual"      # Manual control
    STOPPED = "stopped"    # Inactive


class PatternType(Enum):
    """Movement pattern types"""
    CONSTANT = "constant"        # Steady speed
    WAVE = "wave"                # Sinusoidal variation
    RAMP_UP = "ramp_up"          # Gradual increase
    RAMP_DOWN = "ramp_down"      # Gradual decrease
    PULSE = "pulse"              # Short bursts
    STOP_AND_GO = "stop_and_go"  # Alternating motion and pauses


class PatternGenerator:
    """
    Generates dynamic movement patterns for varied stimulation
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get('patterns', {})
        self.wave_frequency = self.config.get('wave_frequency', 0.2)  # Increased from 0.1
        self.wave_amplitude = self.config.get('wave_amplitude_percent', 30)  # Increased from 15
        self.pulse_duration = self.config.get('pulse_duration_seconds', 2)
        self.pulse_boost = self.config.get('pulse_boost_percent', 40)  # Increased from 20
        self.ramp_duration = self.config.get('ramp_duration_seconds', 10)
        
        # Pattern state
        self.pattern_start_time = None
        self.current_pattern = PatternType.CONSTANT
        self.base_speed = 50.0
        
    def start_pattern(self, pattern: PatternType, base_speed: float):
        """Start a new pattern"""
        self.current_pattern = pattern
        self.base_speed = base_speed
        self.pattern_start_time = time.time()
        
    def get_speed(self) -> float:
        """Get current speed based on active pattern"""
        if not self.pattern_start_time:
            return self.base_speed
            
        elapsed = time.time() - self.pattern_start_time
        
        if self.current_pattern == PatternType.CONSTANT:
            return self.base_speed
            
        elif self.current_pattern == PatternType.WAVE:
            # Sinusoidal wave around base speed
            wave = math.sin(elapsed * self.wave_frequency * 2 * math.pi)
            variation = wave * self.wave_amplitude
            return self.base_speed + variation
            
        elif self.current_pattern == PatternType.RAMP_UP:
            # Linear increase over ramp_duration
            progress = min(1.0, elapsed / self.ramp_duration)
            start_speed = self.base_speed * 0.5
            return start_speed + (self.base_speed - start_speed) * progress
            
        elif self.current_pattern == PatternType.RAMP_DOWN:
            # Linear decrease over ramp_duration
            progress = min(1.0, elapsed / self.ramp_duration)
            return self.base_speed * (1.0 - progress * 0.5)
            
        elif self.current_pattern == PatternType.PULSE:
            # Periodic pulses
            cycle_time = self.pulse_duration * 2
            cycle_position = elapsed % cycle_time
            
            if cycle_position < self.pulse_duration:
                # Pulse active
                return self.base_speed + self.pulse_boost
            else:
                # Base speed
                return self.base_speed
                
        return self.base_speed


class AIController:
    """
    AI Controller for heart rate-based edging
    
    Uses adaptive learning to recognize patterns and control device speed
    to maintain user at the edge without crossing the threshold.
    """
    
    def __init__(self, config: Dict[str, Any], data_file: str = "ai_learning_data.json"):
        """
        Initialize AI Controller
        
        Args:
            config: Configuration dict with AI parameters
            data_file: Path to learning data file
        """
        self.config = config
        self.data_file = Path(data_file)
        
        # Learning parameters
        self.warning_zone_percent = config.get('warning_zone_percent', 80)
        self.danger_zone_percent = config.get('danger_zone_percent', 90)
        self.critical_zone_percent = config.get('critical_zone_percent', 100)
        
        # Speed limits
        self.min_speed = config.get('min_speed', 0)
        self.max_speed = config.get('max_speed', 100)
        self.user_max_speed = config.get('user_max_speed', 80)
        self.safety_max_speed = min(config.get('safety_max_speed', 80), self.user_max_speed)
        
        # Stroke length
        self.max_stroke_length = config.get('max_stroke_length_percent', 100)
        
        # Stop and Go settings
        self.stop_and_go_config = config.get('stop_and_go', {})
        self.stop_and_go_enabled = self.stop_and_go_config.get('enabled', True)
        self.last_pause_time = None
        self.pause_active = False
        self.pause_end_time = None
        
        # Pattern settings
        self.pattern_config = config.get('patterns', {})
        self.pattern_mode = self.pattern_config.get('mode', 'auto')
        self.pattern_generator = PatternGenerator(config)
        self.current_pattern = PatternType.CONSTANT
        self.pattern_change_time = None
        self.pattern_duration = 45.0  # Change pattern every 45 seconds
        
        # Orgasm sequence settings
        self.orgasm_config = config.get('orgasm_sequence', {
            'speed': 100,
            'duration_seconds': 30,
            'cooldown_duration_seconds': 20,
            'cooldown_speed_start': 60,
            'cooldown_speed_end': 0
        })
        
        # State
        self.mode = ControlMode.STOPPED
        self.threshold_bpm = None  # Learned threshold
        self.baseline_bpm = None   # Resting heart rate
        self.current_hr = 0
        self.target_speed = 0
        
        # History tracking
        self.hr_history = deque(maxlen=60)  # Last 60 readings
        self.speed_history = deque(maxlen=60)
        
        # Session tracking
        self.session_start_time = None
        self.sessions_completed = 0
        self.total_edge_time = 0
        
        # Orgasm sequence state
        self.orgasm_start_time = None
        self.cooldown_start_time = None
        
        # Learning data
        self.learning_data = self._load_learning_data()
        
        # PID-like controller state
        self.integral_error = 0
        self.last_error = 0
        self.last_update_time = time.time()
        
    def _load_learning_data(self) -> Dict[str, Any]:
        """Load learning data from file"""
        if self.data_file.exists():
            try:
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                    print(f"✓ Loaded learning data: {len(data.get('sessions', []))} sessions")
                    return data
            except Exception as e:
                print(f"⚠ Could not load learning data: {e}")
        
        return {
            'threshold_bpm': None,
            'baseline_bpm': None,
            'sessions': [],
            'total_sessions': 0
        }
    
    def _save_learning_data(self):
        """Save learning data to file"""
        try:
            self.learning_data['threshold_bpm'] = self.threshold_bpm
            self.learning_data['baseline_bpm'] = self.baseline_bpm
            self.learning_data['total_sessions'] = self.sessions_completed
            
            with open(self.data_file, 'w') as f:
                json.dump(self.learning_data, f, indent=2)
            
            print(f"✓ Learning data saved")
        except Exception as e:
            print(f"⚠ Could not save learning data: {e}")
    
    def start_session(self, mode: ControlMode = ControlMode.EDGING, handy_client=None):
        """
        Start a new session
        
        Args:
            mode: Initial control mode
            handy_client: Optional Handy client for stroke zone setup
        """
        self.mode = mode
        self.session_start_time = time.time()
        self.hr_history.clear()
        self.speed_history.clear()
        self.integral_error = 0
        self.last_error = 0
        self.pause_active = False
        self.last_pause_time = None
        
        # Load learned threshold if available
        if self.learning_data.get('threshold_bpm'):
            self.threshold_bpm = self.learning_data['threshold_bpm']
            print(f"✓ Using learned threshold: {self.threshold_bpm} bpm")
        
        if self.learning_data.get('baseline_bpm'):
            self.baseline_bpm = self.learning_data['baseline_bpm']
            print(f"✓ Using learned baseline: {self.baseline_bpm} bpm")
        
        # Apply stroke length to Handy device if provided
        if handy_client and self.max_stroke_length < 100:
            handy_client.set_stroke_zone(0, self.max_stroke_length)
            print(f"✓ Stroke length set to {self.max_stroke_length}%")
        
        # Initialize pattern for edging mode
        if mode == ControlMode.EDGING and self.pattern_mode == 'auto':
            # Start with a default pattern
            initial_pattern = PatternType.WAVE
            self.current_pattern = initial_pattern
            self.pattern_generator.start_pattern(initial_pattern, 50.0)
            self.pattern_change_time = time.time()
            print(f"🎨 Starting with pattern: {initial_pattern.value}")
        
        print(f"✓ Session started in {mode.value} mode")
    
    def stop_session(self, save_data: bool = True):
        """
        Stop current session
        
        Args:
            save_data: Whether to save session data for learning
        """
        if self.session_start_time:
            session_duration = time.time() - self.session_start_time
            
            if save_data and self.mode in [ControlMode.EDGING, ControlMode.LEARNING]:
                self._save_session_data(session_duration)
            
            self.sessions_completed += 1
        
        self.mode = ControlMode.STOPPED
        self.session_start_time = None
        self.target_speed = 0
        
        print(f"✓ Session stopped")
    
    def _save_session_data(self, duration: float):
        """Save session data for learning"""
        session_data = {
            'timestamp': datetime.now().isoformat(),
            'duration_seconds': duration,
            'threshold_bpm': self.threshold_bpm,
            'baseline_bpm': self.baseline_bpm,
            'max_hr': max(self.hr_history) if self.hr_history else None,
            'avg_hr': sum(self.hr_history) / len(self.hr_history) if self.hr_history else None,
            'mode': self.mode.value
        }
        
        self.learning_data['sessions'].append(session_data)
        
        # Keep only last 50 sessions
        if len(self.learning_data['sessions']) > 50:
            self.learning_data['sessions'] = self.learning_data['sessions'][-50:]
        
        self._save_learning_data()
    
    def set_threshold(self, threshold_bpm: int):
        """
        Manually set threshold
        
        Args:
            threshold_bpm: Heart rate threshold in bpm
        """
        self.threshold_bpm = threshold_bpm
        self.learning_data['threshold_bpm'] = threshold_bpm
        self._save_learning_data()
        print(f"✓ Threshold set to {threshold_bpm} bpm")
    
    def set_baseline(self, baseline_bpm: int):
        """
        Set baseline (resting) heart rate
        
        Args:
            baseline_bpm: Baseline heart rate in bpm
        """
        self.baseline_bpm = baseline_bpm
        self.learning_data['baseline_bpm'] = baseline_bpm
        self._save_learning_data()
        print(f"✓ Baseline set to {baseline_bpm} bpm")
    
    def trigger_orgasm(self):
        """Trigger orgasm sequence"""
        print("🎯 Orgasm sequence triggered!")
        self.mode = ControlMode.ORGASM
        self.orgasm_start_time = time.time()
        self.target_speed = self.orgasm_config['speed']
    
    def update(self, current_hr: int) -> int:
        """
        Update controller with new heart rate reading
        
        Args:
            current_hr: Current heart rate in bpm
            
        Returns:
            Target speed (0-100%)
        """
        self.current_hr = current_hr
        self.hr_history.append(current_hr)
        
        current_time = time.time()
        dt = current_time - self.last_update_time
        self.last_update_time = current_time
        
        # Handle different modes
        if self.mode == ControlMode.STOPPED:
            self.target_speed = 0
            
        elif self.mode == ControlMode.MANUAL:
            # Manual mode - speed set externally
            pass
            
        elif self.mode == ControlMode.LEARNING:
            # Learning mode - moderate speed, collect data
            self.target_speed = self._learning_mode_speed()
            
        elif self.mode == ControlMode.EDGING:
            # Active edging control
            self.target_speed = self._calculate_edging_speed(current_hr, dt)
            
        elif self.mode == ControlMode.ORGASM:
            # Orgasm sequence
            self.target_speed = self._orgasm_sequence_speed()
            
        elif self.mode == ControlMode.COOLDOWN:
            # Cooldown sequence
            self.target_speed = self._cooldown_sequence_speed()
        
        # Apply safety limits - use the minimum of safety_max_speed and user_max_speed
        effective_max_speed = min(self.safety_max_speed, self.user_max_speed)
        self.target_speed = max(self.min_speed, min(effective_max_speed, self.target_speed))
        
        # Debug output every 10 updates
        if len(self.speed_history) % 10 == 0:
            print(f"[AI] Speed: {int(self.target_speed)}% (max: {self.user_max_speed}%, effective: {effective_max_speed}%)")
        
        self.speed_history.append(self.target_speed)
        
        return int(self.target_speed)
    
    def _learning_mode_speed(self) -> float:
        """Calculate speed for learning mode"""
        # Moderate, consistent speed for data collection
        return 50.0
    
    def _calculate_edging_speed(self, current_hr: int, dt: float) -> float:
        """
        Calculate target speed for edging mode using PID-like control with patterns
        
        Args:
            current_hr: Current heart rate
            dt: Time delta since last update
            
        Returns:
            Target speed (0-100)
        """
        if not self.threshold_bpm:
            # No threshold learned yet - use moderate speed
            return 50.0
        
        # Calculate zones
        warning_threshold = self.threshold_bpm * (self.warning_zone_percent / 100)
        danger_threshold = self.threshold_bpm * (self.danger_zone_percent / 100)
        critical_threshold = self.threshold_bpm * (self.critical_zone_percent / 100)
        
        # Determine current zone
        current_zone = self._get_current_zone(current_hr)
        
        # Handle Stop-and-Go
        if self.stop_and_go_enabled:
            pause_duration = self._get_pause_duration(current_zone)
            
            if pause_duration > 0:
                # Check if we should pause
                if self._should_pause(current_zone):
                    self.pause_active = True
                    self.pause_end_time = time.time() + pause_duration
                    self.last_pause_time = time.time()
                    print(f"⏸️ Stop-and-Go: Pausing for {pause_duration}s")
            
            # Check if pause is active
            if self.pause_active:
                if time.time() < self.pause_end_time:
                    return 0.0  # Stay paused
                else:
                    # End pause
                    self.pause_active = False
                    print("▶️ Stop-and-Go: Resuming")
        
        # Calculate error (how far from warning zone we are)
        target_hr = warning_threshold
        error = current_hr - target_hr
        
        # PID components
        # Proportional: immediate response to current error
        p_gain = 0.8  # Reduced from 1.5
        p_term = -p_gain * error
        
        # Integral: accumulated error over time
        i_gain = 0.1
        self.integral_error += error * dt
        i_term = -i_gain * self.integral_error
        
        # Derivative: rate of change
        d_gain = 2.0
        d_error = (error - self.last_error) / dt if dt > 0 else 0
        d_term = -d_gain * d_error
        
        self.last_error = error
        
        # Combine PID terms
        speed_adjustment = p_term + i_term + d_term
        
        # Zone-based base speed
        if current_hr > critical_threshold:
            # CRITICAL - emergency slow down
            base_speed = 10.0
            print("🚨 CRITICAL ZONE - Emergency slowdown")
        elif current_hr > danger_threshold:
            # DANGER - significant reduction
            base_speed = 30.0
        elif current_hr > warning_threshold:
            # WARNING - moderate reduction
            base_speed = 50.0
        else:
            # SAFE - normal/increased speed
            base_speed = 50.0  # Reduced from 70.0 to verify patterns
        
        # Apply adjustment
        target_speed = base_speed + speed_adjustment
        
        # Select and apply pattern
        if self.pattern_mode == 'auto':
            # Check if it's time to change pattern (every 30-60 seconds)
            current_time = time.time()
            should_change_pattern = False
            
            if self.pattern_change_time is None:
                should_change_pattern = True
            elif current_time - self.pattern_change_time > self.pattern_duration:
                should_change_pattern = True
                # Randomize next pattern duration between 30-60 seconds
                self.pattern_duration = random.uniform(30, 60)
            
            if should_change_pattern:
                pattern = self._select_pattern_for_zone(current_zone)
                if pattern != self.current_pattern or not self.pattern_generator.pattern_start_time:
                    self.current_pattern = pattern
                    self.pattern_generator.start_pattern(pattern, target_speed)
                    self.pattern_change_time = current_time
                    print(f"🎨 Pattern changed to: {pattern.value}")
            else:
                # Update base speed for current pattern
                self.pattern_generator.base_speed = target_speed
        
        # Get speed from pattern generator
        if self.current_pattern != PatternType.CONSTANT and self.current_pattern != PatternType.STOP_AND_GO:
            pattern_speed = self.pattern_generator.get_speed()
            # Use pattern speed directly
            target_speed = pattern_speed
        
        return target_speed
    
    def _orgasm_sequence_speed(self) -> float:
        """Calculate speed for orgasm sequence"""
        if not self.orgasm_start_time:
            return 0.0
        
        elapsed = time.time() - self.orgasm_start_time
        duration = self.orgasm_config['duration_seconds']
        
        if elapsed < duration:
            # Full speed during orgasm
            return float(self.orgasm_config['speed'])
        else:
            # Transition to cooldown
            print("🌊 Transitioning to cooldown")
            self.mode = ControlMode.COOLDOWN
            self.cooldown_start_time = time.time()
            return self._cooldown_sequence_speed()
    
    def _cooldown_sequence_speed(self) -> float:
        """Calculate speed for cooldown sequence"""
        if not self.cooldown_start_time:
            return 0.0
        
        elapsed = time.time() - self.cooldown_start_time
        duration = self.orgasm_config['cooldown_duration_seconds']
        
        if elapsed < duration:
            # Gradual reduction
            progress = elapsed / duration
            start_speed = self.orgasm_config['cooldown_speed_start']
            end_speed = self.orgasm_config['cooldown_speed_end']
            
            speed = start_speed - (start_speed - end_speed) * progress
            return speed
        else:
            # Cooldown complete
            print("✓ Cooldown complete")
            self.stop_session()
            return 0.0
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current controller status
        
        Returns:
            Status dict with current state
        """
        zone = "UNKNOWN"
        if self.threshold_bpm and self.current_hr > 0:
            if self.current_hr > self.threshold_bpm * (self.critical_zone_percent / 100):
                zone = "CRITICAL"
            elif self.current_hr > self.threshold_bpm * (self.danger_zone_percent / 100):
                zone = "DANGER"
            elif self.current_hr > self.threshold_bpm * (self.warning_zone_percent / 100):
                zone = "WARNING"
            else:
                zone = "SAFE"
        
        return {
            'mode': self.mode.value,
            'current_hr': self.current_hr,
            'threshold_bpm': self.threshold_bpm,
            'baseline_bpm': self.baseline_bpm,
            'target_speed': int(self.target_speed),
            'zone': zone,
            'sessions_completed': self.sessions_completed,
            'session_active': self.session_start_time is not None,
            'current_pattern': self.current_pattern.value if self.current_pattern else 'CONSTANT',
            'pause_active': self.pause_active,
            'user_max_speed': self.user_max_speed,
            'max_stroke_length': self.max_stroke_length
        }
    
    def get_zone_info(self) -> Dict[str, int]:
        """Get zone thresholds"""
        if not self.threshold_bpm:
            return {}
        
        return {
            'warning': int(self.threshold_bpm * (self.warning_zone_percent / 100)),
            'danger': int(self.threshold_bpm * (self.danger_zone_percent / 100)),
            'critical': int(self.threshold_bpm * (self.critical_zone_percent / 100))
        }
    
    def _get_current_zone(self, current_hr: int) -> str:
        """Determine current HR zone"""
        if not self.threshold_bpm:
            return "UNKNOWN"
        
        if current_hr > self.threshold_bpm * (self.critical_zone_percent / 100):
            return "CRITICAL"
        elif current_hr > self.threshold_bpm * (self.danger_zone_percent / 100):
            return "DANGER"
        elif current_hr > self.threshold_bpm * (self.warning_zone_percent / 100):
            return "WARNING"
        else:
            return "SAFE"
    
    def _get_pause_duration(self, zone: str) -> float:
        """Get pause duration for current zone"""
        zone_key = f"{zone.lower()}_zone_pause_seconds"
        return self.stop_and_go_config.get(zone_key, 0)
    
    def _should_pause(self, zone: str) -> bool:
        """Determine if we should pause now"""
        # Don't pause if already paused
        if self.pause_active:
            return False
        
        # Don't pause if we paused recently
        if self.last_pause_time:
            min_time_between = self.stop_and_go_config.get('min_time_between_pauses_seconds', 15)
            if time.time() - self.last_pause_time < min_time_between:
                return False
        
        # Only pause in danger/critical zones
        return zone in ["DANGER", "CRITICAL"]
    
    def _select_pattern_for_zone(self, zone: str) -> PatternType:
        """Select appropriate pattern for current zone"""
        zone_key = f"{zone.lower()}_zone_patterns"
        available_patterns = self.pattern_config.get(zone_key, ["CONSTANT"])
        
        # Convert string to PatternType
        pattern_name = random.choice(available_patterns)
        try:
            return PatternType[pattern_name]
        except KeyError:
            return PatternType.CONSTANT
    
    def set_max_speed(self, speed: int):
        """Set user maximum speed"""
        self.user_max_speed = max(0, min(100, speed))
        print(f"✓ Max speed set to {self.user_max_speed}%")
        print(f"  → Effective max will be: {min(self.safety_max_speed, self.user_max_speed)}%")
    
    def set_stroke_length(self, length: int):
        """Set maximum stroke length"""
        self.max_stroke_length = max(0, min(100, length))
        print(f"✓ Stroke length set to {self.max_stroke_length}%")
        print(f"  → This will be applied to The Handy device")
    
    def report_orgasm(self, current_hr: int):
        """User reported an orgasm occurred - learn and cooldown"""
        print(f"🎯 Orgasm reported at {current_hr} bpm - Updating threshold")
        
        # Learn: Update threshold
        if current_hr > 60:
            self.threshold_bpm = current_hr
            self._save_learning_data()
            print(f"  → New threshold learned: {self.threshold_bpm} bpm")
        
        # Slow down immediately
        self.mode = ControlMode.COOLDOWN
        self.cooldown_start_time = time.time()
        
        # Reset pattern state
        self.current_pattern = PatternType.CONSTANT
    
    def get_config(self) -> Dict[str, Any]:
        """Get current configuration"""
        return {
            'user_max_speed': self.user_max_speed,
            'max_stroke_length': self.max_stroke_length,
            'stop_and_go_enabled': self.stop_and_go_enabled,
            'pattern_mode': self.pattern_mode,
            'current_pattern': self.current_pattern.value if self.current_pattern else 'CONSTANT'
        }



# Example usage
if __name__ == "__main__":
    config = {
        'warning_zone_percent': 80,
        'danger_zone_percent': 90,
        'critical_zone_percent': 100,
        'min_speed': 0,
        'max_speed': 100,
        'safety_max_speed': 80,
        'orgasm_sequence': {
            'speed': 100,
            'duration_seconds': 30,
            'cooldown_duration_seconds': 20,
            'cooldown_speed_start': 60,
            'cooldown_speed_end': 0
        }
    }
    
    controller = AIController(config)
    
    # Set threshold
    controller.set_threshold(120)
    controller.set_baseline(70)
    
    # Start edging session
    controller.start_session(ControlMode.EDGING)
    
    # Simulate heart rate updates
    test_hrs = [75, 80, 90, 100, 110, 115, 118, 120, 115, 110]
    
    for hr in test_hrs:
        speed = controller.update(hr)
        status = controller.get_status()
        print(f"HR: {hr} bpm → Speed: {speed}% (Zone: {status['zone']})")
        time.sleep(0.5)
    
    # Trigger orgasm
    controller.trigger_orgasm()
    
    # Simulate orgasm sequence
    for i in range(5):
        speed = controller.update(130)
        print(f"Orgasm sequence: Speed {speed}%")
        time.sleep(1)
    
    controller.stop_session()
