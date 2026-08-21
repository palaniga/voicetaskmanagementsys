from flask import Flask, jsonify, render_template_string, request

from voice_task import process_voice_text, synthesize_speech, transcribe_audio

app = Flask(__name__)

HTML_PAGE = """
<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Voice Task Manager</title>
    <style>
      :root { --ink: #162339; --muted: #64748b; --line: #dce5f1; --primary: #4f46e5; --primary-dark: #3730a3; --surface: #ffffff; }
      * { box-sizing: border-box; }
      body { min-height: 100vh; margin: 0; padding: 44px 20px; font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--ink); background: radial-gradient(circle at 12% 5%, #dbeafe 0, transparent 29rem), radial-gradient(circle at 90% 90%, #ede9fe 0, transparent 32rem), #f8fafc; }
      .page { max-width: 780px; margin: 0 auto; }
      .hero { display: flex; align-items: center; gap: 16px; margin: 0 0 26px; }
      .logo { display: grid; place-items: center; width: 50px; height: 50px; border-radius: 16px; color: #fff; font-size: 24px; background: linear-gradient(135deg, #6366f1, #8b5cf6); box-shadow: 0 10px 25px #6366f155; }
      h1 { margin: 0; font-size: clamp(1.7rem, 4vw, 2.2rem); letter-spacing: -.045em; }
      .hero p { margin: 4px 0 0; color: var(--muted); font-size: .96rem; }
      .card { overflow: hidden; border: 1px solid #e5eaf2; border-radius: 22px; background: var(--surface); box-shadow: 0 20px 50px #0f172a12; }
      .card-head { padding: 25px 28px 20px; border-bottom: 1px solid #eef2f7; }
      h2 { margin: 0; font-size: 1.15rem; letter-spacing: -.02em; }
      .card-head p { margin: 7px 0 0; color: var(--muted); font-size: .92rem; }
      .card-body { padding: 24px 28px 28px; }
      label { display: block; margin: 0 0 8px; color: #334155; font-size: .85rem; font-weight: 700; }
      select, textarea { width: 100%; border: 1px solid var(--line); border-radius: 11px; padding: 12px 13px; color: var(--ink); font: inherit; background: #fbfdff; transition: border-color .2s, box-shadow .2s; }
      select { cursor: pointer; margin-bottom: 23px; }
      textarea { resize: vertical; line-height: 1.5; }
      select:focus, textarea:focus { outline: none; border-color: #818cf8; box-shadow: 0 0 0 4px #e0e7ff; background: #fff; }
      .recording-controls { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 17px 0 16px; }
      button { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 45px; padding: 11px 16px; border: 1px solid transparent; border-radius: 11px; font: inherit; font-weight: 700; cursor: pointer; transition: transform .15s, box-shadow .15s, background .15s; }
      button:hover:not(:disabled) { transform: translateY(-1px); }
      button:disabled { cursor: not-allowed; opacity: .52; }
      .record { color: #fff; background: #e11d48; box-shadow: 0 6px 16px #e11d4833; }
      .recording { animation: pulse 1.3s infinite; }
      .stop { color: #334155; border-color: var(--line); background: #fff; }
      .create { width: 100%; color: #fff; background: linear-gradient(135deg, var(--primary), #7c3aed); box-shadow: 0 9px 18px #4f46e538; }
      .create:hover:not(:disabled) { background: linear-gradient(135deg, var(--primary-dark), #6d28d9); }
      .status { display: none; margin-top: 17px; padding: 12px 14px; border-radius: 10px; color: #475569; font-size: .9rem; background: #f1f5f9; }
      .status:not(:empty) { display: block; }
      .success { color: #166534; background: #ecfdf3; border: 1px solid #bbf7d0; }
      .error { color: #b42318; background: #fef2f2; border: 1px solid #fecaca; }
      .footnote { margin: 16px 0 0; text-align: center; color: #94a3b8; font-size: .78rem; }
      @keyframes pulse { 50% { box-shadow: 0 0 0 7px #e11d4822; } }
      @media (max-width: 540px) { body { padding: 28px 14px; } .card-head, .card-body { padding-left: 19px; padding-right: 19px; } .recording-controls { grid-template-columns: 1fr; } }
    </style>
  </head>
  <body>
    <main class="page">
      <header class="hero">
        <div class="logo" aria-hidden="true">◉</div>
        <div><h1>Voice Task Manager</h1><p>Turn a thought into a task, hands-free.</p></div>
      </header>
    <div class="card">
      <div class="card-head"><h2>Create a task by voice</h2><p>Record in your preferred language. Sarvam AI transcribes it into English.</p></div>
      <div class="card-body">
      <label for="speech_language">Spoken language</label>
      <select id="speech_language">
        <option value="en-IN">English</option>
        <option value="hi-IN">Hindi</option>
        <option value="bn-IN">Bengali</option>
        <option value="gu-IN">Gujarati</option>
        <option value="kn-IN">Kannada</option>
        <option value="ml-IN">Malayalam</option>
        <option value="mr-IN">Marathi</option>
        <option value="ta-IN">Tamil</option>
        <option value="te-IN">Telugu</option>
      </select>
      <label for="voice_text">Recognized task text</label>
      <textarea id="voice_text" rows="4" placeholder="Your Sarvam transcription will appear here — you can edit it before creating the task."></textarea>
      <div class="recording-controls">
        <button id="startRecordingButton" class="record" type="button" onclick="startSpeechRecognition()"><span aria-hidden="true">●</span> Start recording</button>
        <button id="stopRecordingButton" class="stop" type="button" onclick="stopSpeechRecognition()" disabled><span aria-hidden="true">■</span> Stop recording</button>
      </div>
      <button class="create" type="button" onclick="submitVoice()">Create Vikunja task <span aria-hidden="true">→</span></button>
      <div id="voiceStatus" class="status" role="status" aria-live="polite"></div>
      </div>
    </div>
    <p class="footnote">Secure speech processing powered by Sarvam AI</p>
    </main>

    <script>
      let mediaRecorder = null;
      let audioChunks = [];
      let isListening = false;

      function setVoiceStatus(message, kind = '') {
        const voiceStatus = document.getElementById('voiceStatus');
        voiceStatus.className = `status ${kind}`.trim();
        voiceStatus.textContent = message;
      }

      function updateRecordingControls(listening) {
        const startButton = document.getElementById('startRecordingButton');
        startButton.disabled = listening;
        startButton.classList.toggle('recording', listening);
        document.getElementById('stopRecordingButton').disabled = !listening;
      }

      async function startSpeechRecognition() {
        if (isListening) {
          stopSpeechRecognition();
          return;
        }
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          mediaRecorder = new MediaRecorder(stream);
          audioChunks = [];
          mediaRecorder.ondataavailable = event => audioChunks.push(event.data);
          mediaRecorder.onstop = async () => {
            stream.getTracks().forEach(track => track.stop());
            isListening = false;
            updateRecordingControls(false);
            setVoiceStatus('Transcribing with Sarvam AI...');
            const audio = new Blob(audioChunks, { type: mediaRecorder.mimeType || 'audio/webm' });
            const form = new FormData();
            form.append('audio', audio, 'recording.webm');
            form.append('source_language', document.getElementById('speech_language').value);
            try {
              const response = await fetch('/api/transcribe', { method: 'POST', body: form });
              const data = await response.json();
              if (!response.ok) throw new Error(data.error || 'Transcription failed.');
              document.getElementById('voice_text').value = data.text;
              setVoiceStatus('Speech recognized by Sarvam AI. Review the text, then create the task.', 'success');
            } catch (error) { setVoiceStatus(error.message, 'error'); }
          };
          mediaRecorder.start();
          isListening = true;
          updateRecordingControls(true);
          setVoiceStatus('Recording... speak your task, then select Stop recording.');
        } catch (error) {
          updateRecordingControls(false);
          setVoiceStatus(`Unable to access the microphone: ${error.message}`, 'error');
        }
      }

      function stopSpeechRecognition() {
        if (mediaRecorder && isListening) {
          mediaRecorder.stop();
          setVoiceStatus('Finishing speech recognition...');
        }
      }

      async function submitVoice() {
        const voiceStatus = document.getElementById('voiceStatus');
        const text = document.getElementById('voice_text').value.trim();
        if (!text) {
          setVoiceStatus('Speak a task first, or enter its text.', 'error');
          return;
        }
        voiceStatus.className = 'status';
        voiceStatus.textContent = 'Creating task from recognized text...';

        const payload = {
          text,
          // Sarvam STT returns English text using mode="translate".
          source_language: 'en-IN'
        };

        const response = await fetch('/api/voice', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });

        const data = await response.json();
        if (response.ok) {
          voiceStatus.className = 'status success';
          voiceStatus.textContent = `Vikunja task created: ${data.result.english_text}`;
          playConfirmation(`Task created: ${data.result.english_text}`);
        } else {
          voiceStatus.className = 'status error';
          voiceStatus.textContent = data.error || 'Voice task creation failed.';
        }
      }

      async function playConfirmation(message) {
        try {
          const response = await fetch('/api/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: message }) });
          const data = await response.json();
          if (!response.ok) throw new Error(data.error || 'Speech generation failed.');
          new Audio(`data:audio/wav;base64,${data.audio}`).play();
        } catch (error) { setVoiceStatus(`Task created, but Sarvam speech confirmation failed: ${error.message}`, 'error'); }
      }
    </script>
  </body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/api/voice", methods=["POST"])
def voice_route():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    source_language = (data.get("source_language") or "en-US").strip()
    if not text:
        return jsonify({"error": "Text is required"}), 400

    try:
        result = process_voice_text(text, source_language)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"ok": True, "result": result}), 201


@app.route("/api/transcribe", methods=["POST"])
def transcribe_route():
    audio = request.files.get("audio")
    if audio is None or not audio.filename:
        return jsonify({"error": "Audio is required"}), 400
    try:
        result = transcribe_audio(audio.read(), audio.filename, audio.mimetype, request.form.get("source_language", "unknown"))
    except (ValueError, RuntimeError) as exc:
        return jsonify({"error": str(exc)}), 502
    return jsonify({"ok": True, **result})


@app.route("/api/speak", methods=["POST"])
def speak_route():
    data = request.get_json(silent=True) or {}
    try:
        audio = synthesize_speech((data.get("text") or "").strip(), "en-IN")
    except (ValueError, RuntimeError) as exc:
        return jsonify({"error": str(exc)}), 502
    return jsonify({"ok": True, "audio": audio})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
