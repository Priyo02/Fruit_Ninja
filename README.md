# Fruit Frenzy Saga

**Fruit Frenzy Saga** is a computer vision–powered arcade slicing game built in Python.  
Inspired by classic fruit-slicing mechanics, the game allows players to control the blade using either traditional mouse input or real-time hand gestures captured through a webcam.

The project combines game development principles with computer vision to create an interactive, gesture-controlled gameplay experience.

---

## Overview

Slice flying fruits, avoid bombs, and survive increasingly fast waves of objects.  
Players can switch between input modes and game styles, making the experience accessible while showcasing real-time hand tracking and motion interaction.

---

## Features

### Game Modes
- **Classic Mode**  
  Start with three lives. Missing fruits or hitting bombs reduces lives.

- **Survival Mode**  
  One mistake immediately ends the game.

### Input Methods
- **Mouse Control**  
  Hold the left mouse button and move to slice objects.

- **Webcam Hand Tracking**  
  Control the blade using hand movement detected via computer vision.

### Gameplay Effects
- Real-time blade trail rendering
- Fruit slicing animations and particle splashes
- Bomb explosions with screen shake feedback
- Background music and sound effects

---

## Tech Stack

- **Python**
- **pyglet** — window management, rendering, animation, and audio
- **OpenCV** — webcam capture and frame processing
- **MediaPipe Tasks** — real-time hand landmark detection
- **NumPy** — numerical operations and motion calculations

---

## Project Structure

Fruit Frenzy Saga
│

├── main.py # Game loop and scene management

├── ui_manager.py # Menu system and UI navigation

├── input_manager.py # Mouse and hand input handling

├── sensors.py # Webcam stream and hand tracker

├── game_engine.py # Game rules, scoring, and modes

├── game_objects.py # Fruits, bombs, blade, and VFX

├── physics.py # Collision detection logic

├── audio_manager.py # Music and sound effects

├── convert_audio.py # Audio conversion utility

└── assets/ # Images, models, and audio files

---

## Requirements

- Python 3.14 or later
- Webcam (required only for hand-tracking mode)

---

## Install dependencies:

bash: pip install pyglet opencv-python mediapipe numpy

---

## Installation

Clone the repository:

git clone https://github.com/your-username/fruit-frenzy-saga.git
cd fruit-frenzy-saga

---

## Running the Game

From the project root directory:

python main.py

---

## Gameplay Flow
│

├──Launch the game

├──Select a game mode

├──Choose input type (Mouse or Camera)

├──Slice fruits and avoid bombs

---

## Controls
Mouse Mode: Hold Left Click and move to slice objects

Camera Mode: Move your hand in front of the webcam to control the blade

General: ESC — Pause / Resume game
