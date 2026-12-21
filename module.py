"""
Image Recognition & Feature Similarity Module
- Uses PyTorch with a pre-trained CNN (ResNet18 / MobileNetV2).
- Pre-processes uploaded images using PIL (resize, normalize, tensor).
- Maps predicted labels to clothing categories and supports optional
  feature-vector cosine similarity matching as described in the report.
"""

import numpy as np
from PIL import Image
import torch
import torch.nn as nn
from torchvision import models, transforms

CLOTHING_CLASSES = [
    "shirt",
    "t-shirt",
    "polo shirt",
    "pants",
    "jeans",
    "shorts",
    "dress",
    "jacket",
    "shoes",
]

COMPLEMENTARY_ITEMS = {
    "shirt": ["pants", "jeans", "shoes"],
    "t-shirt": ["jeans", "shorts", "pants", "shoes"],
    "polo shirt": ["pants", "jeans", "shoes"],
    "slim fit polo shirt": ["pants", "shoes"],
    "pants": ["shirt", "t-shirt", "polo shirt", "shoes"],
    "jeans": ["shirt", "t-shirt", "jacket", "shoes"],
    "shorts": ["t-shirt", "polo shirt", "shoes"],
    "dress": ["jacket", "shoes"],
    "jacket": ["shirt", "t-shirt", "jeans", "pants", "shoes"],
    "shoes": ["shirt", "pants", "jeans"],
}

KEYWORD_MAP = {
    "jersey": "slim fit polo shirt",
    "t-shirt": "t-shirt",
    "polo": "slim fit polo shirt",
    "suit": "shirt",
    "shirt": "shirt",
    "jean": "jeans",
    "trouser": "pants",
    "sweatpants": "pants",
    "short": "shorts",
    "dress": "dress",
    "gown": "dress",
    "jacket": "jacket",
    "coat": "jacket",
    "cardigan": "jacket",
    "shoe": "shoes",
    "sneaker": "shoes",
    "sandal": "shoes",
    "boot": "shoes",
    "loafer": "shoes",
}


class FashionRecognizer:
    def __init__(self, weights_path=None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225],
            ),
        ])

        weights = models.ResNet18_Weights.DEFAULT
        self.categories = weights.meta["categories"]
        self.model = models.resnet18(weights=weights)
        self.custom_head = False

        if weights_path:
            in_features = self.model.fc.in_features
            self.model.fc = nn.Linear(in_features, len(CLOTHING_CLASSES))
            state = torch.load(weights_path, map_location=self.device)
            self.model.load_state_dict(state)
            self.custom_head = True

        self.model.to(self.device)
        self.model.eval()

        self.feature_extractor = nn.Sequential(*list(self.model.children())[:-1])
        self.feature_extractor.eval()

    def _preprocess(self, image_path):
        image = Image.open(image_path).convert("RGB")
        return self.transform(image).unsqueeze(0).to(self.device)

    def predict(self, image_path):
        tensor = self._preprocess(image_path)
        with torch.no_grad():
            outputs = self.model(tensor)
            _, idx = torch.max(outputs, 1)
            idx = idx.item()

        if self.custom_head:
            return CLOTHING_CLASSES[idx]

        raw_label = self.categories[idx].lower()
        for keyword, mapped in KEYWORD_MAP.items():
            if keyword in raw_label:
                return mapped
        return raw_label

    def extract_features(self, image_path):
        tensor = self._preprocess(image_path)
        with torch.no_grad():
            feat = self.feature_extractor(tensor).squeeze().cpu().numpy()
        norm = np.linalg.norm(feat)
        return feat / norm if norm > 0 else feat


def cosine_similarity(vec_a, vec_b):
    denom = np.linalg.norm(vec_a) * np.linalg.norm(vec_b)
    if denom == 0:
        return 0.0
    return float(np.dot(vec_a, vec_b) / denom)


def get_complementary_types(predicted_label):
    label = (predicted_label or "").lower().strip()
    if label in COMPLEMENTARY_ITEMS:
        return COMPLEMENTARY_ITEMS[label]
    for key, values in COMPLEMENTARY_ITEMS.items():
        if key in label:
            return values
    return ["pants", "shoes"]
