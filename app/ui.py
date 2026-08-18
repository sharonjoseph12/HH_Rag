"""
Neo-Brutalist Tropical Command Center UI (VAANI Style + Sub-20ms Telemetry).
Design Features:
- Retro-Tropical Neo-Brutalism (Emerald green canvas, sunshine yellow, neon magenta, cream cards, hard black drop shadows).
- Real-time mic recording with animated canvas audio waveform.
- Cited evidence receipt cards with live score badges.
- Interactive [S1], [S2] citation hover anchors.
- Microsecond latency scoreboard tiles (Total, Retrieval, Synthesis, Guardrails).
"""

def get_command_center_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VAANI — Voice Indic RAG Studio | Hacker House Goa 2026</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=JetBrains+Mono:wght@400;600;800&family=Outfit:wght@400;600;800;900&display=swap" rel="stylesheet">
    <style>
        :root {
            --canvas-bg: #0c4a2b;
            --cream: #fffdf0;
            --cream-card: #fdfaf0;
            --yellow: #ffde59;
            --yellow-hover: #f7d23d;
            --pink: #ff2a85;
            --pink-light: #ffe5f1;
            --border-color: #000000;
            --text-dark: #000000;
            --text-muted: #4b5563;
            --shadow-hard: 4px 4px 0px #000000;
            --shadow-hard-lg: 6px 6px 0px #000000;
            --shadow-hard-sm: 2px 2px 0px #000000;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            background-color: var(--canvas-bg);
            color: var(--text-dark);
            font-family: 'Outfit', sans-serif;
            min-height: 100vh;
            padding: 16px;
            display: flex;
            justify-content: center;
        }

        .dashboard-layout {
            display: grid;
            grid-template-columns: 260px 1fr 340px;
            gap: 16px;
            max-width: 1440px;
            width: 100%;
        }

        @media (max-width: 1150px) {
            .dashboard-layout {
                grid-template-columns: 1fr;
            }
        }

        /* Brutalist Box Base */
        .brutal-box {
            background: var(--cream);
            border: 2.5px solid var(--border-color);
            box-shadow: var(--shadow-hard);
            border-radius: 4px;
            position: relative;
        }

        /* -------------------------------------------------------------
           LEFT SIDEBAR
        ------------------------------------------------------------- */
        .left-sidebar {
            display: flex;
            flex-direction: column;
            gap: 16px;
        }

        .brand-card {
            background: var(--canvas-bg);
            border: 2.5px solid var(--border-color);
            box-shadow: var(--shadow-hard);
            padding: 16px;
            color: var(--cream);
        }

        .brand-title {
            font-family: 'Archivo Black', sans-serif;
            font-size: 24px;
            letter-spacing: -0.5px;
            display: flex;
            align-items: center;
            gap: 8px;
            color: var(--yellow);
        }

        .brand-subtitle {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.05em;
            color: var(--cream);
            opacity: 0.85;
            margin-top: 4px;
        }

        .sticky-note {
            background: var(--yellow);
            border: 2.5px solid var(--border-color);
            box-shadow: var(--shadow-hard-lg);
            padding: 18px 16px;
            transform: rotate(-1.5deg);
            margin: 8px 0;
        }

        .sticky-tag {
            background: var(--pink);
            color: #fff;
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px;
            font-weight: 800;
            padding: 3px 6px;
            border: 1.5px solid #000;
            display: inline-block;
            margin-bottom: 8px;
        }

        .sticky-note h2 {
            font-family: 'Archivo Black', sans-serif;
            font-size: 16px;
            line-height: 1.2;
            margin-bottom: 8px;
            text-transform: uppercase;
        }

        .sticky-note p {
            font-size: 12px;
            line-height: 1.5;
            font-weight: 600;
        }

        .system-meta {
            background: var(--canvas-bg);
            border: 2px dashed #34d399;
            padding: 12px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            color: #a7f3d0;
            line-height: 1.7;
        }

        .pill-badge-group {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            margin-top: auto;
        }

        .pill-badge {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px;
            font-weight: 800;
            padding: 4px 8px;
            border: 2px solid #000;
            box-shadow: var(--shadow-hard-sm);
            text-transform: uppercase;
        }

        .pill-pink { background: var(--pink); color: #fff; }
        .pill-yellow { background: var(--yellow); color: #000; }

        /* -------------------------------------------------------------
           CENTER CONSOLE
        ------------------------------------------------------------- */
        .center-column {
            display: flex;
            flex-direction: column;
            gap: 16px;
        }

        .top-banner {
            background: var(--yellow);
            border: 2.5px solid var(--border-color);
            box-shadow: var(--shadow-hard);
            padding: 8px 14px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 800;
            display: flex;
            justify-content: space-between;
            align-items: center;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }

        .main-console {
            background: var(--cream);
            border: 2.5px solid var(--border-color);
            box-shadow: var(--shadow-hard);
            overflow: hidden;
        }

        .console-header {
            background: var(--yellow);
            border-bottom: 2.5px solid var(--border-color);
            padding: 10px 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .console-title {
            font-family: 'Archivo Black', sans-serif;
            font-size: 15px;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }

        .req-id {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 800;
        }

        .console-body {
            padding: 16px;
            display: flex;
            flex-direction: column;
            gap: 14px;
        }

        /* Voice Action Bar */
        .voice-action-bar {
            display: flex;
            align-items: center;
            gap: 12px;
            background: var(--canvas-bg);
            border: 2.5px solid var(--border-color);
            box-shadow: var(--shadow-hard-sm);
            padding: 10px 14px;
            border-radius: 4px;
        }

        .btn-record {
            background: var(--yellow);
            color: #000;
            border: 2px solid #000;
            box-shadow: var(--shadow-hard-sm);
            font-family: 'Archivo Black', sans-serif;
            font-size: 13px;
            padding: 10px 16px;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 8px;
            text-transform: uppercase;
            transition: all 0.1s;
        }

        .btn-record:hover {
            background: var(--yellow-hover);
            transform: translate(-1px, -1px);
            box-shadow: var(--shadow-hard);
        }

        .btn-record.recording {
            background: var(--pink);
            color: #fff;
            animation: pulse 1.2s infinite;
        }

        @keyframes pulse {
            0% { transform: scale(1); }
            50% { transform: scale(1.03); }
            100% { transform: scale(1); }
        }

        .waveform-canvas {
            flex: 1;
            height: 38px;
            background: rgba(0, 0, 0, 0.3);
            border: 1.5px solid #000;
            border-radius: 3px;
        }

        /* Controls Row */
        .controls-row {
            display: flex;
            gap: 12px;
        }

        .select-brutal {
            flex: 1;
            padding: 10px 12px;
            background: #fff;
            border: 2px solid #000;
            box-shadow: var(--shadow-hard-sm);
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            font-weight: 700;
            outline: none;
            cursor: pointer;
            text-transform: uppercase;
        }

        .btn-clear {
            background: #fff;
            border: 2px solid #000;
            box-shadow: var(--shadow-hard-sm);
            padding: 10px 14px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            font-weight: 800;
            cursor: pointer;
        }

        .btn-clear:hover { background: #f3f4f6; }

        /* Transcript Preview */
        .transcript-box {
            background: #fff;
            border: 2px solid #000;
            box-shadow: var(--shadow-hard-sm);
            padding: 12px;
        }

        .box-label {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px;
            font-weight: 800;
            text-transform: uppercase;
            color: var(--text-muted);
            margin-bottom: 4px;
            display: block;
        }

        .transcript-text {
            font-size: 14px;
            font-weight: 600;
            min-height: 22px;
        }

        /* Query Input Row */
        .input-query-row {
            display: flex;
            gap: 8px;
        }

        .input-query {
            flex: 1;
            padding: 12px 14px;
            background: #fff;
            border: 2px solid #000;
            box-shadow: var(--shadow-hard-sm);
            font-family: 'Outfit', sans-serif;
            font-size: 14px;
            font-weight: 600;
            outline: none;
        }

        .btn-ask {
            background: #000;
            color: #fff;
            border: 2px solid #000;
            box-shadow: var(--shadow-hard-sm);
            padding: 12px 20px;
            font-family: 'Archivo Black', sans-serif;
            font-size: 13px;
            cursor: pointer;
            text-transform: uppercase;
            transition: all 0.1s;
        }

        .btn-ask:hover {
            background: var(--yellow);
            color: #000;
            box-shadow: var(--shadow-hard);
            transform: translate(-1px, -1px);
        }

        /* Live Grounded Answer Card */
        .answer-card {
            background: var(--cream);
            border: 2.5px solid var(--border-color);
            box-shadow: var(--shadow-hard);
            overflow: hidden;
        }

        .answer-header {
            background: var(--pink);
            color: #fff;
            border-bottom: 2.5px solid var(--border-color);
            padding: 8px 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        .answer-body {
            padding: 20px;
            font-size: 17px;
            font-weight: 700;
            line-height: 1.6;
            background: #fff;
            border-bottom: 2.5px solid var(--border-color);
            min-height: 80px;
        }

        .citation-tag {
            background: var(--yellow);
            color: #000;
            border: 1.5px solid #000;
            box-shadow: 1.5px 1.5px 0px #000;
            padding: 2px 6px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            font-weight: 800;
            margin-left: 4px;
            cursor: pointer;
            display: inline-block;
        }

        .citation-tag:hover {
            background: var(--pink);
            color: #fff;
        }

        /* Latency Scoreboard Tiles */
        .latency-tiles-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            background: #fff;
        }

        .latency-tile {
            padding: 12px 14px;
            border-right: 2px solid #000;
            font-family: 'JetBrains Mono', monospace;
        }

        .latency-tile:last-child { border-right: none; }

        .tile-value {
            font-size: 18px;
            font-weight: 800;
            color: #000;
            display: block;
        }

        .tile-label {
            font-size: 9px;
            font-weight: 800;
            text-transform: uppercase;
            color: var(--text-muted);
            margin-top: 2px;
            display: block;
        }

        /* -------------------------------------------------------------
           RIGHT SIDEBAR (THE RECEIPTS)
        ------------------------------------------------------------- */
        .right-sidebar {
            display: flex;
            flex-direction: column;
            gap: 12px;
        }

        .receipts-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 800;
            color: var(--cream);
            text-transform: uppercase;
            padding: 0 4px;
        }

        .evidence-card {
            border: 2.5px solid #000;
            box-shadow: var(--shadow-hard);
            padding: 14px;
            border-radius: 4px;
            transition: transform 0.1s;
        }

        .evidence-card:hover {
            transform: translate(-2px, -2px);
            box-shadow: var(--shadow-hard-lg);
        }

        .card-yellow { background: var(--yellow); }
        .card-pink { background: var(--pink); color: #fff; }
        .card-cream { background: var(--cream); }

        .evidence-meta-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }

        .evidence-pill {
            background: #000;
            color: #fff;
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px;
            font-weight: 800;
            padding: 2px 6px;
            border-radius: 2px;
        }

        .evidence-score {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 800;
        }

        .evidence-title {
            font-family: 'Archivo Black', sans-serif;
            font-size: 14px;
            text-transform: uppercase;
            margin-bottom: 6px;
        }

        .evidence-text {
            font-size: 13px;
            line-height: 1.45;
            font-weight: 600;
            margin-bottom: 10px;
        }

        .evidence-footer {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px;
            font-weight: 700;
            display: flex;
            justify-content: space-between;
            opacity: 0.85;
            border-top: 1.5px solid rgba(0, 0, 0, 0.25);
            padding-top: 6px;
        }
    </style>
</head>
<body>
    <div class="dashboard-layout">
        
        <!-- LEFT SIDEBAR -->
        <div class="left-sidebar">
            <div class="brand-card">
                <div class="brand-title">🌴 VAANI</div>
                <div class="brand-subtitle">RAG STUDIO · GOA 2026</div>
            </div>

            <div class="sticky-note">
                <span class="sticky-tag">TASK #02</span>
                <h2>VOICE-ENABLED RAG MODEL</h2>
                <p>Speak a question, get a verified grounded answer in Hindi, Marathi, or English. Deterministic zero-hallucination synthesis.</p>
            </div>

            <div class="system-meta">
                <div>STATUS: <span style="color:#34d399; font-weight:800;">READY</span></div>
                <div>STT: SARVAM SAARAS v3</div>
                <div>RETRIEVAL: FAISS HNSW M=32</div>
                <div>CORPUS: 150K MSMARCO-XI</div>
                <div>SLA: &lt; 50ms RETRIEVAL</div>
            </div>

            <div class="pill-badge-group">
                <span class="pill-badge pill-pink">SAFE BY DESIGN</span>
                <span class="pill-badge pill-yellow">NO HALLUCINATIONS</span>
            </div>
        </div>

        <!-- CENTER CONSOLE -->
        <div class="center-column">
            
            <div class="top-banner">
                <span>● TASK 02 · VOICE RAG</span>
                <span>BUILD · LEARN · IMPACT</span>
                <span>CHAI POWERED ☕</span>
            </div>

            <div class="main-console brutal-box">
                <div class="console-header">
                    <span class="console-title">● VOICE CONSOLE</span>
                    <span class="req-id" id="reqId">REQ ID: READY</span>
                </div>

                <div class="console-body">
                    <!-- Voice Recording Bar -->
                    <div class="voice-action-bar">
                        <button class="btn-record" id="micBtn">
                            <span id="micDot" style="color:#ef4444;">●</span>
                            <span id="micLabel">START RECORDING</span>
                        </button>
                        <canvas class="waveform-canvas" id="waveCanvas"></canvas>
                    </div>

                    <!-- Controls Row -->
                    <div class="controls-row">
                        <select class="select-brutal" id="langSelect">
                            <option value="hi">हिंदी (Hindi - hi-IN)</option>
                            <option value="mr">मराठी (Marathi - mr-IN)</option>
                            <option value="en">English (en-IN)</option>
                        </select>
                        <button class="btn-clear" id="clearBtn">CLEAR ⌫</button>
                    </div>

                    <!-- Transcript Preview -->
                    <div class="transcript-box">
                        <span class="box-label">Transcript Preview</span>
                        <div class="transcript-text" id="transcriptText">Awaiting voice speech or typed input...</div>
                    </div>

                    <!-- Query Fallback Input -->
                    <div class="input-query-row">
                        <input type="text" class="input-query" id="queryInput" placeholder="Type your query fallback here (or speak into mic)...">
                        <button class="btn-ask" id="askBtn">ASK →</button>
                    </div>
                </div>
            </div>

            <!-- Live Grounded Answer -->
            <div class="answer-card brutal-box">
                <div class="answer-header">
                    <span>LIVE GROUNDED ANSWER</span>
                    <span id="guardrailBadge" style="background:#000; color:#fff; padding:2px 6px;">STATUS: STANDBY</span>
                </div>
                <div class="answer-body" id="answerContent">
                    Based on retrieved evidence: Ask a question in English, Hindi, or Marathi to inspect verified facts and microsecond telemetry.
                </div>
                
                <!-- Latency Scoreboard -->
                <div class="latency-tiles-grid">
                    <div class="latency-tile">
                        <span class="tile-value" id="latTotal">0.0 ms</span>
                        <span class="tile-label">TOTAL</span>
                    </div>
                    <div class="latency-tile">
                        <span class="tile-value" id="latRetrieval">0.0 ms</span>
                        <span class="tile-label">RETRIEVAL (FAISS)</span>
                    </div>
                    <div class="latency-tile">
                        <span class="tile-value" id="latSynthesis">0.0 ms</span>
                        <span class="tile-label">SYNTHESIS</span>
                    </div>
                    <div class="latency-tile">
                        <span class="tile-value" id="latGuardrails">0.0 ms</span>
                        <span class="tile-label">GUARDRAILS</span>
                    </div>
                </div>
            </div>

        </div>

        <!-- RIGHT SIDEBAR (THE RECEIPTS) -->
        <div class="right-sidebar">
            <div class="receipts-header">
                <span>02 / CITED EVIDENCE</span>
                <span>THE RECEIPTS</span>
            </div>
            
            <div id="receiptsContainer" style="display:flex; flex-direction:column; gap:12px;">
                <!-- Sample Receipts Placeholder -->
                <div class="evidence-card card-yellow">
                    <div class="evidence-meta-top">
                        <span class="evidence-pill">[S1] DENSE FAISS</span>
                        <span class="evidence-score">SIM: 0.8711</span>
                    </div>
                    <div class="evidence-title">MANHATTAN PROJECT</div>
                    <div class="evidence-text">मैनहट्टन परियोजना द्वितीय विश्व युद्ध के दौरान एक अनुसंधान और विकास उपक्रम था...</div>
                    <div class="evidence-footer">
                        <span>PARENT: HI-1185869</span>
                        <span>DEV-CORPUS</span>
                    </div>
                </div>

                <div class="evidence-card card-pink">
                    <div class="evidence-meta-top">
                        <span class="evidence-pill" style="background:#fff; color:#000;">[S2] HYBRID RRF</span>
                        <span class="evidence-score">SIM: 0.8655</span>
                    </div>
                    <div class="evidence-title">GROUNDED FACT</div>
                    <div class="evidence-text">इसके परमाणु बम ने द्वितीय विश्व युद्ध को समाप्त करने में मदद की।</div>
                    <div class="evidence-footer">
                        <span>PARENT: HI-1185870</span>
                        <span>DEV-CORPUS</span>
                    </div>
                </div>
            </div>
        </div>

    </div>

    <script>
        let mediaRecorder;
        let audioChunks = [];
        let recordedBlob = null;
        let isRecording = false;
        let audioContext, analyser, animId;

        const micBtn = document.getElementById('micBtn');
        const micLabel = document.getElementById('micLabel');
        const askBtn = document.getElementById('askBtn');
        const clearBtn = document.getElementById('clearBtn');
        const queryInput = document.getElementById('queryInput');
        const transcriptText = document.getElementById('transcriptText');
        const waveCanvas = document.getElementById('waveCanvas');
        const canvasCtx = waveCanvas.getContext('2d');

        function drawIdleWaveform() {
            canvasCtx.fillStyle = '#0a361f';
            canvasCtx.fillRect(0, 0, waveCanvas.width, waveCanvas.height);
            canvasCtx.strokeStyle = '#34d399';
            canvasCtx.lineWidth = 1.5;
            canvasCtx.beginPath();
            const slice = waveCanvas.width / 30;
            for (let i = 0; i < 30; i++) {
                const x = i * slice;
                const y = waveCanvas.height / 2 + Math.sin(i * 0.4) * 2;
                if (i === 0) canvasCtx.moveTo(x, y); else canvasCtx.lineTo(x, y);
            }
            canvasCtx.stroke();
        }
        drawIdleWaveform();

        function drawLiveWaveform() {
            if (!analyser) return;
            const bufferLength = analyser.frequencyBinCount;
            const dataArray = new Uint8Array(bufferLength);
            analyser.getByteTimeDomainData(dataArray);

            canvasCtx.fillStyle = '#0a361f';
            canvasCtx.fillRect(0, 0, waveCanvas.width, waveCanvas.height);
            canvasCtx.lineWidth = 2;
            canvasCtx.strokeStyle = '#ffde59';
            canvasCtx.beginPath();

            const sliceWidth = waveCanvas.width * 1.0 / bufferLength;
            let x = 0;

            for (let i = 0; i < bufferLength; i++) {
                const v = dataArray[i] / 128.0;
                const y = v * (waveCanvas.height / 2);
                if (i === 0) canvasCtx.moveTo(x, y); else canvasCtx.lineTo(x, y);
                x += sliceWidth;
            }
            canvasCtx.lineTo(waveCanvas.width, waveCanvas.height / 2);
            canvasCtx.stroke();

            if (isRecording) {
                animId = requestAnimationFrame(drawLiveWaveform);
            }
        }

        micBtn.onclick = async () => {
            if (!isRecording) {
                try {
                    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                    audioContext = new (window.AudioContext || window.webkitAudioContext)();
                    const source = audioContext.createMediaStreamSource(stream);
                    analyser = audioContext.createAnalyser();
                    analyser.fftSize = 256;
                    source.connect(analyser);

                    audioChunks = [];
                    mediaRecorder = new MediaRecorder(stream);
                    mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
                    mediaRecorder.onstop = () => {
                        recordedBlob = new Blob(audioChunks, { type: 'audio/wav' });
                        executePipeline();
                    };

                    mediaRecorder.start();
                    isRecording = true;
                    micBtn.classList.add('recording');
                    micLabel.innerText = "STOP & TRANSCRIBE";
                    drawLiveWaveform();
                } catch (e) {
                    alert("Microphone access denied: " + e);
                }
            } else {
                mediaRecorder.stop();
                isRecording = false;
                micBtn.classList.remove('recording');
                micLabel.innerText = "START RECORDING";
                cancelAnimationFrame(animId);
                drawIdleWaveform();
            }
        };

        clearBtn.onclick = () => {
            queryInput.value = '';
            transcriptText.innerText = 'Awaiting voice speech or typed input...';
            recordedBlob = null;
        };

        askBtn.onclick = () => {
            executePipeline();
        };

        queryInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') executePipeline();
        });

        async function executePipeline() {
            const textVal = queryInput.value.trim();
            const langVal = document.getElementById('langSelect').value;

            if (!textVal && !recordedBlob) return;

            askBtn.innerText = "RUNNING...";
            document.getElementById('guardrailBadge').innerText = "STATUS: EXECUTING";

            const formData = new FormData();
            if (textVal) formData.append('text', textVal);
            if (recordedBlob) formData.append('audio', recordedBlob, 'speech.wav');
            formData.append('language_hint', langVal);

            try {
                const res = await fetch('/query', { method: 'POST', body: formData });
                const data = await res.json();

                // Request ID
                document.getElementById('reqId').innerText = `REQ ID: ${Math.random().toString(36).substring(2, 8).toUpperCase()}`;

                // Transcript
                transcriptText.innerText = data.transcript || data.query;

                // Answer Display
                if (data.is_declined) {
                    document.getElementById('answerContent').innerHTML = `<span style="color:#ef4444;">${data.answer}</span>`;
                    document.getElementById('guardrailBadge').innerText = `DECLINED: ${data.decline_reason || 'POLICY'}`;
                } else {
                    document.getElementById('answerContent').innerHTML = `${data.answer} <span class="citation-tag">[S1]</span>`;
                    document.getElementById('guardrailBadge').innerText = "STATUS: ANSWERED WITH EVIDENCE";
                }

                // Latency Tiles
                document.getElementById('latTotal').innerText = `${data.total_latency_ms.toFixed(1)} ms`;
                
                let retMs = 0, genMs = 0, guardMs = 0;
                data.stage_timings.forEach(st => {
                    if (st.stage === 'hybrid_faiss_bm25_retrieval' || st.stage === 'query_vector_embedding') retMs += st.ms;
                    else if (st.stage === 'textrank_context_synthesis') genMs += st.ms;
                    else if (st.stage.includes('guardrail')) guardMs += st.ms;
                });

                document.getElementById('latRetrieval').innerText = `${retMs.toFixed(1)} ms`;
                document.getElementById('latSynthesis').innerText = `${genMs.toFixed(1)} ms`;
                document.getElementById('latGuardrails').innerText = `${guardMs.toFixed(1)} ms`;

                // Render Receipts (Cited Evidence)
                const receiptsContainer = document.getElementById('receiptsContainer');
                let receiptsHtml = '';
                const cardColors = ['card-yellow', 'card-pink', 'card-cream'];

                data.top_chunks.slice(0, 3).forEach((chunk, idx) => {
                    const colorClass = cardColors[idx % 3];
                    const isPink = colorClass === 'card-pink';
                    const pillStyle = isPink ? 'style="background:#fff; color:#000;"' : '';
                    
                    receiptsHtml += `
                    <div class="evidence-card ${colorClass}">
                        <div class="evidence-meta-top">
                            <span class="evidence-pill" ${pillStyle}>[S${idx+1}] ${chunk.dense_score > 0.8 ? 'DENSE FAISS' : 'HYBRID RRF'}</span>
                            <span class="evidence-score">SCORE: ${chunk.dense_score.toFixed(4)}</span>
                        </div>
                        <div class="evidence-title">${chunk.lang.toUpperCase()} EVIDENCE CHUNK</div>
                        <div class="evidence-text">${chunk.text}</div>
                        <div class="evidence-footer">
                            <span>DOC: ${chunk.doc_id}</span>
                            <span>MSMARCO-XI</span>
                        </div>
                    </div>`;
                });

                receiptsContainer.innerHTML = receiptsHtml;

            } catch (err) {
                alert("Execution error: " + err);
            } finally {
                askBtn.innerText = "ASK →";
                recordedBlob = null;
            }
        }
    </script>
</body>
</html>"""
