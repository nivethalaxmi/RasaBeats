"""
Rasa Beats - Touch-free, emotion-based music player
Webcam -> face emotion (DeepFace) -> auto music (pygame) -> mood log (CSV)
Camera window shows: face box, emotion label, number of faces, emotion report.
Press 'q' in the camera window only to quit.
"""

import csv
import os
import random
import time
from collections import Counter, deque
from datetime import datetime

import cv2
import pygame
from deepface import DeepFace

# ---------------- SETTINGS (easy to change) ----------------
MUSIC_DIR = "music"          # music/happy, music/sad, music/calm ...
LOG_FILE = "mood_log.csv"    # use this file in Power BI
CHECK_EVERY = 1              # seconds between emotion checks
SMOOTHING = 3                # look at the last 3 results; 2 must agree to change the mood
DEBUG = True                 # print every emotion check in the terminal

# DeepFace gives 7 emotions -> we map them to 4 moods
EMOTION_TO_MOOD = {
    "happy": "happy",
    "surprise": "happy",
    "neutral": "neutral",
    "sad": "sad",
    "fear": "sad",
    "angry": "angry",
    "disgust": "angry",
}

# Mood Lift Journey: which music folders to play, in order
JOURNEY = {
    "happy": ["happy"],
    "neutral": ["neutral"],
    "sad": ["calm", "motivational", "happy"],
    "angry": ["calm", "neutral", "motivational"],
}

# Order of the emotion report shown on screen
REPORT_ORDER = ["angry", "disgust", "fear", "happy", "sad", "surprise", "neutral"]

# Colors are in BGR (OpenCV style)
GREEN = (0, 255, 0)
WHITE = (255, 255, 255)
YELLOW = (0, 255, 255)
BLACK = (0, 0, 0)
FONT = cv2.FONT_HERSHEY_SIMPLEX
# -----------------------------------------------------------


def get_songs(folder):
    path = os.path.join(MUSIC_DIR, folder)
    if not os.path.isdir(path):
        return []
    return [os.path.join(path, f) for f in os.listdir(path)
            if f.lower().endswith((".mp3", ".wav", ".ogg"))]


def play_random_song(folder, last_song=""):
    songs = get_songs(folder)
    if not songs:
        print(f"[!] No songs in music/{folder}")
        return None
    # do not repeat the song that just played (if there is another choice)
    choices = [s for s in songs if os.path.basename(s) != last_song] or songs
    song = random.choice(choices)
    pygame.mixer.music.load(song)
    pygame.mixer.music.play()
    print(f"[Playing] {folder}: {os.path.basename(song)}")
    return os.path.basename(song)


def analyze_faces(frame):
    """Returns a list of faces. Each face has region, emotion scores and
    dominant_emotion. Returns an empty list if no face is found."""
    try:
        results = DeepFace.analyze(frame, actions=["emotion"],
                                   enforce_detection=True, silent=True)
    except Exception:
        return []  # no face found
    if isinstance(results, dict):
        results = [results]
    # ignore weak detections if this DeepFace version gives a confidence
    return [r for r in results if r.get("face_confidence", 1) > 0.5]


def largest_face_index(faces):
    """Index of the biggest face (the person sitting closest to the camera)."""
    return max(range(len(faces)),
               key=lambda i: faces[i]["region"]["w"] * faces[i]["region"]["h"])


def main_emotion(faces):
    """The raw emotion of the biggest face, or None if no face."""
    if not faces:
        return None
    return faces[largest_face_index(faces)]["dominant_emotion"]


def mood_from_faces(faces):
    """Returns a mood (happy/sad/angry/neutral) from the biggest face."""
    emotion = main_emotion(faces)
    return EMOTION_TO_MOOD.get(emotion) if emotion else None


def log_mood(mood, song):
    new_file = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["datetime", "mood", "song"])
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), mood, song])


def put_text(frame, text, pos, scale, color, thickness=1):
    """Draws text with a black outline so it is easy to read on any background."""
    cv2.putText(frame, text, pos, FONT, scale, BLACK, thickness + 2, cv2.LINE_AA)
    cv2.putText(frame, text, pos, FONT, scale, color, thickness, cv2.LINE_AA)


def draw_overlay(frame, faces, current_mood, current_folder, current_song):
    frame_h, frame_w = frame.shape[:2]

    # Top-left: number of faces
    put_text(frame, f"Number of Faces : {len(faces)}", (20, 35), 0.9, GREEN, 2)

    # Face box + emotion label for every face
    for i, face in enumerate(faces, start=1):
        r = face["region"]
        x, y, w, h = r["x"], r["y"], r["w"], r["h"]
        cv2.rectangle(frame, (x, y), (x + w, y + h), GREEN, 2)
        put_text(frame, f"Face #{i}", (x, max(y - 8, 15)), 0.5, GREEN, 1)
        label = face["dominant_emotion"].capitalize()
        label_x = min(x + w + 8, frame_w - 150)   # keep the label inside the window
        put_text(frame, label, (label_x, y + 25), 0.9, GREEN, 2)

    # Top-left: emotion report of the biggest face
    if faces:
        idx = largest_face_index(faces)
        scores = faces[idx]["emotion"]
        put_text(frame, "----------------", (20, 65), 0.5, WHITE, 1)
        put_text(frame, f"Emotional report : Face #{idx + 1}", (20, 85), 0.5, WHITE, 1)
        for n, emotion in enumerate(REPORT_ORDER):
            value = scores.get(emotion, 0) / 100      # DeepFace gives percent
            put_text(frame, f"{emotion.capitalize()} : {value:.1f}",
                     (20, 105 + n * 18), 0.5, WHITE, 1)

    # Bottom-left: what the camera sees NOW, the mood used for music, the song
    seen = main_emotion(faces)
    put_text(frame, f"Detected now: {seen.capitalize() if seen else 'no face'}",
             (20, frame_h - 80), 0.7, GREEN, 2)
    put_text(frame, f"Music mood: {current_mood or 'detecting...'}",
             (20, frame_h - 50), 0.7, WHITE, 2)
    put_text(frame, f"Playing: {current_folder} / {current_song}",
             (20, frame_h - 20), 0.6, YELLOW, 1)


def main():
    pygame.mixer.init()
    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        print("Cannot open webcam")
        return

    recent = deque(maxlen=SMOOTHING)
    current_mood = None
    stage = 0
    last_check = 0
    current_song = ""
    current_folder = ""
    faces = []          # faces found in the last emotion check

    print("Rasa Beats started. Sit in front of the camera. Press 'q' to quit.")

    while True:
        ok, frame = cam.read()
        if not ok:
            break

        now = time.time()
        if now - last_check >= CHECK_EVERY:
            last_check = now
            faces = analyze_faces(frame)
            mood = mood_from_faces(faces)
            if DEBUG:
                print(f"[Check] camera sees: {main_emotion(faces) or 'no face'} -> mood: {mood}")
            if mood:
                recent.append(mood)
                top_mood, count = Counter(recent).most_common(1)[0]

                # 2 of the last 3 checks agree and it is a new mood
                # -> start a new Mood Lift Journey
                if count >= 2 and top_mood != current_mood:
                    current_mood = top_mood
                    stage = 0
                    pygame.mixer.music.stop()
                    print(f"[Mood] {current_mood}")

        # Song finished (or nothing playing) -> play next song in journey
        if current_mood and not pygame.mixer.music.get_busy():
            steps = JOURNEY[current_mood]
            current_folder = steps[min(stage, len(steps) - 1)]
            current_song = play_random_song(current_folder, current_song) or ""
            log_mood(current_mood, current_song)
            stage += 1

        # Show boxes, labels, report and song info on screen
        draw_overlay(frame, faces, current_mood, current_folder, current_song)
        cv2.imshow("Rasa Beats", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cam.release()
    cv2.destroyAllWindows()

    pygame.mixer.quit()


if __name__ == "__main__":
    main()
    
