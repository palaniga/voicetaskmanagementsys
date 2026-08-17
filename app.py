from flask import Flask, jsonify, render_template_string, request

from voice_task import process_voice_text

app = Flask(__name__)

HTML_PAGE = """
<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>Voice Task Manager</title>
    <style>
      body { font-family: Arial, sans-serif; max-width: 720px; margin: 40px auto; padding: 16px; }
      .card { border: 1px solid #ddd; border-radius: 10px; padding: 16px; margin-bottom: 16px; }
      textarea, input, select { width: 100%; padding: 10px; margin-top: 8px; }
      button { padding: 10px 16px; margin-top: 10px; cursor: pointer; }
      button:disabled { cursor: not-allowed; opacity: 0.55; }
      .recording-controls { display: flex; gap: 10px; flex-wrap: wrap; }
      .record { background: #b91c1c; border: 1px solid #991b1b; color: white; }
      .stop { background: #374151; border: 1px solid #1f2937; color: white; }
      .status { padding: 10px; border-radius: 6px; margin-top: 12px; }
      .success { background: #e8f7ed; color: #166534; }
      .error { background: #fdecec; color: #b91c1c; }
    </style>
  </head>
  <body>
    <h1>Voice Task Manager</h1>
    <div class="card">
      <h2>Create a task by voice</h2>
      <label for="speech_language">Spoken language</label>
      <select id="speech_language">
        <option value="en-US">English</option>
        <option value="hi-IN">Hindi</option>
        <option value="bn-IN">Bengali</option>
        <option value="gu-IN">Gujarati</option>
        <option value="kn-IN">Kannada</option>
        <option value="ml-IN">Malayalam</option>
        <option value="mr-IN">Marathi</option>
        <option value="ta-IN">Tamil</option>
        <option value="te-IN">Telugu</option>
      </select>
      <label for="voice_text">Recognized speech</label>
      <textarea id="voice_text" rows="4" placeholder="Your spoken task will appear here" readonly></textarea>
      <div class="recording-controls">
        <button id="startRecordingButton" class="record" type="button" onclick="startSpeechRecognition()">Start recording</button>
        <button id="stopRecordingButton" class="stop" type="button" onclick="stopSpeechRecognition()" disabled>Stop recording</button>
      </div>
      <button type="button" onclick="submitVoice()">Create Vikunja task</button>
      <div id="voiceStatus" class="status"></div>
    </div>

    <script>
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      let recognition = null;
      let isListening = false;

      function setVoiceStatus(message, kind = '') {
        const voiceStatus = document.getElementById('voiceStatus');
        voiceStatus.className = `status ${kind}`.trim();
        voiceStatus.textContent = message;
      }

      function updateRecordingControls(listening) {
        document.getElementById('startRecordingButton').disabled = listening;
        document.getElementById('stopRecordingButton').disabled = !listening;
      }

      function startSpeechRecognition() {
        if (!SpeechRecognition) {
          setVoiceStatus('Speech recognition is not supported in this browser. Please use Chrome or Edge, or type the task text.', 'error');
          return;
        }

        if (isListening) {
          recognition.stop();
          return;
        }

        recognition = new SpeechRecognition();
        recognition.lang = document.getElementById('speech_language').value;
        recognition.continuous = false;
        recognition.interimResults = true;

        recognition.onstart = () => {
          isListening = true;
          updateRecordingControls(true);
          setVoiceStatus('Recording... speak your task, then select Stop recording.');
        };

        recognition.onresult = (event) => {
          let transcript = '';
          for (let index = event.resultIndex; index < event.results.length; index += 1) {
            transcript += event.results[index][0].transcript;
          }
          document.getElementById('voice_text').value = transcript.trim();
          if (event.results[event.results.length - 1].isFinal) {
            setVoiceStatus('Speech recognized. Review the text, then create the task.', 'success');
          }
        };

        recognition.onerror = (event) => {
          const messages = {
            'not-allowed': 'Microphone permission was denied. Allow microphone access and try again.',
            'no-speech': 'No speech was detected. Please try again.',
            'audio-capture': 'No microphone was found or it is unavailable.',
            'network': 'Speech recognition needs a network connection. Check your connection and try again.'
          };
          setVoiceStatus(messages[event.error] || `Speech recognition failed: ${event.error}.`, 'error');
        };

        recognition.onend = () => {
          isListening = false;
          updateRecordingControls(false);
        };

        try {
          recognition.start();
        } catch (error) {
          updateRecordingControls(false);
          setVoiceStatus(`Unable to start recording: ${error.message}`, 'error');
        }
      }

      function stopSpeechRecognition() {
        if (recognition && isListening) {
          recognition.stop();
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
          source_language: document.getElementById('speech_language').value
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
        } else {
          voiceStatus.className = 'status error';
          voiceStatus.textContent = data.error || 'Voice task creation failed.';
        }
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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
