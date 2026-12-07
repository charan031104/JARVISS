# JARVIS — Voice-Controlled Windows Desktop Assistant

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D4)
![GUI](https://img.shields.io/badge/GUI-Tkinter-008080)
![Focus](https://img.shields.io/badge/Focus-Voice%20Automation-6C47FF)

JARVIS is a Python-based voice-controlled desktop assistant designed to automate everyday Windows tasks through natural-language commands. It combines speech recognition, neural text-to-speech, Windows application management, external information retrieval and interactive email drafting in an animated desktop interface.

The project explores practical productivity automation, operating system integration, concurrent programming and event-driven application design.

## Interface Preview

The screenshot below shows the animated JARVIS desktop interface, including its circular visualizer, status prompt and conversation log.

![JARVIS Interface](assets/jarvis-ui.png)

## Features

- **Wake-word activation:** Responds to "Jarvis" and supported pronunciation variants. Supports both complete commands and follow-up voice prompts.
- **Application management:** Opens and closes Windows applications, discovers installed apps and uses fuzzy matching to resolve spoken application names.
- **Information retrieval:** Retrieves Wikipedia summaries through its API, reads summaries aloud and opens the relevant page. Supports YouTube searches and website launching.
- **Email drafting:** Collects recipient, subject and message through voice prompts, then opens a draft in Gmail or the default mail application for user review and manual sending.
- **Speech synthesis:** Uses Microsoft Edge neural text-to-speech with a Windows speech fallback.
- **Interactive desktop interface:** Animated Tkinter dashboard with conversation history and idle, listening, working and speaking states.
- **Background operation:** Minimizes without stopping the voice listener; optionally starts automatically at Windows login.
- **Single-instance control:** Uses a local TCP socket to prevent duplicate graphical instances and restore the existing window.
- **Text mode:** Supports keyboard commands for testing without a microphone.
- **Installation and diagnostics:** Includes Windows batch scripts, ambient-noise calibration, exception handling and local logging.

## Architecture

```mermaid
flowchart TD
    A[Microphone] --> B[Google Speech Recognition]
    B --> C[Wake-word Detection]
    T[Text Mode] --> D[Command Parser]
    C --> D
    D --> E[Windows Application Management]
    D --> F[Wikipedia and YouTube]
    D --> G[Interactive Email Drafting]
    D --> H[Speech Response]
    E --> H
    F --> H
    G --> H
    H --> I[Edge TTS / Windows Speech]
    D --> J[Thread-safe Event Queue]
    H --> J
    J --> K[Tkinter Desktop Interface]
```

The voice-processing loop runs in a background thread, while the Tkinter interface runs on the main thread. A thread-safe queue communicates application events and assistant responses to the GUI. Command execution uses regular expressions and application-name matching rather than an LLM.

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python | Application logic and automation |
| SpeechRecognition | Speech-to-text using Google speech recognition |
| PyAudio | Microphone input |
| Edge TTS | Neural text-to-speech |
| pywin32 | Windows COM, window management and shortcuts |
| psutil | Process identification |
| Requests | Wikipedia API integration |
| Tkinter | Animated desktop interface |
| Threading and Queue | Background execution and event communication |
| Socket | Local single-instance coordination |
| PowerShell and Batch | Windows installation and process management |

## Getting Started

### Prerequisites

- Windows PC
- Python 3.10 or newer recommended, with Python added to PATH
- Git, if cloning the repository
- Working microphone and speakers for voice mode
- Internet connection for Google speech recognition, Edge TTS and online services

### 1. Clone the repository

```bash
git clone https://github.com/charan031104/JARVISS.git
cd JARVISS
```

### 2. Install and run

**Option A — Automatic Windows setup**

Run `install_jarvis.bat` from File Explorer or Command Prompt.

The installer stops existing JARVIS Python processes, installs dependencies, creates Desktop and Start menu shortcuts, enables startup at login and launches the assistant.

**Option B — Manual setup**

To run without enabling automatic startup:

```bash
python -m pip install -r requirements.txt
python jarvis.py
```

Wait until the assistant says "Jarvis is ready", then speak a command.

To launch without a console window, run `jarvis.bat`.

## Example Commands

| Voice command | Action |
| --- | --- |
| Jarvis, open calculator | Launches Calculator |
| Jarvis, open VS Code | Finds and launches Visual Studio Code if installed |
| Jarvis, close notepad | Requests closure of matching Notepad windows |
| Jarvis, open GitHub | Opens GitHub in the browser |
| Jarvis, tell me about machine learning | Retrieves and reads a Wikipedia summary |
| Jarvis, search Python tutorials on YouTube | Opens YouTube search results |
| Jarvis, write an email | Prompts for recipient, subject and message |
| Jarvis | Prompts for the next command |
| Jarvis, goodbye | Exits the assistant |

Email drafts are opened for review; JARVIS does not automatically send them.

### Text mode

```bash
python jarvis.py --text
```

Enter commands such as `open calculator` or `tell me about Python`. The wake word is optional in text mode.

## Configuration

Customize the following settings in `jarvis.py`:

| Setting | Purpose |
| --- | --- |
| `LANGUAGE` | Speech recognition locale; defaults to `en-IN` |
| `VOICE` | Edge TTS voice; defaults to `en-GB-RyanNeural` |
| `APPS` and `SITES` | Custom application and website shortcuts |
| `ALIASES` | Alternative spoken names for applications |
| `CONTACTS` | Optional recipient aliases; keep real personal addresses out of public commits |
| `EMAIL_WITH` | Gmail or the system default email application |

To list available neural voices:

```bash
edge-tts --list-voices
```

## Startup and Uninstallation

Enable Windows startup and create shortcuts manually:

```bash
python jarvis.py --install
```

To stop the assistant and remove its startup entry and shortcuts, run `uninstall_jarvis.bat`. This does not remove the source files or installed Python packages.

Alternatively, remove only the startup entry and shortcuts:

```bash
python jarvis.py --uninstall
```

## Repository Structure

```text
JARVIS/
├── assets/
│   └── jarvis-ui.png       # Interface preview used in README
├── jarvis.py               # Voice processing, commands and Windows automation
├── jarvis_ui.py            # Tkinter GUI, animations and event handling
├── install_jarvis.bat      # Dependency installation and shortcut setup
├── uninstall_jarvis.bat    # Stops JARVIS and removes shortcuts
├── jarvis.bat              # Console-free Windows launcher
├── requirements.txt       # Python dependencies
├── .gitignore              # Excludes environments, credentials and logs
└── README.md               # Project documentation
```

## Troubleshooting

| Issue | Suggested action |
| --- | --- |
| Microphone not detected | Check Windows microphone permissions and default input device. |
| Commands are not recognized | Speak clearly and adjust the `LANGUAGE` setting if needed. |
| Speech service unavailable | Check internet connectivity. |
| Application not found | Confirm it is installed or add a shortcut to `APPS` or `ALIASES`. |
| Setup fails | Verify Python is available on PATH and inspect the installer output. |

Runtime errors and diagnostic messages are written to `jarvis.log` locally.

## Current Limitations and Privacy

- Designed for Windows; macOS and Linux are not currently supported.
- Command interpretation is rule-based and supports a defined set of actions.
- Speech recognition sends microphone audio to Google's online recognition service, including during wake-word detection. Edge TTS also uses an online service.
- Background listening remains active when the window is minimized. Say "Jarvis, goodbye" to stop it.
- The animated waveform represents application states rather than measured microphone amplitude.
- Avoid speaking confidential information while using online speech recognition and keep personal contact details out of the public source code.

## Future Enhancements

- Offline speech recognition and local wake-word detection.
- Optional LLM-based intent classification for more flexible commands.
- Modular command plugins and configurable automation workflows.
- Automated tests and a standalone Windows executable.

These are proposed enhancements, not currently implemented features.

## Author

**Kantheti Charan**  
Computer Science graduate | Python, AI applications and automation

[GitHub](https://github.com/charan031104) · [LinkedIn](https://www.linkedin.com/in/Kantheti-Charan)
