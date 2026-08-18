"""
Production Dark-Mode Command Center UI.
Interactive audio recorder, real-time stage latency flamegraph, and guardrail status badges.
"""

def get_command_center_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>HH Goa 2026 — Voice Indic RAG Command Center</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;800&family=Outfit:wght@400;600;800&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg: #090d16;
            --card-bg: #111827;
            --accent: #10b981;
            --accent-glow: rgba(16, 185, 129, 0.25);
            --danger: #ef4444;
            --warning: #f59e0b;
            --text-main: #f3f4f6;
            --text-muted: #9ca3af;
            --border: #1f2937;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background-color: var(--bg);
            color: var(--text-main);
            font-family: 'Outfit', sans-serif;
            min-height: 100vh;
            padding: 24px;
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding-bottom: 20px;
            border-bottom: 1px solid var(--border);
            margin-bottom: 24px;
        }
        .title-group h1 {
            font-size: 24px;
            font-weight: 800;
            background: linear-gradient(135deg, #34d399, #60a5fa);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .title-group p { font-size: 13px; color: var(--text-muted); margin-top: 4px; font-family: 'JetBrains Mono', monospace; }
        .badge-live {
            background: rgba(16, 185, 129, 0.15);
            border: 1px solid var(--accent);
            color: var(--accent);
            padding: 6px 12px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
            font-family: 'JetBrains Mono', monospace;
        }
        .grid-container {
            display: grid;
            grid-template-columns: 1fr 1.2fr;
            gap: 24px;
        }
        @media (max-width: 900px) { .grid-container { grid-template-columns: 1fr; } }
        .card {
            background: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 20px;
        }
        .card-header {
            font-size: 14px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--text-muted);
            margin-bottom: 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .input-group { margin-bottom: 16px; }
        label { display: block; font-size: 12px; color: var(--text-muted); margin-bottom: 6px; font-family: 'JetBrains Mono', monospace; }
        input[type="text"], select {
            width: 100%;
            padding: 12px 14px;
            background: #0b1120;
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--text-main);
            font-size: 14px;
            font-family: inherit;
            outline: none;
            transition: border-color 0.2s;
        }
        input[type="text"]:focus, select:focus { border-color: var(--accent); }
        .voice-section {
            background: #0b1120;
            border: 1px dashed var(--border);
            border-radius: 8px;
            padding: 20px;
            text-align: center;
            margin-bottom: 16px;
        }
        .mic-btn {
            background: #1f2937;
            border: 2px solid var(--border);
            color: var(--text-main);
            width: 64px;
            height: 64px;
            border-radius: 50%;
            cursor: pointer;
            font-size: 24px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
        }
        .mic-btn.recording {
            background: var(--danger);
            border-color: #fca5a5;
            animation: pulse 1.2s infinite;
        }
        @keyframes pulse { 0% { transform: scale(1); } 50% { transform: scale(1.08); } 100% { transform: scale(1); } }
        .btn-submit {
            width: 100%;
            padding: 14px;
            background: var(--accent);
            color: #042f2e;
            border: none;
            border-radius: 8px;
            font-weight: 700;
            font-size: 14px;
            cursor: pointer;
            transition: opacity 0.2s;
        }
        .btn-submit:hover { opacity: 0.9; }
        .response-box {
            background: #0b1120;
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 16px;
            min-height: 100px;
            line-height: 1.6;
            font-size: 15px;
        }
        .telemetry-row {
            display: flex;
            justify-content: space-between;
            background: #0b1120;
            border-radius: 6px;
            padding: 10px 14px;
            margin-bottom: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 13px;
        }
        .telemetry-stage { color: var(--text-muted); }
        .telemetry-ms { font-weight: 700; color: var(--accent); }
        .guard-badge {
            display: inline-block;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
            margin-right: 6px;
        }
        .guard-pass { background: rgba(16, 185, 129, 0.15); color: var(--accent); }
        .guard-fail { background: rgba(239, 68, 68, 0.15); color: var(--danger); }
        .chunks-list { margin-top: 12px; }
        .chunk-card {
            background: #0b1120;
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 12px;
            margin-bottom: 8px;
            font-size: 13px;
        }
        .chunk-meta {
            font-size: 11px;
            color: var(--text-muted);
            font-family: 'JetBrains Mono', monospace;
            margin-bottom: 4px;
        }
    </style>
</head>
<body>
    <div class="header">
        <div class="title-group">
            <h1>🌴 HH GOA 2026 — VOICE INDIC RAG</h1>
            <p>Sub-50ms Hybrid FAISS HNSW + TextRank Deterministic Synthesis</p>
        </div>
        <div class="badge-live">● SLA &lt; 200ms POST-STT</div>
    </div>

    <div class="grid-container">
        <!-- Input Column -->
        <div class="card">
            <div class="card-header">Input Query / Voice</div>
            
            <div class="input-group">
                <label>Language Router</label>
                <select id="langSelect">
                    <option value="hi">Hindi (हिंदी - hi)</option>
                    <option value="mr">Marathi (मराठी - mr)</option>
                    <option value="en">English (en)</option>
                </select>
            </div>

            <div class="input-group">
                <label>Text Query</label>
                <input type="text" id="queryText" placeholder="Ask a factual question...">
            </div>

            <div class="voice-section">
                <button class="mic-btn" id="micBtn">🎤</button>
                <p id="voiceStatus" style="font-size: 12px; color: var(--text-muted); margin-top: 8px;">Click to Record Voice (Sarvam Saaras v3)</p>
            </div>

            <button class="btn-submit" id="submitBtn">Execute RAG Pipeline</button>
        </div>

        <!-- Telemetry & Response Column -->
        <div class="card">
            <div class="card-header">
                <span>Output & Latency Flamegraph</span>
                <span id="totalLatencyBadge" style="color: var(--accent); font-family: 'JetBrains Mono';">0.0ms</span>
            </div>

            <label>Synthesized Answer</label>
            <div class="response-box" id="answerBox">Awaiting query input...</div>

            <label>Guardrail Security & Grounding</label>
            <div id="guardrailsBox" style="margin-bottom: 16px;">
                <span class="guard-badge guard-pass">SAFE</span>
                <span class="guard-badge guard-pass">ON-TOPIC</span>
                <span class="guard-badge guard-pass">GROUNDED (100%)</span>
            </div>

            <label>Stage Latency Telemetry</label>
            <div id="telemetryBox">
                <div class="telemetry-row">
                    <span class="telemetry-stage">stt_transcription</span>
                    <span class="telemetry-ms">0.00ms</span>
                </div>
                <div class="telemetry-row">
                    <span class="telemetry-stage">hybrid_faiss_bm25_retrieval</span>
                    <span class="telemetry-ms">0.00ms</span>
                </div>
                <div class="telemetry-row">
                    <span class="telemetry-stage">textrank_context_synthesis</span>
                    <span class="telemetry-ms">0.00ms</span>
                </div>
            </div>

            <label style="margin-top: 16px; display: block;">Retrieved Context Passages</label>
            <div class="chunks-list" id="chunksBox"></div>
        </div>
    </div>

    <script>
        let mediaRecorder;
        let audioChunks = [];
        let recordedBlob = null;
        const micBtn = document.getElementById('micBtn');
        const voiceStatus = document.getElementById('voiceStatus');
        const submitBtn = document.getElementById('submitBtn');

        micBtn.onclick = async () => {
            if (mediaRecorder && mediaRecorder.state === "recording") {
                mediaRecorder.stop();
                micBtn.classList.remove('recording');
                voiceStatus.innerText = "Audio recorded. Click 'Execute RAG Pipeline'.";
            } else {
                audioChunks = [];
                const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                mediaRecorder = new MediaRecorder(stream);
                mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
                mediaRecorder.onstop = () => {
                    recordedBlob = new Blob(audioChunks, { type: 'audio/wav' });
                };
                mediaRecorder.start();
                micBtn.classList.add('recording');
                voiceStatus.innerText = "Recording... Click again to stop.";
            }
        };

        submitBtn.onclick = async () => {
            submitBtn.innerText = "Processing...";
            const formData = new FormData();
            const textVal = document.getElementById('queryText').value;
            const langVal = document.getElementById('langSelect').value;

            if (textVal) formData.append('text', textVal);
            if (recordedBlob) formData.append('audio', recordedBlob, 'voice.wav');
            formData.append('language_hint', langVal);

            try {
                const res = await fetch('/query', { method: 'POST', body: formData });
                const data = await res.json();

                document.getElementById('answerBox').innerText = data.answer;
                document.getElementById('totalLatencyBadge').innerText = `${data.total_latency_ms}ms`;

                // Render Guardrails
                const g = data.guardrails;
                let gHtml = '';
                gHtml += g.is_safe ? '<span class="guard-badge guard-pass">SAFE</span>' : '<span class="guard-badge guard-fail">SECURITY_BLOCKED</span>';
                gHtml += g.is_on_topic ? `<span class="guard-badge guard-pass">ON-TOPIC (dist: ${g.centroid_distance})</span>` : '<span class="guard-badge guard-fail">OFF-TOPIC</span>';
                gHtml += g.is_grounded ? `<span class="guard-badge guard-pass">GROUNDED (${Math.round(g.grounding_overlap * 100)}%)</span>` : '<span class="guard-badge guard-fail">UNGROUNDED</span>';
                document.getElementById('guardrailsBox').innerHTML = gHtml;

                // Render Telemetry
                let tHtml = '';
                data.stage_timings.forEach(st => {
                    tHtml += `<div class="telemetry-row">
                        <span class="telemetry-stage">${st.stage}</span>
                        <span class="telemetry-ms">${st.ms.toFixed(2)}ms</span>
                    </div>`;
                });
                document.getElementById('telemetryBox').innerHTML = tHtml;

                // Render Chunks
                let cHtml = '';
                data.top_chunks.forEach(c => {
                    cHtml += `<div class="chunk-card">
                        <div class="chunk-meta">[Rank ${c.rank}] [${c.lang.toUpperCase()}] RRF: ${c.rrf_score.toFixed(4)} | FAISS: ${c.dense_score.toFixed(4)} | BM25: ${c.bm25_score.toFixed(2)}</div>
                        <div>${c.text}</div>
                    </div>`;
                });
                document.getElementById('chunksBox').innerHTML = cHtml;

            } catch (err) {
                alert('Pipeline error: ' + err);
            } finally {
                submitBtn.innerText = "Execute RAG Pipeline";
                recordedBlob = null;
            }
        };
    </script>
</body>
</html>"""
