"""
Jarvis - a small voice assistant for Windows.

Setup:      pip install SpeechRecognition PyAudio pywin32 requests edge-tts psutil
Run:        python jarvis.py
Type test:  python jarvis.py --text        (no microphone needed)
Autostart:  python jarvis.py --install     (starts hidden at every login)
Remove:     python jarvis.py --uninstall
"""

import ctypes
import difflib
import json
import logging
import os
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import quote, quote_plus, urlencode

import requests

WAKE = re.compile(r"\b(jarvis|jervis|jarves)\b")
LANGUAGE = "en-IN"          # use "en-US" or "en-GB" if it suits your accent better
LOG_FILE = Path(__file__).with_name("jarvis.log")

# "open <name>" -> program or website. Add your own here.
APPS = {
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "file explorer": "explorer.exe",
    "task manager": "taskmgr.exe",
}
SITES = {
    "wikipedia": "https://www.wikipedia.org",
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
}

# Spoken names that differ from the name in the Start menu.
ALIASES = {
    "vs code": "visual studio code",
    "vscode": "visual studio code",
    "browser": "microsoft edge",
}

# Other nice voices: en-GB-SoniaNeural, en-IN-PrabhatNeural, en-IN-NeerjaNeural,
# en-US-AriaNeural. List them all with:  edge-tts --list-voices
VOICE = "en-GB-RyanNeural"

# People you email, by the name you will say. Put real addresses here.
CONTACTS = {
    # "mom": "mom@example.com",
    # "rahul": "rahul@example.com",
}
EMAIL_WITH = "gmail"        # "gmail" (in the browser) or "default" (your mail app)

# Spoken name -> process name, where the two differ (used for closing).
PROCESS_NAMES = {
    "chrome": "chrome", "google chrome": "chrome",
    "edge": "msedge", "microsoft edge": "msedge", "browser": "msedge",
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt",
    "vs code": "code", "vscode": "code", "visual studio code": "code",
    "paint": "mspaint", "command prompt": "cmd",
    "vlc media player": "vlc",
}

_recognizer = None
EVENTS = queue.Queue()      # messages for the chat window
PORT = 47821                # used to find a copy that is already running
TEXT_MODE = "--text" in sys.argv
_voice = None


def emit(kind, value=""):
    EVENTS.put((kind, value))


def play_mp3(path):
    """Play an mp3 with the player built into Windows and wait until it ends."""
    def mci(command):
        error = ctypes.windll.winmm.mciSendStringW(command, None, 0, None)
        if error:
            raise OSError(f"Audio playback error {error}")

    mci(f'open "{path}" type mpegvideo alias jarvis')
    try:
        mci("play jarvis wait")
    finally:
        mci("close jarvis")


def neural_speak(text):
    """Natural-sounding online voice."""
    import edge_tts
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "speech.mp3")
        edge_tts.Communicate(text, VOICE).save_sync(path)
        emit("state", "speaking")
        play_mp3(path)


def windows_speak(text):
    """Offline backup voice."""
    global _voice
    if _voice is None:
        import win32com.client
        _voice = win32com.client.Dispatch("SAPI.SpVoice")
    emit("state", "speaking")
    _voice.Speak(text)


def speak(text):
    logging.info("Jarvis: %s", text)
    if sys.stdout:                      # there is no console under pythonw
        print("Jarvis:", text)
    emit("jarvis", text)
    if sys.platform != "win32":
        return
    try:
        neural_speak(text)
    except Exception:
        logging.exception("Neural voice failed, using the Windows voice")
        try:
            windows_speak(text)
        except Exception:
            logging.exception("Could not speak")
    emit("state", "idle")


# ---------------------------------------------------------------- actions

def wikipedia_lookup(topic):
    api = "https://en.wikipedia.org/w/api.php"
    headers = {"User-Agent": "JarvisAssistant/1.0 (personal project)"}

    def get(**params):
        params.update(action="query", format="json", formatversion=2)
        reply = requests.get(api, params=params, headers=headers, timeout=10)
        reply.raise_for_status()
        return reply.json()

    try:
        hits = get(list="search", srsearch=topic, srlimit=1)["query"]["search"]
        if not hits:
            speak(f"I found nothing on Wikipedia about {topic}.")
            return
        title = hits[0]["title"]
        page = get(titles=title, prop="extracts|info", inprop="url",
                   exsentences=5, explaintext=1, redirects=1)["query"]["pages"][0]
    except (requests.RequestException, KeyError, ValueError):
        logging.exception("Wikipedia lookup failed")
        speak("I could not reach Wikipedia.")
        return

    summary = re.sub(r"=+[^=]+=+", " ", page.get("extract", "")).strip()
    speak(summary or f"Here is the page for {title}.")   # speak first...
    webbrowser.open(page["fullurl"])                     # ...then open


def youtube_search(topic):
    speak(f"Opening {topic} on YouTube.")
    webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(topic))


_installed = {}


def installed_apps():
    """{name: app id} for everything in the Start menu, including Store apps."""
    script = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
              "Get-StartApps | ConvertTo-Json -Compress")
    try:
        output = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, encoding="utf-8", timeout=30, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        entries = json.loads(output)
    except (OSError, subprocess.SubprocessError, ValueError):
        logging.exception("Could not list installed apps")
        return {}
    if isinstance(entries, dict):       # only one app: not wrapped in a list
        entries = [entries]
    return {e["Name"].lower(): e["AppID"] for e in entries
            if "uninstall" not in e["Name"].lower()}


def find_app(spoken, apps):
    """Best matching installed app name, or None."""
    spoken = ALIASES.get(spoken, spoken)
    if spoken in apps:
        return spoken
    # whole words: "chrome" -> "google chrome"
    whole = re.compile(rf"\b{re.escape(spoken)}\b")
    matches = [name for name in apps if whole.search(name)]
    if matches:
        return min(matches, key=len)
    # ignore spaces: "whats app" -> "whatsapp"
    squashed = {re.sub(r"\W", "", name): name for name in apps}
    close = difflib.get_close_matches(re.sub(r"\W", "", spoken), list(squashed),
                                      n=1, cutoff=0.75)
    return squashed[close[0]] if close else None


def open_target(name):
    name = re.sub(r" (app|application)$", "", name)
    if name in SITES:
        speak(f"Opening {name}.")
        webbrowser.open(SITES[name])
        return
    try:
        if name in APPS:
            speak(f"Opening {name}.")
            os.startfile(APPS[name])
            return
        found = find_app(name, _installed)
        if not found:                   # first use, or newly installed
            _installed.clear()
            _installed.update(installed_apps())
            found = find_app(name, _installed)
        if found:
            speak(f"Opening {found}.")
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + _installed[found]])
        else:
            speak(f"I could not find an app called {name}.")
    except OSError:
        logging.exception("Could not open %s", name)
        speak(f"I could not open {name}.")


# ---------------------------------------------------------------- closing

def window_matches(name, title, process, window_class):
    """Does this window belong to the app the user named?"""
    name = ALIASES.get(name, name)
    title, process = title.lower(), process.lower().removesuffix(".exe")
    if "jarvis" in title:               # never close our own window
        return False
    if name in ("file explorer", "explorer"):
        return window_class == "CabinetWClass"      # folders, not the desktop
    if process == "explorer":
        return False
    wanted = {name, PROCESS_NAMES.get(name, name)}
    if name in ("cmd", "command prompt"):
        wanted |= {"cmd", "command prompt"}
    if process in wanted or process == name.replace(" ", ""):
        return True
    # Titles usually end with the app name: "Untitled - Notepad"
    last = re.split(r" [-\u2013\u2014] ", title)[-1]
    last = last.split("\\")[-1].removesuffix(".exe").strip()
    return any(last == w or last.endswith(" " + w) for w in wanted)


def open_windows():
    """(handle, title, process name, class) for every visible window."""
    import psutil
    import win32gui
    import win32process
    found = []

    def collect(hwnd, _):
        title = win32gui.GetWindowText(hwnd)
        if win32gui.IsWindowVisible(hwnd) and title:
            try:
                pid = win32process.GetWindowThreadProcessId(hwnd)[1]
                process = psutil.Process(pid).name()
            except psutil.Error:
                process = ""
            found.append((hwnd, title, process, win32gui.GetClassName(hwnd)))

    win32gui.EnumWindows(collect, None)
    return found


def close_window(hwnd):
    """Same as clicking X, so the app can still ask you to save."""
    import win32gui
    win32gui.PostMessage(hwnd, 0x0010, 0, 0)        # WM_CLOSE


def close_target(name):
    name = re.sub(r" (app|application|window)$", "", name)
    matches = [w[0] for w in open_windows() if window_matches(name, *w[1:])]
    if not matches:
        speak(f"I don't see {name} open.")
        return
    speak(f"Closing {name}.")
    failed = False
    for hwnd in matches:
        try:
            close_window(hwnd)
        except Exception:               # e.g. the app runs as administrator
            logging.exception("Could not close %s", name)
            failed = True
    if failed:
        speak(f"Windows would not let me close {name}.")


# ---------------------------------------------------------------- email

def ask(question):
    """Ask something and return the answer as spoken (or typed)."""
    speak(question)
    if TEXT_MODE:
        return input("You: ").strip()
    beep()
    return listen(_recognizer, timeout=10, report=True,
                  keep_case=True, limit=30).strip()


def cancelled(answer):
    return answer.lower() in ("cancel", "cancel email", "stop")


def sentence(text):
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".?!," else text + "."


def write_email(person=None):
    person = person or ask("Who is it for?")
    if cancelled(person):
        return speak("Email cancelled.")
    key = person.lower()
    to = CONTACTS.get(key, person if "@" in person else "")
    if not to:
        speak("I don't have that address, so please fill it in yourself.")

    subject = ask("What is the subject?")
    if cancelled(subject):
        return speak("Email cancelled.")

    lines, silences = [], 0
    answer = ask("Tell me the message. Say done when you have finished.")
    while silences < 2 and answer.lower() not in ("done", "i am done", "that's all"):
        if cancelled(answer):
            return speak("Email cancelled.")
        if answer:
            lines.append(sentence(answer))
            silences = 0
        else:
            silences += 1
        answer = ask("Go on." if answer else "Anything else? Or say done.")

    subject = subject[:1].upper() + subject[1:]
    body = " ".join(lines)
    if EMAIL_WITH == "gmail":
        url = "https://mail.google.com/mail/?" + urlencode(
            {"view": "cm", "fs": 1, "to": to, "su": subject, "body": body})
    else:
        url = (f"mailto:{quote(to, safe='@')}?subject={quote(subject)}"
               f"&body={quote(body)}")
    webbrowser.open(url)
    speak("Your draft is open. Check it, then press send.")


# ---------------------------------------------------------------- commands

def handle(command):
    """Run one command (wake word already removed). Returns False to quit."""
    command = re.sub(r"[,.?!]", " ", command.lower())
    command = " ".join(command.split())
    command = command.replace("you tube", "youtube")
    command = re.sub(r"^(please |can you |could you )+", "", command)
    command = re.sub(r" please$", "", command)

    if command in ("exit", "quit", "goodbye", "stop listening", "shut yourself down",
                   "close jarvis"):
        speak("Goodbye.")
        return False

    match = re.match(r"^(?:write|compose|draft|send|type) (?:(?:a|an) )?(?:new )?"
                     r"(?:e[ -]?mail|mail)(?: to (.+))?$", command)
    if match:
        write_email(match.group(1))
        return True

    match = re.match(r"^(?:close|quit|exit|kill) (?:the )?(.+)$", command)
    if match:
        close_target(match.group(1))
        return True

    match = re.match(r"^(?:open|launch|start) (?:the )?(.+)$", command)
    if match:
        open_target(match.group(1))
        return True

    # Where to search: "..., youtube" / "... on wikipedia". Default is Wikipedia.
    source = None
    match = re.search(r"(?: (?:on|in|from))? (youtube|wikipedia|wiki)$", command)
    if match:
        source = match.group(1)
        command = command[:match.start()]

    topic, asked = re.subn(
        r"^(?:tell me about|tell me|search for|search|look up|who is|who was|"
        r"what is|what was|what are|play) ", "", command)

    if not (asked or source):
        speak("Sorry, I don't know that command.")
    elif source == "youtube" or (source is None and command.startswith("play ")):
        youtube_search(topic)
    else:
        wikipedia_lookup(topic)
    return True


# ---------------------------------------------------------------- listening

def show(message):
    """Print and log what the microphone side is doing."""
    logging.info(message)
    if sys.stdout:
        print(message)


def beep():
    """Signals that it is your turn to speak."""
    if sys.platform == "win32":
        import winsound
        winsound.Beep(1000, 200)

def listen(recognizer, timeout=5, report=False, keep_case=False, limit=10):
    """Return what was said, in lower case, or '' if nothing was understood.

    With report=True, also say why nothing came through.
    """
    import speech_recognition as sr
    try:
        with sr.Microphone() as source:
            if report:
                emit("state", "listening")
                show("Listening for your command...")
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=limit)
        heard = recognizer.recognize_google(audio, language=LANGUAGE)
        if not keep_case:
            heard = heard.lower()
        show(f"Heard: {heard}")
        if report or WAKE.search(heard.lower()):    # only what is meant for Jarvis
            emit("you", heard)
        if report:
            emit("state", "thinking")
        return heard
    except sr.WaitTimeoutError:
        if report:
            show("No sound above the mic threshold.")
    except sr.UnknownValueError:
        if report:
            show("I heard sound but could not make out any words.")
    except sr.RequestError:
        show("Speech service unreachable. Check your internet.")
        time.sleep(5)
    except OSError:
        show("Microphone not available.")
        time.sleep(5)
    if report:
        emit("state", "idle")
    return ""


def ask_for_command(recognizer):
    """After a bare "jarvis": prompt, beep, and listen. Tries twice."""
    for prompt in ("Yes?", "Sorry, say that again."):
        speak(prompt)
        beep()                          # finishes before the mic opens
        command = WAKE.sub("", listen(recognizer, timeout=7, report=True)).strip()
        if command:
            return command
    speak("I could not hear you.")
    return ""


def voice_loop():
    import speech_recognition as sr
    global _recognizer
    recognizer = _recognizer = sr.Recognizer()
    recognizer.pause_threshold = 0.8
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=1)
    except OSError:
        speak("I cannot find a microphone.")
    # Keep the sensitivity fixed, so it cannot drift upward and ignore you.
    recognizer.dynamic_energy_threshold = False
    recognizer.energy_threshold = max(150, min(recognizer.energy_threshold, 600))
    show(f"Mic threshold: {recognizer.energy_threshold:.0f}")

    speak("Jarvis is ready.")
    while True:
        try:
            heard = listen(recognizer)
            wake = WAKE.search(heard)
            if not wake:
                continue                       # ignore everything else
            command = heard[wake.end():].strip()   # "jarvis open cmd"
            emit("state", "thinking")
            if not command:                        # just "jarvis"
                command = ask_for_command(recognizer)
            if command and not handle(command):
                break
            emit("state", "idle")
        except Exception:                      # never die in the background
            logging.exception("Unexpected error")
            time.sleep(2)


def text_loop():
    print("Type commands, for example: tell me about the cold war, youtube")
    while True:
        try:
            line = input("You: ")
        except (EOFError, KeyboardInterrupt):
            break
        command = WAKE.sub("", line.lower()).strip(" ,")
        if command and not handle(command):
            break


# ---------------------------------------------------------------- startup

SHORTCUT_PLACES = ("Startup", "Desktop", "Programs")   # Programs = Start menu


def shortcut_paths():
    import win32com.client
    shell = win32com.client.Dispatch("WScript.Shell")
    paths = {place: Path(shell.SpecialFolders(place)) / "Jarvis.lnk"
             for place in SHORTCUT_PLACES}
    return shell, paths


def remove_old_launcher():
    """Earlier versions used jarvis.cmd in the Startup folder."""
    _, paths = shortcut_paths()
    paths["Startup"].with_name("jarvis.cmd").unlink(missing_ok=True)


def install():
    pythonw = Path(sys.executable).with_name("pythonw.exe")   # no black window
    script = Path(__file__).resolve()
    remove_old_launcher()
    shell, paths = shortcut_paths()
    for path in paths.values():
        link = shell.CreateShortcut(str(path))
        link.TargetPath = str(pythonw)
        link.Arguments = f'"{script}"'
        if path == paths["Startup"]:
            link.Arguments += " --minimized"     # quiet start at login
        link.WorkingDirectory = str(script.parent)
        link.Description = "Jarvis voice assistant"
        link.Save()
    print("Installed. Jarvis will start with Windows.")


def uninstall():
    remove_old_launcher()
    for path in shortcut_paths()[1].values():
        path.unlink(missing_ok=True)
    print("Removed Jarvis from startup, desktop and Start menu.")


def main():
    if "--install" in sys.argv:
        install()
        return
    if "--uninstall" in sys.argv:
        uninstall()
        return

    logging.basicConfig(filename=LOG_FILE, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s",
                        encoding="utf-8")

    if TEXT_MODE:
        text_loop()
        return

    server = claim_single_instance()
    if server is None:                      # already running: show its window
        return

    import jarvis_ui
    threading.Thread(target=answer_other_copies, args=(server,), daemon=True).start()
    jarvis_ui.run(background_voice, EVENTS, minimised="--minimized" in sys.argv)


def claim_single_instance():
    """Return a listening socket, or None after waking the running copy."""
    server = socket.socket()
    try:
        server.bind(("127.0.0.1", PORT))
        server.listen()
        return server
    except OSError:
        server.close()
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=2).close()
        except OSError:
            logging.exception("Port %s is in use by something else", PORT)
        return None


def answer_other_copies(server):
    while True:
        server.accept()[0].close()
        emit("show")


def background_voice():
    try:
        if sys.platform == "win32":
            import pythoncom
            pythoncom.CoInitialize()        # needed to use speech in a thread
        voice_loop()
        emit("quit")
    except Exception as error:
        logging.exception("Voice system stopped")
        emit("jarvis", f"The voice system stopped: {error}")


if __name__ == "__main__":
    main()
