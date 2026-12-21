# real-time-fashion-stylist


An AI-powered web application that helps users manage their personal wardrobe and receive real-time outfit recommendations based on uploaded clothing images, weather/season, and occasion.

## Modules
1. *User Authentication Module:* Signup/Login with hashed passwords (werkzeug.security), parameterized MySQL queries, and Flask session (user_id, gender).
2. *Wardrobe Management Module:* Upload clothing images (request.files, secure_filename, user-specific folders via os.makedirs) with season and occasion tags stored in MySQL.
3. *Image Recognition Module:* PyTorch pre-trained CNN (ResNet18) with PIL preprocessing (resize, normalize, tensor) to classify clothing items and save predicted labels.
4. *Filtering & Browsing Module:* Dropdown filters by season (Summer, Winter, Spring, Autumn) and occasion (Casual, Formal, Party, Sports) translated into SQL WHERE conditions.
5. *Recommendation Module:* Predicts uploaded item type, maps complementary item types (e.g., shirt → ['pants', 'shoes']), and queries the user's wardrobe by type, season, and occasion.


## Overview
A real-time virtual mouse controller that uses a standard webcam, *OpenCV, **MediaPipe* (single-shot palm detection + 21 3D hand landmarks), and *PyAutoGUI* to replace physical mouse input with bare-hand gestures. Also includes a Genetic Algorithm (ga_optimizer.py) to tune gesture thresholds and cursor smoothing.

## Supported Gestures (Table 6.1)
| # | Function | Gesture |
|---|----------|---------|
| 1 | Left Click | Right hand: index & middle up, index touches thumb |
| 2 | Cursor Moving | Right hand: midpoint of index & middle fingertips |
| 3 | Right Click | Right hand: index & middle up, middle touches thumb |
| 4 | Double Click | Right hand: index & middle fingers touch each other |
| 5 | Stop Cursor | Right hand: open palm facing camera (all 5 fingers visible) |
| 6 | Brightness Control | Right hand: thumb-index pinch, move left/right |
| 7 | Volume Control | Right hand: thumb-index pinch, move up/down |
| 8 | Drag and Drop | Right hand: fold all fingers together (fist), move & release |
| 9 | Scrolling | Left hand: thumb-index pinch, move up/down/left/right |
