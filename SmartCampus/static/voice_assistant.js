document.addEventListener("DOMContentLoaded", function () {
    const orb = document.getElementById("voiceOrb");
    const panel = document.getElementById("voicePanel");
    const closeButton = document.getElementById("voiceClose");
    const statusText = document.getElementById("voiceStatus");
    const transcriptBox = document.getElementById("voiceTranscript");
    const commandForm = document.getElementById("voiceAskForm");
    const commandInput = document.getElementById("voiceAskInput");
    if (!orb || !panel || !statusText || !transcriptBox) return;

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const synth = window.speechSynthesis;
    let recognition = null;
    let isListening = false;
    let finalTranscript = "";
    let lastHeardTranscript = "";
    let silenceTimer = null;

    function setAssistantState(state, message) {
        document.body.classList.toggle("voice-listening", state === "listening");
        document.body.classList.toggle("voice-thinking", state === "thinking");
        orb.dataset.state = state;
        statusText.textContent = message;
    }

    function renderTranscript(label, text, meta) {
        transcriptBox.innerHTML = `
            <span class="assistant-kicker">${label}</span>
            <p>${escapeHtml(text || "")}</p>
            ${meta ? `<small>${escapeHtml(meta)}</small>` : ""}
        `;
    }

    function escapeHtml(value) {
        return String(value || "")
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#039;");
    }

    function speak(text) {
        if (!synth || !text) return;
        synth.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = "en-IN";
        utterance.rate = 0.98;
        utterance.pitch = 1.05;
        synth.speak(utterance);
    }

    function postForm(url, data) {
        return fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: new URLSearchParams(data)
        }).then(response => {
            if (!response.ok) throw new Error("Request failed");
            return response.json();
        });
    }

    function showSuggestions(items) {
        if (!items || !items.length) return;
        transcriptBox.innerHTML += `
            <div class="assistant-suggestions">
                ${items.map(item => `<a href="${item.url}" class="voice-suggestion">${escapeHtml(item.label)}</a>`).join("")}
            </div>
        `;
    }

    function executeCommand(command, source) {
        const cleanedCommand = (command || "").trim();
        if (!cleanedCommand) {
            setAssistantState("idle", "I did not receive any words. Try again.");
            renderTranscript("No command", "Please speak or type a command like open attendance.");
            return Promise.resolve();
        }

        panel.classList.add("open");
        setAssistantState("thinking", "Understanding your request...");
        renderTranscript(source === "voice" ? "You said" : "Typed command", cleanedCommand, "Analyzing intent, matching LMS modules, and preparing navigation.");

        return postForm("/api/voice/interpret", { command: cleanedCommand }).then(data => {
            const confidence = Math.round(data.confidence || 0);
            const response = data.response || "Command processed";

            if (data.intent === "unknown" || !data.url) {
                setAssistantState("idle", "I need one more clue.");
                renderTranscript("Closest matches", response, `Confidence ${confidence}%`);
                showSuggestions(data.suggestions);
                speak(response);
                return;
            }

            setAssistantState("thinking", `${response} (${confidence}%)`);
            renderTranscript("Action", response, `Intent: ${data.intent || "module"} | Confidence: ${confidence}%`);
            speak(response);

            window.setTimeout(() => {
                window.location.href = data.url;
            }, 360);
        }).catch(() => {
            setAssistantState("idle", "Assistant service is not responding.");
            renderTranscript("Error", "I could not process that command. Please try again.");
        });
    }

    function configureRecognition() {
        if (!SpeechRecognition) return null;
        const instance = new SpeechRecognition();
        instance.lang = navigator.language && /^(hi|kn|en)/i.test(navigator.language) ? navigator.language : "en-IN";
        instance.interimResults = true;
        instance.continuous = false;
        instance.maxAlternatives = 5;

        instance.onstart = function () {
            finalTranscript = "";
            lastHeardTranscript = "";
            isListening = true;
            panel.classList.add("open");
            setAssistantState("listening", "Listening...");
            renderTranscript("Listening", "Speak now.");
        };

        instance.onresult = function (event) {
            let interim = "";
            for (let index = event.resultIndex; index < event.results.length; index++) {
                const phrase = event.results[index][0].transcript;
                if (event.results[index].isFinal) {
                    finalTranscript += phrase + " ";
                } else {
                    interim += phrase;
                }
            }
            lastHeardTranscript = (finalTranscript + interim).trim();
            renderTranscript("Live transcript", lastHeardTranscript || "Speak now.", "I will navigate when the phrase is complete.");
            window.clearTimeout(silenceTimer);
            silenceTimer = window.setTimeout(function () {
                if (isListening && recognition && lastHeardTranscript.length > 2) {
                    recognition.stop();
                }
            }, 1300);
        };

        instance.onerror = function (event) {
            const messages = {
                "not-allowed": "Microphone permission is blocked. Allow microphone access in the browser.",
                "service-not-allowed": "The browser blocked speech recognition. Use Chrome or Edge on localhost.",
                "no-speech": "No speech detected. Click the assistant and speak clearly.",
                "audio-capture": "No microphone found. Check your input device.",
                "network": "Speech recognition needs network access in this browser.",
                "aborted": "Listening stopped."
            };
            isListening = false;
            window.clearTimeout(silenceTimer);
            setAssistantState("idle", messages[event.error] || "I could not hear clearly.");
            renderTranscript("Listening issue", messages[event.error] || "Please try again.");
        };

        instance.onend = function () {
            isListening = false;
            window.clearTimeout(silenceTimer);
            document.body.classList.remove("voice-listening");
            const command = finalTranscript.trim() || lastHeardTranscript.trim();
            if (command) {
                executeCommand(command, "voice");
            } else if (orb.dataset.state === "listening") {
                setAssistantState("idle", "Ready.");
            }
        };

        return instance;
    }

    function startListening() {
        panel.classList.add("open");
        if (!SpeechRecognition) {
            setAssistantState("idle", "Speech recognition is not supported in this browser.");
            renderTranscript("Browser support", "Use Chrome or Edge for voice navigation. Typed commands still work.");
            speak("Speech recognition is not supported in this browser. Typed commands still work.");
            return;
        }
        if (isListening && recognition) {
            recognition.stop();
            return;
        }
        recognition = configureRecognition();
        try {
            recognition.start();
        } catch (error) {
            setAssistantState("idle", "Voice listener is already active. Try again in a moment.");
        }
    }

    orb.addEventListener("click", startListening);
    closeButton.addEventListener("click", function () {
        panel.classList.remove("open");
        if (recognition && isListening) recognition.stop();
        setAssistantState("idle", "Ready.");
    });

    document.querySelectorAll("[data-demo-command]").forEach(button => {
        button.addEventListener("click", function () {
            executeCommand(button.dataset.demoCommand, "typed");
        });
    });

    document.addEventListener("keydown", function (event) {
        if (event.altKey && event.key.toLowerCase() === "v") {
            event.preventDefault();
            startListening();
        }
        if (event.altKey && event.key.toLowerCase() === "a") {
            event.preventDefault();
            panel.classList.add("open");
            commandInput.focus();
        }
    });

    commandForm.addEventListener("submit", function (event) {
        event.preventDefault();
        const command = commandInput.value.trim();
        commandInput.value = "";
        executeCommand(command, "typed");
    });

    window.smartCampusVoice = { executeCommand, speak, startListening };
});
