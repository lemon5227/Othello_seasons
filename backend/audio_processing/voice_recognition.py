import speech_recognition as sr

VALID_COMMANDS = [
    "A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8",
    "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8",
    "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8",
    "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8",
    "E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8",
    "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8",
    "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8",
    "H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8"
]

def take_command():
    """Single attempt speech recognition with English responses"""
    recognizer = sr.Recognizer()
    result = {
        "success": False,
        "command": None,
        "error": None
    }

    try:
        with sr.Microphone() as source:
            print("[Voice] Listening (5s timeout)...")
            audio = recognizer.listen(source, timeout=5)
            
        query = recognizer.recognize_google(audio, language="en-US").upper()
        print(f"[Voice] Raw recognition: {query}")

        if query in VALID_COMMANDS:
            result["success"] = True
            result["command"] = query
            print(f"[Voice] Valid command: {query}")
        else:
            result["error"] = f"Invalid command: {query}"
            print(f"[Voice] {result['error']}")

    except sr.WaitTimeoutError:
        result["error"] = "No speech detected"
        print("[Voice] Timeout: No speech input")
    except sr.UnknownValueError:
        result["error"] = "Unrecognized speech"
        print("[Voice] Error: Audio not understood")
    except sr.RequestError as e:
        result["error"] = f"API error: {str(e)}"
        print(f"[Voice] Service failure: {str(e)}")
    except Exception as e:
        result["error"] = f"System error: {str(e)}"
        print(f"[Voice] Critical error: {str(e)}")

    return result