# 🎵 Rasa Beats – Emotion Based Touch-Free Music Player

An AI project that looks at your face through the webcam, detects your **emotion**, and plays matching music automatically.
No keyboard. No mouse. Built for a hackathon.

## ✨ How It Works
1. The webcam captures your face.
2. **DeepFace** detects your emotion (happy, sad, angry, neutral...).
3. The app picks a song from the matching emotion folder.
4. **pygame** plays the music.

## 🛠️ Tools Used
Python • OpenCV • DeepFace • pygame • VS Code

## 📁 Project Structure
```
RasaBeats/
├── README.md
├── main.py              # main program (your file name may differ)
├── requirements.txt
└── songs/               # add your own songs here
    ├── happy/
    ├── sad/
    ├── angry/
    └── neutral/
```

## ▶️ How to Run
1. Open the folder in **VS Code**.
2. Install the packages:
   ```
   pip install opencv-python deepface pygame
   ```
3. Add some `.mp3` songs to each emotion folder inside `songs/`.
4. Run:
   ```
   python main.py
   ```
5. Look at the camera. Press `q` to quit.

## 🚀 Future Ideas
- Add more emotions and playlists
- Connect to Spotify
- Build a simple app screen

## 👩‍💻 Author
**Nivetha** – BCA Graduate | Aspiring AI / Data Developer
