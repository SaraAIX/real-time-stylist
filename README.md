# real-time-fashion-stylist


An AI-powered web application that helps users manage their personal wardrobe and receive real-time outfit recommendations based on uploaded clothing images, weather/season, and occasion.

## Modules
1. *User Authentication Module:* Signup/Login with hashed passwords (werkzeug.security), parameterized MySQL queries, and Flask session (user_id, gender).
2. *Wardrobe Management Module:* Upload clothing images (request.files, secure_filename, user-specific folders via os.makedirs) with season and occasion tags stored in MySQL.
3. *Image Recognition Module:* PyTorch pre-trained CNN (ResNet18) with PIL preprocessing (resize, normalize, tensor) to classify clothing items and save predicted labels.
4. *Filtering & Browsing Module:* Dropdown filters by season (Summer, Winter, Spring, Autumn) and occasion (Casual, Formal, Party, Sports) translated into SQL WHERE conditions.
5. *Recommendation Module:* Predicts uploaded item type, maps complementary item types (e.g., shirt → ['pants', 'shoes']), and queries the user's wardrobe by type, season, and occasion.


