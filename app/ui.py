"""
VAANI — Voice Indic RAG Command Center v2.
Dark glassmorphism × neon brutalism with live pipeline telemetry.
Features: TTS audio playback, LLM/TextRank mode toggle, cross-encoder rerank display.
"""

def get_command_center_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VAANI — Voice Indic RAG Studio | Hacker House Goa 2026</title>
    <meta name="description" content="Sub-50ms voice-enabled multilingual RAG with Groq LLM synthesis, cross-encoder reranking, Sarvam TTS, 4-tier guardrails, and semantic cache.">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=JetBrains+Mono:wght@400;600;800&family=Outfit:wght@400;600;700;800;900&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-deep: #080c14;
            --bg-card: rgba(14, 20, 35, 0.85);
            --bg-card-solid: #0e1423;
            --glass-border: rgba(255, 255, 255, 0.06);
            --glass-glow: rgba(52, 211, 153, 0.08);
            --neon-green: #34d399;
            --neon-cyan: #22d3ee;
            --neon-pink: #f472b6;
            --neon-yellow: #fbbf24;
            --neon-purple: #a78bfa;
            --neon-orange: #fb923c;
            --text-primary: #f1f5f9;
            --text-secondary: #94a3b8;
            --text-dim: #475569;
            --border-subtle: rgba(255,255,255,0.08);
            --shadow-neon: 0 0 30px rgba(52, 211, 153, 0.15);
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background: var(--bg-deep);
            color: var(--text-primary);
            font-family: 'Outfit', sans-serif;
            min-height: 100vh;
            overflow-x: hidden;
        }
        /* Animated gradient background */
        body::before {
            content: '';
            position: fixed; top: 0; left: 0; right: 0; bottom: 0;
            background: radial-gradient(ellipse at 20% 50%, rgba(52,211,153,0.06) 0%, transparent 50%),
                        radial-gradient(ellipse at 80% 20%, rgba(167,139,250,0.05) 0%, transparent 50%),
                        radial-gradient(ellipse at 50% 90%, rgba(244,114,182,0.04) 0%, transparent 50%);
            z-index: 0;
            animation: bgShift 20s ease infinite alternate;
        }
        @keyframes bgShift {
            0% { opacity: 1; }
            50% { opacity: 0.6; }
            100% { opacity: 1; }
        }
        .app-container {
            position: relative; z-index: 1;
            max-width: 1500px; margin: 0 auto; padding: 16px;
        }
        /* Top bar */
        .top-bar {
            display: flex; justify-content: space-between; align-items: center;
            padding: 12px 20px; margin-bottom: 16px;
            background: var(--bg-card);
            backdrop-filter: blur(20px);
            border: 1px solid var(--glass-border);
            border-radius: 12px;
        }
        .brand { display: flex; align-items: center; gap: 10px; }
        .brand-icon { font-size: 28px; }
        .brand-name {
            font-family: 'Archivo Black', sans-serif;
            font-size: 22px;
            background: linear-gradient(135deg, var(--neon-green), var(--neon-cyan));
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        }
        .brand-tag {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px; font-weight: 800;
            color: var(--text-dim);
            text-transform: uppercase; letter-spacing: 1px;
        }
        .top-pills { display: flex; gap: 8px; }
        .pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px; font-weight: 700;
            padding: 4px 10px; border-radius: 20px;
            border: 1px solid; display: flex; align-items: center; gap: 4px;
        }
        .pill-green { border-color: var(--neon-green); color: var(--neon-green); }
        .pill-pink { border-color: var(--neon-pink); color: var(--neon-pink); }
        .pill-cyan { border-color: var(--neon-cyan); color: var(--neon-cyan); }
        .pill-yellow { border-color: var(--neon-yellow); color: var(--neon-yellow); }
        .status-dot {
            width: 6px; height: 6px; border-radius: 50%;
            background: var(--neon-green); display: inline-block;
            animation: blink 2s infinite;
        }
        @keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.3} }

        /* Grid layout */
        .main-grid {
            display: grid;
            grid-template-columns: 1fr 340px;
            gap: 16px;
        }
        @media (max-width: 1000px) { .main-grid { grid-template-columns: 1fr; } }

        /* Glass card base */
        .glass-card {
            background: var(--bg-card);
            backdrop-filter: blur(20px);
            border: 1px solid var(--glass-border);
            border-radius: 14px;
            overflow: hidden;
        }
        .card-header {
            padding: 12px 18px;
            border-bottom: 1px solid var(--border-subtle);
            display: flex; justify-content: space-between; align-items: center;
        }
        .card-title {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px; font-weight: 800;
            text-transform: uppercase; letter-spacing: 1px;
            color: var(--text-secondary);
        }
        .card-badge {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px; font-weight: 700;
            padding: 3px 8px; border-radius: 6px;
        }
        .card-body { padding: 16px; }

        /* Voice console */
        .voice-bar {
            display: flex; align-items: center; gap: 10px;
            background: rgba(0,0,0,0.4);
            border: 1px solid var(--border-subtle);
            border-radius: 10px; padding: 10px 14px;
        }
        .btn-mic {
            background: linear-gradient(135deg, var(--neon-green), #059669);
            color: #000; border: none; border-radius: 10px;
            font-family: 'Archivo Black', sans-serif;
            font-size: 11px; padding: 12px 16px; cursor: pointer;
            display: flex; align-items: center; gap: 6px;
            text-transform: uppercase; white-space: nowrap;
            transition: all 0.2s; box-shadow: 0 0 20px rgba(52,211,153,0.3);
        }
        .btn-mic:hover { transform: scale(1.03); box-shadow: 0 0 30px rgba(52,211,153,0.5); }
        .btn-mic.recording {
            background: linear-gradient(135deg, var(--neon-pink), #be185d);
            box-shadow: 0 0 30px rgba(244,114,182,0.5);
            animation: pulse 1s infinite;
        }
        @keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.05)} }
        .waveform {
            flex: 1; height: 42px;
            background: rgba(0,0,0,0.3);
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
        }

        .controls-row { display: flex; gap: 10px; margin-top: 12px; }
        .select-glass {
            flex: 1; padding: 10px 12px;
            background: rgba(0,0,0,0.3); color: var(--text-primary);
            border: 1px solid var(--border-subtle); border-radius: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px; font-weight: 600; outline: none; cursor: pointer;
        }
        .select-glass option { background: var(--bg-card-solid); color: var(--text-primary); }
        .btn-ghost {
            background: transparent; color: var(--text-secondary);
            border: 1px solid var(--border-subtle); border-radius: 8px;
            padding: 10px 14px; font-family: 'JetBrains Mono', monospace;
            font-size: 11px; font-weight: 700; cursor: pointer;
            transition: all 0.2s;
        }
        .btn-ghost:hover { border-color: var(--neon-green); color: var(--neon-green); }

        .query-row { display: flex; gap: 8px; margin-top: 12px; }
        .input-query {
            flex: 1; padding: 14px 16px;
            background: rgba(0,0,0,0.3); color: var(--text-primary);
            border: 1px solid var(--border-subtle); border-radius: 10px;
            font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600;
            outline: none; transition: border-color 0.2s;
        }
        .input-query:focus { border-color: var(--neon-green); box-shadow: 0 0 15px rgba(52,211,153,0.15); }
        .input-query::placeholder { color: var(--text-dim); }
        .btn-ask {
            background: linear-gradient(135deg, var(--neon-green), var(--neon-cyan));
            color: #000; border: none; border-radius: 10px;
            padding: 14px 24px; font-family: 'Archivo Black', sans-serif;
            font-size: 12px; cursor: pointer; text-transform: uppercase;
            transition: all 0.2s; box-shadow: 0 0 20px rgba(52,211,153,0.2);
        }
        .btn-ask:hover { transform: scale(1.03); box-shadow: 0 0 30px rgba(52,211,153,0.4); }

        /* Answer section */
        .answer-section { margin-top: 16px; }
        .answer-box {
            padding: 20px;
            background: rgba(0,0,0,0.25);
            border: 1px solid var(--border-subtle);
            border-radius: 10px;
            font-size: 15px; font-weight: 600; line-height: 1.7;
            min-height: 60px;
        }
        .answer-text { animation: fadeIn 0.4s ease; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
        .tag-citation {
            background: rgba(52,211,153,0.15); color: var(--neon-green);
            font-family: 'JetBrains Mono', monospace; font-size: 10px; font-weight: 800;
            padding: 2px 6px; border-radius: 4px; margin-left: 2px;
        }
        .tag-cache {
            background: rgba(251,191,36,0.15); color: var(--neon-yellow);
            font-family: 'JetBrains Mono', monospace; font-size: 10px; font-weight: 800;
            padding: 2px 6px; border-radius: 4px; margin-left: 4px;
        }
        .tag-llm {
            background: rgba(167,139,250,0.15); color: var(--neon-purple);
            font-family: 'JetBrains Mono', monospace; font-size: 10px; font-weight: 800;
            padding: 2px 6px; border-radius: 4px; margin-left: 4px;
        }

        /* Audio player for TTS */
        .tts-player {
            margin-top: 10px; display: none; align-items: center; gap: 10px;
            background: rgba(167,139,250,0.08);
            border: 1px solid rgba(167,139,250,0.2);
            border-radius: 8px; padding: 8px 14px;
        }
        .tts-player.active { display: flex; }
        .tts-player audio { flex: 1; height: 32px; }
        .tts-label {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px; font-weight: 800;
            color: var(--neon-purple); text-transform: uppercase;
        }

        /* Latency tiles */
        .latency-grid {
            display: grid; grid-template-columns: repeat(5, 1fr);
            gap: 8px; margin-top: 14px;
        }
        .lat-tile {
            background: rgba(0,0,0,0.3);
            border: 1px solid var(--border-subtle);
            border-radius: 8px; padding: 10px; text-align: center;
        }
        .lat-value {
            font-family: 'JetBrains Mono', monospace;
            font-size: 18px; font-weight: 800;
            display: block;
        }
        .lat-label {
            font-family: 'JetBrains Mono', monospace;
            font-size: 9px; font-weight: 700;
            color: var(--text-dim); text-transform: uppercase; margin-top: 3px;
        }
        .lat-green .lat-value { color: var(--neon-green); }
        .lat-cyan .lat-value { color: var(--neon-cyan); }
        .lat-pink .lat-value { color: var(--neon-pink); }
        .lat-purple .lat-value { color: var(--neon-purple); }
        .lat-yellow .lat-value { color: var(--neon-yellow); }

        /* Guardrail panel */
        .guard-grid {
            display: grid; grid-template-columns: repeat(3, 1fr);
            gap: 6px; margin-top: 12px;
        }
        .guard-chip {
            font-family: 'JetBrains Mono', monospace;
            font-size: 9px; font-weight: 700;
            padding: 5px 8px; border-radius: 6px;
            display: flex; align-items: center; gap: 4px;
            border: 1px solid;
        }
        .guard-pass { border-color: rgba(52,211,153,0.3); color: var(--neon-green); background: rgba(52,211,153,0.08); }
        .guard-fail { border-color: rgba(244,114,182,0.3); color: var(--neon-pink); background: rgba(244,114,182,0.08); }
        .guard-idle { border-color: var(--border-subtle); color: var(--text-dim); background: transparent; }

        /* Waterfall */
        .waterfall-section { margin-top: 16px; }
        .wf-row {
            display: flex; align-items: center; gap: 8px;
            margin-bottom: 4px; animation: slideIn 0.3s ease forwards; opacity: 0;
        }
        @keyframes slideIn { from { opacity:0; transform:translateX(-10px); } to { opacity:1; transform:translateX(0); } }
        .wf-label {
            font-family: 'JetBrains Mono', monospace;
            font-size: 9px; font-weight: 700;
            color: var(--text-secondary);
            min-width: 110px; text-align: right;
            text-transform: uppercase;
        }
        .wf-track {
            flex: 1; height: 14px;
            background: rgba(255,255,255,0.03);
            border-radius: 4px; overflow: hidden;
        }
        .wf-fill {
            height: 100%; border-radius: 4px;
            transition: width 0.5s cubic-bezier(0.22, 1, 0.36, 1);
        }
        .wf-ms {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px; font-weight: 800;
            color: var(--text-secondary);
            min-width: 55px;
        }
        .fill-stt { background: linear-gradient(90deg, #3b82f6, #60a5fa); }
        .fill-guard { background: linear-gradient(90deg, #ec4899, #f472b6); }
        .fill-embed { background: linear-gradient(90deg, #8b5cf6, #a78bfa); }
        .fill-cache { background: linear-gradient(90deg, #f59e0b, #fbbf24); }
        .fill-retrieval { background: linear-gradient(90deg, #10b981, #34d399); }
        .fill-rerank { background: linear-gradient(90deg, #06b6d4, #22d3ee); }
        .fill-synth { background: linear-gradient(90deg, #f97316, #fb923c); }
        .fill-ground { background: linear-gradient(90deg, #ec4899, #f9a8d4); }
        .fill-tts { background: linear-gradient(90deg, #8b5cf6, #c4b5fd); }

        /* Right sidebar */
        .sidebar { display: flex; flex-direction: column; gap: 14px; }
        .sidebar-title {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px; font-weight: 800;
            color: var(--text-dim); text-transform: uppercase;
            letter-spacing: 1px; padding: 0 4px;
        }
        .evidence-card {
            background: var(--bg-card);
            backdrop-filter: blur(20px);
            border: 1px solid var(--glass-border);
            border-radius: 12px; padding: 14px;
            animation: cardSlide 0.35s ease forwards;
            opacity: 0;
        }
        @keyframes cardSlide { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:translateY(0); } }
        .ev-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
        .ev-rank {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px; font-weight: 800;
            padding: 3px 8px; border-radius: 6px;
        }
        .ev-rank-1 { background: rgba(52,211,153,0.15); color: var(--neon-green); }
        .ev-rank-2 { background: rgba(34,211,238,0.15); color: var(--neon-cyan); }
        .ev-rank-3 { background: rgba(167,139,250,0.15); color: var(--neon-purple); }
        .ev-score { font-family: 'JetBrains Mono', monospace; font-size: 10px; font-weight: 700; color: var(--text-dim); }
        .ev-text {
            font-size: 12px; line-height: 1.5; color: var(--text-secondary);
            font-weight: 500; max-height: 72px; overflow: hidden;
            margin-bottom: 8px;
        }
        .ev-footer {
            display: flex; justify-content: space-between;
            font-family: 'JetBrains Mono', monospace;
            font-size: 9px; font-weight: 700; color: var(--text-dim);
            border-top: 1px solid var(--border-subtle); padding-top: 6px;
        }

        /* System info cards */
        .sys-card {
            background: rgba(0,0,0,0.3);
            border: 1px solid var(--border-subtle);
            border-radius: 10px; padding: 12px;
        }
        .sys-row {
            display: flex; justify-content: space-between;
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px; padding: 3px 0;
        }
        .sys-key { color: var(--text-dim); font-weight: 600; }
        .sys-val { color: var(--neon-green); font-weight: 800; }

        .cache-bar-bg {
            background: rgba(255,255,255,0.05);
            border-radius: 4px; height: 6px; margin-top: 6px; overflow: hidden;
        }
        .cache-bar-fill {
            height: 100%; border-radius: 4px;
            background: linear-gradient(90deg, var(--neon-green), var(--neon-cyan));
            transition: width 0.5s ease;
        }
    </style>
</head>
<body>
<div class="app-container">
    <!-- Top Bar -->
    <div class="top-bar">
        <div class="brand">
            <span class="brand-icon">🌴</span>
            <div>
                <div class="brand-name">VAANI</div>
                <div class="brand-tag">Voice RAG Studio · Goa 2026</div>
            </div>
        </div>
        <div class="top-pills">
            <span class="pill pill-green"><span class="status-dot"></span> ONLINE</span>
            <span class="pill pill-cyan">GROQ LLM</span>
            <span class="pill pill-pink">4-TIER GUARD</span>
            <span class="pill pill-yellow">VOICE I/O</span>
        </div>
    </div>

    <!-- Main Grid -->
    <div class="main-grid">
        <!-- Left: Console -->
        <div style="display:flex; flex-direction:column; gap:14px;">
            <!-- Voice Console -->
            <div class="glass-card">
                <div class="card-header">
                    <span class="card-title">Voice Console</span>
                    <span class="card-badge" style="color:var(--neon-green); border:1px solid rgba(52,211,153,0.3); border-radius:6px;" id="reqBadge">READY</span>
                </div>
                <div class="card-body">
                    <div class="voice-bar">
                        <button class="btn-mic" id="micBtn">
                            <span id="micDot">●</span>
                            <span id="micLabel">RECORD</span>
                        </button>
                        <canvas class="waveform" id="waveCanvas"></canvas>
                    </div>
                    <div class="controls-row">
                        <select class="select-glass" id="langSelect">
                            <option value="hi">हिंदी (Hindi)</option>
                            <option value="mr">मराठी (Marathi)</option>
                            <option value="en">English</option>
                        </select>
                        <select class="select-glass" id="genMode" style="max-width:160px;">
                            <option value="">Auto (Hybrid)</option>
                            <option value="llm">LLM Only</option>
                            <option value="extractive">TextRank Only</option>
                        </select>
                        <button class="btn-ghost" id="clearBtn">CLEAR</button>
                    </div>
                    <div class="query-row">
                        <input type="text" class="input-query" id="queryInput" placeholder="Ask in English, Hindi, or Marathi...">
                        <button class="btn-ask" id="askBtn">ASK →</button>
                    </div>
                </div>
            </div>

            <!-- Answer -->
            <div class="glass-card answer-section">
                <div class="card-header">
                    <span class="card-title">Grounded Answer</span>
                    <span class="card-badge" id="statusBadge" style="color:var(--text-dim); border:1px solid var(--border-subtle); border-radius:6px;">STANDBY</span>
                </div>
                <div class="card-body">
                    <div class="answer-box" id="answerBox">
                        <span class="answer-text" style="color:var(--text-dim);">Speak or type a question to see grounded, cited answers with live pipeline telemetry.</span>
                    </div>
                    <!-- TTS Audio Player -->
                    <div class="tts-player" id="ttsPlayer">
                        <span class="tts-label">🔊 VOICE</span>
                        <audio id="ttsAudio" controls></audio>
                    </div>
                    <!-- Latency tiles -->
                    <div class="latency-grid">
                        <div class="lat-tile lat-green"><span class="lat-value" id="ltTotal">—</span><span class="lat-label">Total</span></div>
                        <div class="lat-tile lat-cyan"><span class="lat-value" id="ltRetrieval">—</span><span class="lat-label">Retrieval</span></div>
                        <div class="lat-tile lat-purple"><span class="lat-value" id="ltLLM">—</span><span class="lat-label">LLM/Synth</span></div>
                        <div class="lat-tile lat-pink"><span class="lat-value" id="ltGuard">—</span><span class="lat-label">Guardrails</span></div>
                        <div class="lat-tile lat-yellow"><span class="lat-value" id="ltTTS">—</span><span class="lat-label">TTS</span></div>
                    </div>
                    <!-- Guardrail chips -->
                    <div class="guard-grid" id="guardGrid">
                        <div class="guard-chip guard-idle" id="gRegex">● T1 REGEX</div>
                        <div class="guard-chip guard-idle" id="gIntent">● T3 INTENT</div>
                        <div class="guard-chip guard-idle" id="gCentroid">● T2 CENTROID</div>
                        <div class="guard-chip guard-idle" id="gChunk">● CHUNK SAFE</div>
                        <div class="guard-chip guard-idle" id="gGround">● GROUNDING</div>
                        <div class="guard-chip guard-idle" id="gCache">● CACHE</div>
                    </div>
                </div>
            </div>

            <!-- Pipeline Waterfall -->
            <div class="glass-card waterfall-section">
                <div class="card-header">
                    <span class="card-title">Pipeline Waterfall</span>
                    <span class="card-badge" id="wfTotal" style="color:var(--neon-green); font-family:'JetBrains Mono',monospace; font-size:11px; font-weight:800;">0.0 ms</span>
                </div>
                <div class="card-body" id="waterfallBars"></div>
            </div>
        </div>

        <!-- Right Sidebar -->
        <div class="sidebar">
            <span class="sidebar-title">Cited Evidence</span>
            <div id="evidenceContainer">
                <div class="evidence-card" style="opacity:1;">
                    <div class="ev-text" style="text-align:center; padding:16px 0; color:var(--text-dim);">
                        Evidence chunks appear here after querying...
                    </div>
                </div>
            </div>

            <span class="sidebar-title" style="margin-top:8px;">System</span>
            <div class="sys-card">
                <div class="sys-row"><span class="sys-key">STATUS</span><span class="sys-val" id="sysStatus">READY</span></div>
                <div class="sys-row"><span class="sys-key">STT</span><span class="sys-val">SARVAM v3</span></div>
                <div class="sys-row"><span class="sys-key">LLM</span><span class="sys-val">GROQ LLAMA 3.1</span></div>
                <div class="sys-row"><span class="sys-key">TTS</span><span class="sys-val">SARVAM BULBUL</span></div>
                <div class="sys-row"><span class="sys-key">RERANKER</span><span class="sys-val">MINILM CE</span></div>
                <div class="sys-row"><span class="sys-key">VECTORS</span><span class="sys-val">150K HNSW</span></div>
                <div class="sys-row"><span class="sys-key">SLA</span><span class="sys-val">&lt;50ms RET</span></div>
            </div>

            <span class="sidebar-title">Cache</span>
            <div class="sys-card">
                <div class="sys-row"><span class="sys-key">ENTRIES</span><span class="sys-val" id="cEntries">0</span></div>
                <div class="sys-row"><span class="sys-key">HITS</span><span class="sys-val" id="cHits">0</span></div>
                <div class="sys-row"><span class="sys-key">MISSES</span><span class="sys-val" id="cMisses">0</span></div>
                <div class="sys-row"><span class="sys-key">HIT RATE</span><span class="sys-val" id="cRate">0%</span></div>
                <div class="cache-bar-bg"><div class="cache-bar-fill" id="cBar" style="width:0%"></div></div>
            </div>
        </div>
    </div>
</div>

<script>
let mediaRecorder, audioChunks=[], recordedBlob=null, isRecording=false, audioContext, analyser, animId;
const micBtn=document.getElementById('micBtn'), micLabel=document.getElementById('micLabel');
const askBtn=document.getElementById('askBtn'), clearBtn=document.getElementById('clearBtn');
const queryInput=document.getElementById('queryInput');
const waveCanvas=document.getElementById('waveCanvas'), ctx=waveCanvas.getContext('2d');

function resizeCanvas(){waveCanvas.width=waveCanvas.offsetWidth;waveCanvas.height=waveCanvas.offsetHeight;}
resizeCanvas(); window.addEventListener('resize',resizeCanvas);

function drawIdle(){
    resizeCanvas(); ctx.fillStyle='rgba(0,0,0,0.3)'; ctx.fillRect(0,0,waveCanvas.width,waveCanvas.height);
    ctx.strokeStyle='rgba(52,211,153,0.4)'; ctx.lineWidth=1.5; ctx.beginPath();
    const s=waveCanvas.width/30;
    for(let i=0;i<30;i++){const x=i*s,y=waveCanvas.height/2+Math.sin(i*0.4+Date.now()*0.001)*3;
    i===0?ctx.moveTo(x,y):ctx.lineTo(x,y);}ctx.stroke();
}
drawIdle(); setInterval(drawIdle,100);

function drawLive(){
    if(!analyser)return;const buf=new Uint8Array(analyser.frequencyBinCount);
    analyser.getByteTimeDomainData(buf);ctx.fillStyle='rgba(0,0,0,0.3)';ctx.fillRect(0,0,waveCanvas.width,waveCanvas.height);
    ctx.lineWidth=2;ctx.strokeStyle='#fbbf24';ctx.beginPath();const sw=waveCanvas.width/buf.length;let x=0;
    for(let i=0;i<buf.length;i++){const v=buf[i]/128,y=v*(waveCanvas.height/2);i===0?ctx.moveTo(x,y):ctx.lineTo(x,y);x+=sw;}
    ctx.lineTo(waveCanvas.width,waveCanvas.height/2);ctx.stroke();
    if(isRecording)animId=requestAnimationFrame(drawLive);
}

micBtn.onclick=async()=>{
    if(!isRecording){
        try{const stream=await navigator.mediaDevices.getUserMedia({audio:true});
        audioContext=new(window.AudioContext||window.webkitAudioContext)();
        const src=audioContext.createMediaStreamSource(stream);analyser=audioContext.createAnalyser();analyser.fftSize=256;
        src.connect(analyser);audioChunks=[];mediaRecorder=new MediaRecorder(stream);
        mediaRecorder.ondataavailable=e=>audioChunks.push(e.data);
        mediaRecorder.onstop=()=>{recordedBlob=new Blob(audioChunks,{type:'audio/wav'});executePipeline();};
        mediaRecorder.start();isRecording=true;micBtn.classList.add('recording');micLabel.innerText='STOP';
        drawLive();}catch(e){alert('Mic denied: '+e);}
    }else{mediaRecorder.stop();isRecording=false;micBtn.classList.remove('recording');micLabel.innerText='RECORD';cancelAnimationFrame(animId);}
};
clearBtn.onclick=()=>{queryInput.value='';recordedBlob=null;};
askBtn.onclick=()=>executePipeline();
queryInput.addEventListener('keypress',e=>{if(e.key==='Enter')executePipeline();});

const STAGE_MAP={
    'stt_transcription':{l:'STT',c:'fill-stt'},'language_routing':{l:'LANG',c:'fill-stt'},
    'guardrail_t1_regex_safety':{l:'T1 REGEX',c:'fill-guard'},'guardrail_t3_intent_filter':{l:'T3 INTENT',c:'fill-guard'},
    'query_vector_embedding':{l:'EMBED',c:'fill-embed'},'guardrail_t2_centroid_distance':{l:'T2 CENTROID',c:'fill-guard'},
    'semantic_cache_lookup':{l:'CACHE',c:'fill-cache'},'hybrid_faiss_bm25_retrieval':{l:'RETRIEVAL',c:'fill-retrieval'},
    'cross_encoder_reranking':{l:'RERANK',c:'fill-rerank'},'guardrail_chunk_safety_scan':{l:'CHUNK SAFE',c:'fill-guard'},
    'textrank_context_synthesis':{l:'TEXTRANK',c:'fill-synth'},'groq_llm_synthesis':{l:'GROQ LLM',c:'fill-synth'},
    'guardrail_grounding_verification':{l:'GROUNDING',c:'fill-ground'},'sarvam_tts_synthesis':{l:'TTS',c:'fill-tts'},
};

function renderWaterfall(timings,total){
    const c=document.getElementById('waterfallBars');document.getElementById('wfTotal').innerText=total.toFixed(1)+' ms';
    const mx=Math.max(...timings.map(t=>t.ms),1);let h='';
    timings.forEach((t,i)=>{const cfg=STAGE_MAP[t.stage]||{l:t.stage.substring(0,12),c:'fill-stt'};
    const p=Math.max((t.ms/mx)*100,2);
    h+=`<div class="wf-row" style="animation-delay:${i*0.04}s"><span class="wf-label">${cfg.l}</span>
    <div class="wf-track"><div class="wf-fill ${cfg.c}" style="width:${p}%"></div></div>
    <span class="wf-ms">${t.ms.toFixed(2)} ms</span></div>`;});c.innerHTML=h;
}

function updateGuards(timings){
    const sm={};timings.forEach(t=>{sm[t.stage]=t;});
    const map={gRegex:'guardrail_t1_regex_safety',gIntent:'guardrail_t3_intent_filter',
    gCentroid:'guardrail_t2_centroid_distance',gChunk:'guardrail_chunk_safety_scan',
    gGround:'guardrail_grounding_verification',gCache:'semantic_cache_lookup'};
    for(const[id,stage]of Object.entries(map)){const el=document.getElementById(id);const st=sm[stage];
    if(!st){el.className='guard-chip guard-idle';continue;}
    if(stage==='semantic_cache_lookup'){const hit=st.details&&st.details.includes('HIT');
    el.className='guard-chip '+(hit?'guard-pass':'guard-idle');el.innerHTML=hit?'⚡ CACHE HIT':'● CACHE MISS';}
    else{el.className='guard-chip '+(st.success?'guard-pass':'guard-fail');
    el.innerHTML=(st.success?'✓ ':'✗ ')+el.innerText.replace(/[✓✗●⚡]\s?/g,'');}}
}

async function executePipeline(){
    const text=queryInput.value.trim();const lang=document.getElementById('langSelect').value;
    const gm=document.getElementById('genMode').value;
    if(!text&&!recordedBlob)return;
    askBtn.innerText='...';document.getElementById('statusBadge').innerText='EXECUTING';
    document.getElementById('sysStatus').innerText='PROCESSING';
    document.getElementById('sysStatus').style.color='#fbbf24';

    const fd=new FormData();
    if(text)fd.append('text',text);if(recordedBlob)fd.append('audio',recordedBlob,'speech.wav');
    fd.append('language_hint',lang);fd.append('enable_tts','true');
    if(gm)fd.append('generation_mode',gm);

    try{
        const res=await fetch('/query',{method:'POST',body:fd});const d=await res.json();
        document.getElementById('reqBadge').innerText='REQ-'+Math.random().toString(36).substring(2,7).toUpperCase();
        const isCacheHit=d.stage_timings.some(t=>t.stage==='semantic_cache_lookup'&&t.details&&t.details.includes('HIT'));
        const isLLM=d.generation_mode==='llm';

        if(d.is_declined){
            document.getElementById('answerBox').innerHTML=`<span class="answer-text" style="color:var(--neon-pink);">${d.answer}</span>`;
            document.getElementById('statusBadge').innerText='DECLINED';
            document.getElementById('statusBadge').style.color='var(--neon-pink)';
        }else{
            let ah=`<span class="answer-text">${d.answer}`;
            if(isLLM)ah+=` <span class="tag-llm">GROQ LLM</span>`;
            else ah+=` <span class="tag-citation">TEXTRANK</span>`;
            if(isCacheHit)ah+=` <span class="tag-cache">⚡ CACHED</span>`;
            ah+=`</span>`;
            document.getElementById('answerBox').innerHTML=ah;
            document.getElementById('statusBadge').innerText='ANSWERED';
            document.getElementById('statusBadge').style.color='var(--neon-green)';
        }

        // TTS audio playback
        const ttsPlayer=document.getElementById('ttsPlayer');
        if(d.audio_response_base64){
            const audio=document.getElementById('ttsAudio');
            audio.src='data:audio/wav;base64,'+d.audio_response_base64;
            ttsPlayer.classList.add('active');
        }else{ttsPlayer.classList.remove('active');}

        // Latency tiles
        document.getElementById('ltTotal').innerText=d.total_latency_ms.toFixed(1)+' ms';
        let retMs=0,synthMs=0,guardMs=0,ttsMs=d.tts_latency_ms||0;
        d.stage_timings.forEach(st=>{
            if(st.stage.includes('retrieval')||st.stage==='query_vector_embedding'||st.stage==='cross_encoder_reranking')retMs+=st.ms;
            else if(st.stage.includes('synthesis')||st.stage.includes('groq'))synthMs+=st.ms;
            else if(st.stage.includes('guardrail')||st.stage.includes('guard'))guardMs+=st.ms;
            else if(st.stage.includes('tts'))ttsMs=st.ms;
        });
        document.getElementById('ltRetrieval').innerText=retMs.toFixed(1)+' ms';
        document.getElementById('ltLLM').innerText=synthMs.toFixed(1)+' ms';
        document.getElementById('ltGuard').innerText=guardMs.toFixed(1)+' ms';
        document.getElementById('ltTTS').innerText=ttsMs.toFixed(1)+' ms';

        renderWaterfall(d.stage_timings,d.total_latency_ms);
        updateGuards(d.stage_timings);

        // Evidence cards
        const ec=document.getElementById('evidenceContainer');
        const rankCls=['ev-rank-1','ev-rank-2','ev-rank-3'];
        let eh='';
        (d.top_chunks||[]).slice(0,3).forEach((c,i)=>{
            const rc=rankCls[i]||'ev-rank-3';
            const scoreLabel=c.rerank_score>0?`CE: ${c.rerank_score.toFixed(3)}`:`Dense: ${c.dense_score.toFixed(3)}`;
            eh+=`<div class="evidence-card" style="animation-delay:${i*0.1}s">
                <div class="ev-top"><span class="ev-rank ${rc}">[S${i+1}] RANK #${c.rank}</span>
                <span class="ev-score">${scoreLabel}</span></div>
                <div class="ev-text">${c.text}</div>
                <div class="ev-footer"><span>${c.doc_id}</span><span>${c.lang.toUpperCase()} · MSMARCO-XI</span></div></div>`;
        });
        if(!eh)eh=`<div class="evidence-card" style="opacity:1;"><div class="ev-text" style="text-align:center;padding:16px 0;color:var(--text-dim);">Declined by guardrails.</div></div>`;
        ec.innerHTML=eh;

        // Cache stats
        try{const cs=await(await fetch('/cache-stats')).json();
        document.getElementById('cEntries').innerText=cs.cache_size;
        document.getElementById('cHits').innerText=cs.hits;
        document.getElementById('cMisses').innerText=cs.misses;
        document.getElementById('cRate').innerText=(cs.hit_rate*100).toFixed(1)+'%';
        document.getElementById('cBar').style.width=(cs.hit_rate*100)+'%';}catch(e){}

        document.getElementById('sysStatus').innerText='READY';
        document.getElementById('sysStatus').style.color='var(--neon-green)';
    }catch(err){
        document.getElementById('answerBox').innerHTML=`<span class="answer-text" style="color:var(--neon-pink);">Error: ${err.message}</span>`;
        document.getElementById('sysStatus').innerText='ERROR';
        document.getElementById('sysStatus').style.color='var(--neon-pink)';
    }finally{askBtn.innerText='ASK →';recordedBlob=null;}
}
</script>
</body>
</html>"""
