/**
 * Heart Rate Monitor - Frontend Application
 * Connects to WebSocket server and displays real-time heart rate data
 */

class HeartRateMonitor {
    constructor() {
        // WebSocket connection
        this.ws = null;
        this.wsUrl = 'ws://localhost:8765';
        this.reconnectInterval = 3000;
        this.reconnectTimer = null;

        // Data storage
        this.heartRateData = [];
        this.timestamps = [];
        this.sessionStartTime = null;
        this.isRecording = false;

        // Statistics
        this.stats = {
            min: null,
            max: null,
            avg: null,
            count: 0,
            sum: 0
        };

        // Chart
        this.chart = null;
        this.maxDataPoints = 60; // Show last 60 data points

        // Biofeedback
        this.biofeedback = {
            threshold: parseInt(localStorage.getItem('hrm_threshold')) || null,
            targetZoneWidth: 10, // 10 bpm wide zone
            targetZoneOffset: 5, // Starts 5 bpm below threshold
            active: false
        };

        // Handy and AI state
        this.handy = {
            connected: false,
            deviceInfo: {}
        };
        this.ai = {
            active: false,
            mode: 'stopped',
            currentSpeed: 0,
            zone: 'UNKNOWN',
            threshold: null,
            maxSpeed: 100,
            strokeLength: 100,
            currentPattern: 'CONSTANT',
            pauseActive: false
        };

        // DOM elements
        this.elements = {
            currentHR: document.getElementById('currentHR'),
            sensorStatus: document.getElementById('sensorStatus'),
            connectionStatus: document.getElementById('connectionStatus'),
            avgHR: document.getElementById('avgHR'),
            minHR: document.getElementById('minHR'),
            maxHR: document.getElementById('maxHR'),
            duration: document.getElementById('duration'),
            startRecording: document.getElementById('startRecording'),
            stopRecording: document.getElementById('stopRecording'),
            exportData: document.getElementById('exportData'),
            clearSession: document.getElementById('clearSession'),
            clearChart: document.getElementById('clearChart'),
            recordingInfo: document.getElementById('recordingInfo'),
            // Biofeedback elements
            zoneStatus: document.getElementById('zoneStatus'),
            zoneIndicator: document.getElementById('zoneIndicator'),
            zoneTargetRange: document.getElementById('zoneTargetRange'),
            limitValue: document.getElementById('limitValue'),
            // Handy elements
            connectionKey: document.getElementById('connectionKey'),
            connectHandy: document.getElementById('connectHandy'),
            disconnectHandy: document.getElementById('disconnectHandy'),
            handyStatus: document.getElementById('handyStatus'),
            deviceInfo: document.getElementById('deviceInfo'),
            deviceModel: document.getElementById('deviceModel'),
            deviceFirmware: document.getElementById('deviceFirmware'),
            connectionInput: document.getElementById('connectionInput'),
            handyControls: document.getElementById('handyControls'),
            // AI elements
            aiControlSection: document.getElementById('aiControlSection'),
            startAI: document.getElementById('startAI'),
            stopAI: document.getElementById('stopAI'),
            triggerOrgasm: document.getElementById('triggerOrgasm'),
            emergencyStop: document.getElementById('emergencyStop'),
            setThreshold: document.getElementById('setThreshold'),
            thresholdInput: document.getElementById('thresholdInput'),
            modeLearning: document.getElementById('modeLearning'),
            modeEdging: document.getElementById('modeEdging'),
            aiModeBadge: document.getElementById('aiModeBadge'),
            aiZoneBadge: document.getElementById('aiZoneBadge'),
            currentSpeed: document.getElementById('currentSpeed'),
            // Configuration elements
            maxSpeedSlider: document.getElementById('maxSpeedSlider'),
            maxSpeedValue: document.getElementById('maxSpeedValue'),
            strokeLengthSlider: document.getElementById('strokeLengthSlider'),
            strokeLengthValue: document.getElementById('strokeLengthValue'),
            strokeLengthSlider: document.getElementById('strokeLengthSlider'),
            strokeLengthValue: document.getElementById('strokeLengthValue'),
            currentPatternName: document.getElementById('currentPatternName'),
            reportOrgasm: document.getElementById('reportOrgasm')
        };

        this.init();
    }

    init() {
        this.initChart();
        this.initEventListeners();
        this.connect();
        this.startDurationTimer();

        // Restore threshold if exists
        if (this.biofeedback.threshold) {
            this.biofeedback.active = true;
            this.elements.limitValue.textContent = `${this.biofeedback.threshold} bpm`;
            this.updateBiofeedbackUI();
            console.log('Restored threshold:', this.biofeedback.threshold);
        }
    }

    // ===== WebSocket Connection =====
    connect() {
        try {
            this.ws = new WebSocket(this.wsUrl);

            this.ws.onopen = () => {
                console.log('✓ Connected to server');
                this.updateConnectionStatus(true);
                if (this.reconnectTimer) {
                    clearTimeout(this.reconnectTimer);
                    this.reconnectTimer = null;
                }
            };

            this.ws.onmessage = (event) => {
                this.handleMessage(JSON.parse(event.data));
            };

            this.ws.onerror = (error) => {
                console.error('WebSocket error:', error);
            };

            this.ws.onclose = () => {
                console.log('✗ Disconnected from server');
                this.updateConnectionStatus(false);
                this.scheduleReconnect();
            };
        } catch (error) {
            console.error('Connection error:', error);
            this.updateConnectionStatus(false);
            this.scheduleReconnect();
        }
    }

    scheduleReconnect() {
        if (!this.reconnectTimer) {
            this.reconnectTimer = setTimeout(() => {
                console.log('Attempting to reconnect...');
                this.connect();
            }, this.reconnectInterval);
        }
    }

    sendCommand(command, data = {}) {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify({ command, ...data }));
        }
    }

    // ===== Message Handling =====
    handleMessage(data) {
        switch (data.type) {
            case 'heartrate':
                this.updateHeartRate(data.value, data.sensor_contact, data.timestamp);
                break;
            case 'status':
                this.updateStatus(data);
                break;
            case 'recording_started':
                this.onRecordingStarted(data.filename);
                break;
            case 'recording_stopped':
                this.onRecordingStopped(data.filename);
                break;
            // Handy messages
            case 'handy_connected':
                this.onHandyConnected(data.info);
                break;
            case 'handy_disconnected':
                this.onHandyDisconnected();
                break;
            case 'handy_status':
                this.updateHandyStatus(data);
                break;
            case 'handy_error':
                this.onHandyError(data.error);
                break;
            // AI messages
            case 'ai_started':
                this.onAIStarted(data.mode);
                break;
            case 'ai_stopped':
                this.onAIStopped();
                break;
            case 'ai_status':
                this.updateAIStatus(data);
                break;
            case 'ai_error':
                this.onAIError(data.error);
                break;
            case 'orgasm_triggered':
                this.onOrgasmTriggered();
                break;
            case 'threshold_set':
                this.onThresholdSet(data.threshold);
                break;
        }
    }

    // ===== Heart Rate Update =====
    updateHeartRate(heartRate, sensorContact, timestamp) {
        // Update display
        this.elements.currentHR.textContent = heartRate;
        this.elements.currentHR.classList.add('pulse');
        setTimeout(() => this.elements.currentHR.classList.remove('pulse'), 300);

        // Update sensor status
        const sensorStatus = this.elements.sensorStatus;
        const sensorText = sensorStatus.querySelector('.sensor-text');

        if (sensorContact) {
            sensorStatus.classList.remove('no-contact');
            sensorStatus.classList.add('contact-ok');
            sensorText.textContent = 'Sensor: Contact OK';
        } else {
            sensorStatus.classList.remove('contact-ok');
            sensorStatus.classList.add('no-contact');
            sensorText.textContent = 'Sensor: NO Contact';
        }

        // Add to data arrays
        this.heartRateData.push(heartRate);
        this.timestamps.push(new Date(timestamp));

        // Limit data points
        if (this.heartRateData.length > this.maxDataPoints) {
            this.heartRateData.shift();
            this.timestamps.shift();
        }

        // Update statistics
        this.updateStatistics(heartRate);

        // Update chart
        this.updateChart();

        // Update Biofeedback
        this.updateBiofeedback(heartRate);
    }

    updateBiofeedback(currentHR) {
        // Use AI threshold as source of truth
        const threshold = this.ai.threshold;

        if (!threshold) {
            this.elements.limitValue.textContent = '--';
            this.elements.zoneStatus.textContent = 'Waiting for AI...';
            this.elements.zoneStatus.className = 'zone-status';
            this.elements.zoneIndicator.style.left = '0%';
            this.elements.zoneTargetRange.style.width = '0%';
            return;
        }

        this.elements.limitValue.textContent = `${threshold} bpm`;

        // Visualization Range: Threshold - 40 to Threshold + 10
        const rangeMin = threshold - 40;
        const rangeMax = threshold + 10;
        const rangeTotal = rangeMax - rangeMin;

        let percentage = ((currentHR - rangeMin) / rangeTotal) * 100;
        percentage = Math.max(0, Math.min(100, percentage));
        this.elements.zoneIndicator.style.left = `${percentage}%`;

        // Update Status Badge
        const statusEl = this.elements.zoneStatus;
        statusEl.className = 'zone-status';

        if (currentHR > threshold) {
            statusEl.textContent = '⚠️ OVER LIMIT';
            statusEl.classList.add('active-high');
        } else if (currentHR > threshold - 10) {
            statusEl.textContent = '🎯 TARGET ZONE';
            statusEl.classList.add('active-target');
        } else {
            statusEl.textContent = 'Build-up';
            statusEl.classList.add('active-low');
        }
    }

    updateBiofeedbackUI() {
        if (!this.ai.threshold) return;

        const threshold = this.ai.threshold;
        // Visualize Target Zone (e.g. last 10 bpm before threshold)
        const rangeMin = threshold - 40;
        const rangeMax = threshold + 10;
        const rangeTotal = rangeMax - rangeMin;

        const targetStart = threshold - 10;
        const targetWidth = 10;

        const leftPercent = ((targetStart - rangeMin) / rangeTotal) * 100;
        const widthPercent = (targetWidth / rangeTotal) * 100;

        this.elements.zoneTargetRange.style.left = `${leftPercent}%`;
        this.elements.zoneTargetRange.style.width = `${widthPercent}%`;
    }

    // ===== Statistics =====
    updateStatistics(heartRate) {
        this.stats.count++;
        this.stats.sum += heartRate;

        if (this.stats.min === null || heartRate < this.stats.min) {
            this.stats.min = heartRate;
        }

        if (this.stats.max === null || heartRate > this.stats.max) {
            this.stats.max = heartRate;
        }

        this.stats.avg = Math.round(this.stats.sum / this.stats.count);

        // Update display
        this.elements.avgHR.textContent = this.stats.avg;
        this.elements.minHR.textContent = this.stats.min;
        this.elements.maxHR.textContent = this.stats.max;
    }

    // ===== Chart =====
    initChart() {
        const ctx = document.getElementById('heartRateChart').getContext('2d');

        this.chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Herzfrequenz (bpm)',
                    data: [],
                    borderColor: '#f5576c',
                    backgroundColor: 'rgba(245, 87, 108, 0.1)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.4,
                    pointRadius: 0,
                    pointHoverRadius: 6,
                    pointHoverBackgroundColor: '#f5576c',
                    pointHoverBorderColor: '#fff',
                    pointHoverBorderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    intersect: false,
                    mode: 'index'
                },
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        padding: 12,
                        titleColor: '#fff',
                        bodyColor: '#fff',
                        borderColor: '#f5576c',
                        borderWidth: 1,
                        displayColors: false,
                        callbacks: {
                            label: (context) => `${context.parsed.y} bpm`
                        }
                    }
                },
                scales: {
                    x: {
                        display: true,
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)',
                            drawBorder: false
                        },
                        ticks: {
                            color: '#718096',
                            maxRotation: 0,
                            autoSkipPadding: 20
                        }
                    },
                    y: {
                        display: true,
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)',
                            drawBorder: false
                        },
                        ticks: {
                            color: '#718096',
                            padding: 10
                        },
                        suggestedMin: 40,
                        suggestedMax: 180
                    }
                }
            }
        });
    }

    updateChart() {
        const labels = this.timestamps.map(ts => {
            return ts.toLocaleTimeString('de-DE', {
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit'
            });
        });

        this.chart.data.labels = labels;
        this.chart.data.datasets[0].data = this.heartRateData;
        this.chart.update('none'); // Update without animation for smooth real-time updates
    }

    clearChart() {
        this.heartRateData = [];
        this.timestamps = [];
        this.updateChart();
    }

    // ===== UI Updates =====
    updateConnectionStatus(connected) {
        const status = this.elements.connectionStatus;
        const statusText = status.querySelector('.status-text');

        if (connected) {
            status.classList.remove('disconnected');
            status.classList.add('connected');
            statusText.textContent = 'Connected';
        } else {
            status.classList.remove('connected');
            status.classList.add('disconnected');
            statusText.textContent = 'Disconnected';
        }
    }

    updateStatus(data) {
        if (data.recording !== undefined) {
            this.isRecording = data.recording;
            this.updateRecordingUI();
        }
    }

    updateRecordingUI() {
        const recordingInfo = this.elements.recordingInfo;
        const recordingText = recordingInfo.querySelector('.recording-text');

        if (this.isRecording) {
            recordingInfo.classList.add('recording');
            recordingText.textContent = 'Recording in progress...';
            this.elements.startRecording.disabled = true;
            this.elements.stopRecording.disabled = false;
        } else {
            recordingInfo.classList.remove('recording');
            recordingText.textContent = 'Ready to record';
            this.elements.startRecording.disabled = false;
            this.elements.stopRecording.disabled = true;
        }
    }

    // ===== Duration Timer =====
    startDurationTimer() {
        setInterval(() => {
            if (this.heartRateData.length > 0) {
                const firstTimestamp = this.timestamps[0];
                const lastTimestamp = this.timestamps[this.timestamps.length - 1];
                const durationMs = lastTimestamp - firstTimestamp;
                const minutes = Math.floor(durationMs / 60000);
                const seconds = Math.floor((durationMs % 60000) / 1000);
                this.elements.duration.textContent =
                    `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
            }
        }, 1000);
    }

    // ===== Recording Control =====
    onRecordingStarted(filename) {
        console.log('Recording started:', filename);
        this.isRecording = true;
        this.updateRecordingUI();
    }

    onRecordingStopped(filename) {
        console.log('Recording stopped:', filename);
        this.isRecording = false;
        this.updateRecordingUI();
        alert(`Recording saved:\n${filename}`);
    }

    // ===== Data Export =====
    exportToCSV() {
        if (this.heartRateData.length === 0) {
            alert('No data to export!');
            return;
        }

        // Create CSV content
        let csv = 'Timestamp,Heart Rate (bpm)\n';
        for (let i = 0; i < this.heartRateData.length; i++) {
            const timestamp = this.timestamps[i].toISOString();
            const hr = this.heartRateData[i];
            csv += `${timestamp},${hr}\n`;
        }

        // Create download
        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        const url = URL.createObjectURL(blob);
        const filename = `heart_rate_${new Date().toISOString().replace(/[:.]/g, '-')}.csv`;

        link.setAttribute('href', url);
        link.setAttribute('download', filename);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);

        console.log('Data exported:', filename);
    }

    // ===== Session Management =====
    clearSession() {
        if (confirm('Are you sure you want to reset the current session?')) {
            this.heartRateData = [];
            this.timestamps = [];
            this.stats = {
                min: null,
                max: null,
                avg: null,
                count: 0,
                sum: 0
            };

            this.elements.avgHR.textContent = '--';
            this.elements.minHR.textContent = '--';
            this.elements.maxHR.textContent = '--';
            this.elements.duration.textContent = '00:00';
            this.elements.currentHR.textContent = '--';

            // Reset Biofeedback
            this.biofeedback.active = false;
            this.biofeedback.threshold = null;
            this.elements.limitValue.textContent = '--';
            this.elements.zoneStatus.textContent = 'Inactive';
            this.elements.zoneStatus.className = 'zone-status';
            this.elements.zoneIndicator.style.left = '0';
            this.elements.zoneTargetRange.style.width = '0';

            this.updateChart();
            console.log('Session cleared');
        }
    }

    // ===== Event Listeners =====
    initEventListeners() {
        this.elements.startRecording.addEventListener('click', () => {
            this.sendCommand('start_recording');
        });

        this.elements.stopRecording.addEventListener('click', () => {
            this.sendCommand('stop_recording');
        });

        this.elements.exportData.addEventListener('click', () => {
            this.exportToCSV();
        });

        this.elements.clearSession.addEventListener('click', () => {
            this.clearSession();
        });

        this.elements.clearChart.addEventListener('click', () => {
            if (confirm('Are you sure you want to clear the history?')) {
                this.clearChart();
            }
        });



        // Handy listeners
        this.elements.connectHandy.addEventListener('click', () => {
            this.connectToHandy();
        });

        this.elements.disconnectHandy.addEventListener('click', () => {
            this.disconnectFromHandy();
        });

        // AI listeners
        this.elements.startAI.addEventListener('click', () => {
            this.startAI();
        });

        this.elements.stopAI.addEventListener('click', () => {
            this.stopAI();
        });

        this.elements.triggerOrgasm.addEventListener('click', () => {
            if (confirm('Start orgasm sequence?')) {
                this.triggerOrgasm();
            }
        });

        this.elements.reportOrgasm.addEventListener('click', () => {
            this.triggerReportOrgasm();
        });

        this.elements.emergencyStop.addEventListener('click', () => {
            this.emergencyStop();
        });

        this.elements.setThreshold.addEventListener('click', () => {
            this.setAIThreshold();
        });

        // Configuration listeners
        this.elements.maxSpeedSlider.addEventListener('change', (e) => {
            this.setMaxSpeed(parseInt(e.target.value));
        });

        this.elements.maxSpeedSlider.addEventListener('input', (e) => {
            this.elements.maxSpeedValue.textContent = e.target.value;
        });

        this.elements.strokeLengthSlider.addEventListener('change', (e) => {
            this.setStrokeLength(parseInt(e.target.value));
        });

        this.elements.strokeLengthSlider.addEventListener('input', (e) => {
            this.elements.strokeLengthValue.textContent = e.target.value;
        });
    }

    // ===== Handy Control Methods =====
    connectToHandy() {
        const connectionKey = this.elements.connectionKey.value.trim();
        if (!connectionKey) {
            alert('Please enter your Connection Key!');
            return;
        }

        this.sendCommand('handy_connect', { connection_key: connectionKey });
    }

    disconnectFromHandy() {
        this.sendCommand('handy_disconnect');
    }

    onHandyConnected(info) {
        this.handy.connected = true;
        this.handy.deviceInfo = info;

        // Update UI
        const statusBadge = this.elements.handyStatus.querySelector('.status-badge');
        statusBadge.classList.remove('disconnected');
        statusBadge.classList.add('connected');
        statusBadge.querySelector('.status-text').textContent = 'Connected';

        this.elements.deviceModel.textContent = info.model || 'Unknown';
        this.elements.deviceFirmware.textContent = info.fwVersion || 'Unknown';
        this.elements.deviceInfo.style.display = 'block';

        this.elements.connectionInput.style.display = 'none';
        this.elements.handyControls.style.display = 'block';

        // Show AI control section
        this.elements.aiControlSection.style.display = 'block';

        console.log('✓ Connected to The Handy:', info);
    }

    onHandyDisconnected() {
        this.handy.connected = false;

        // Update UI
        const statusBadge = this.elements.handyStatus.querySelector('.status-badge');
        statusBadge.classList.remove('connected');
        statusBadge.classList.add('disconnected');
        statusBadge.querySelector('.status-text').textContent = 'Disconnected';

        this.elements.deviceInfo.style.display = 'none';
        this.elements.connectionInput.style.display = 'block';
        this.elements.handyControls.style.display = 'none';

        // Hide AI control section
        this.elements.aiControlSection.style.display = 'none';

        console.log('✓ Disconnected from The Handy');
    }

    updateHandyStatus(data) {
        this.handy.connected = data.connected;
        if (data.info) {
            this.handy.deviceInfo = data.info;
        }
    }

    onHandyError(error) {
        alert(`Handy Error: ${error}`);
        console.error('Handy error:', error);
    }

    // ===== AI Control Methods =====
    startAI() {
        const mode = this.elements.modeLearning.checked ? 'learning' : 'edging';
        this.sendCommand('ai_start', { mode });
    }

    stopAI() {
        this.sendCommand('ai_stop');
    }

    triggerOrgasm() {
        this.sendCommand('ai_trigger_orgasm');
    }

    emergencyStop() {
        this.sendCommand('ai_stop');
        alert('🚨 EMERGENCY STOP activated!');
    }

    setAIThreshold() {
        const threshold = parseInt(this.elements.thresholdInput.value);
        if (threshold && threshold >= 60 && threshold <= 200) {
            this.sendCommand('ai_set_threshold', { threshold });
        } else {
            alert('Please enter a valid threshold (60-200 bpm)');
        }
    }

    onAIStarted(mode) {
        this.ai.active = true;
        this.ai.mode = mode;

        // Update UI
        this.elements.startAI.disabled = true;
        this.elements.stopAI.disabled = false;
        this.elements.triggerOrgasm.disabled = false;
        this.elements.reportOrgasm.disabled = false;

        const modeIcon = mode === 'learning' ? '🎓' : '🎯';
        const modeText = mode === 'learning' ? 'Learning Mode' : 'Edging Mode';
        this.elements.aiModeBadge.querySelector('.mode-icon').textContent = modeIcon;
        this.elements.aiModeBadge.querySelector('.mode-text').textContent = modeText;

        console.log(`✓ AI started in ${mode} mode`);
    }

    onAIStopped() {
        this.ai.active = false;
        this.ai.mode = 'stopped';

        // Update UI
        this.elements.startAI.disabled = false;
        this.elements.stopAI.disabled = true;
        this.elements.triggerOrgasm.disabled = true;
        this.elements.reportOrgasm.disabled = true;

        this.elements.aiModeBadge.querySelector('.mode-icon').textContent = '⏸️';
        this.elements.aiModeBadge.querySelector('.mode-text').textContent = 'Stopped';
        this.elements.currentSpeed.textContent = '0';

        console.log('✓ AI stopped');
    }

    updateAIStatus(data) {
        if (!data.status) return;

        const status = data.status;
        this.ai.currentSpeed = status.target_speed || 0;
        this.ai.zone = status.zone || 'UNKNOWN';
        this.ai.threshold = status.threshold_bpm;
        this.updateBiofeedbackUI(); // Update Biofeedback visualizer with new threshold
        this.ai.currentPattern = status.current_pattern || 'CONSTANT';
        this.ai.pauseActive = status.pause_active || false;

        // Update speed display
        this.elements.currentSpeed.textContent = this.ai.currentSpeed;

        // Update pattern display
        if (this.elements.currentPatternName) {
            const patternName = this.ai.pauseActive ? 'PAUSED' : this.ai.currentPattern;
            this.elements.currentPatternName.textContent = patternName;
        }

        // Update zone badge
        const zoneBadge = this.elements.aiZoneBadge;
        const zoneText = zoneBadge.querySelector('.zone-text');

        zoneBadge.className = 'ai-zone-badge';

        switch (status.zone) {
            case 'SAFE':
                zoneBadge.classList.add('zone-safe');
                zoneText.textContent = '✅ SAFE';
                break;
            case 'WARNING':
                zoneBadge.classList.add('zone-warning');
                zoneText.textContent = '⚠️ WARNING';
                break;
            case 'DANGER':
                zoneBadge.classList.add('zone-danger');
                zoneText.textContent = '🔥 DANGER';
                break;
            case 'CRITICAL':
                zoneBadge.classList.add('zone-critical');
                zoneText.textContent = '🚨 CRITICAL';
                break;
            default:
                zoneText.textContent = '--';
        }

        // Update mode badge if in orgasm/cooldown
        if (status.mode === 'orgasm') {
            this.elements.aiModeBadge.querySelector('.mode-icon').textContent = '💥';
            this.elements.aiModeBadge.querySelector('.mode-text').textContent = 'ORGASM';
        } else if (status.mode === 'cooldown') {
            this.elements.aiModeBadge.querySelector('.mode-icon').textContent = '🌊';
            this.elements.aiModeBadge.querySelector('.mode-text').textContent = 'Cooldown';
        }
    }

    onAIError(error) {
        alert(`AI Error: ${error}`);
        console.error('AI error:', error);
    }

    onOrgasmTriggered() {
        console.log('💥 Orgasm sequence triggered!');
        this.elements.triggerOrgasm.disabled = true;
        // Keep report button enabled so user can signal completion/learning
        this.elements.reportOrgasm.disabled = false;
    }

    triggerReportOrgasm() {
        this.sendCommand('ai_report_orgasm');
        console.log('✅ Orgasm reported');
        this.elements.triggerOrgasm.disabled = true;
        this.elements.reportOrgasm.disabled = true;
    }

    onThresholdSet(threshold) {
        this.ai.threshold = threshold;
        alert(`Threshold set: ${threshold} bpm`);
        this.elements.thresholdInput.value = '';
    }

    // ===== Configuration Methods =====
    setMaxSpeed(speed) {
        this.ai.maxSpeed = speed;
        this.elements.maxSpeedValue.textContent = speed;
        this.sendCommand('set_max_speed', { max_speed: speed });
        console.log(`✓ Max speed set to ${speed}%`);
    }

    setStrokeLength(length) {
        this.ai.strokeLength = length;
        this.elements.strokeLengthValue.textContent = length;
        this.sendCommand('set_stroke_length', { stroke_length: length });
        console.log(`✓ Stroke length set to ${length}%`);
    }
}

// Initialize the application when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    const monitor = new HeartRateMonitor();
    console.log('Heart Rate Monitor initialized');
});
