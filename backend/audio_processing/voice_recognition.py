import speech_recognition as sr

# List of valid commands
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
    """Recognizes speech and returns only valid commands"""
    recognizer = sr.Recognizer()
    while True:  # Boucle infinie jusqu'à obtenir une commande valide
        with sr.Microphone() as source:
            print("Speak now...")
            recognizer.pause_threshold = 1
            try:
                audio = recognizer.listen(source, timeout=5)
                print("Processing...")
                query = recognizer.recognize_google(audio, language="en-US").upper()
                print(f"You said: {query}")

                if query in VALID_COMMANDS:
                    return query
                else:
                    print("Invalid command. Please try again.")

            except sr.UnknownValueError:
                print("I didn't understand, please repeat.")
            except sr.RequestError:
                print("Connection error. Please check your internet.")
                return None

# Run the speech recognition function
command = take_command()
if command:
    print(f"Recognized Command: {command}")
