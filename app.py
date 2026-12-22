import os
import random
import atexit
from flask import Flask, request, render_template, redirect, url_for, session, send_from_directory
import mysql.connector
from PIL import Image
import clip
import torch

device = "cuda" if torch.cuda.is_available() else "cpu"
model, preprocess = clip.load("ViT-B/32", device=device)

app = Flask(__name__)
app.secret_key = 'YOUR_VERY_LONG_RANDOM_SECRET_KEY_HERE'  # !!! CHANGE THIS !!!

# --- Database Connection ---
try:
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",  # Replace with your actual password if different
        database="wardrobe"
    )
    mc = db.cursor(dictionary=True)
    print("Database connection successful.")
except mysql.connector.Error as err:
    print(f"Database connection failed: {err}")
    exit()

# Load clothing labels for CLIP classification
clothing_labels = [
    # Tops - Highly Granular
    "crew neck t-shirt", "v-neck t-shirt", "scoop neck t-shirt", "henley shirt", "raglan sleeve t-shirt",
    "classic polo shirt", "slim fit polo shirt", "long sleeve polo shirt",
    "button-down shirt", "oxford shirt", "poplin shirt", "flannel shirt", "chambray shirt",
    "dress shirt", "tuxedo shirt", "blouse", "peasant blouse", "silk blouse", "chiffon blouse",
    "tank top", "racerback tank top", "halter top", "sleeveless top", "crop top", "tube top",
    "sweater", "pullover sweater", "crew neck sweater", "v-neck sweater", "turtleneck sweater",
    "cable knit sweater", "cashmere sweater", "merino wool sweater", "cardigan", "shawl cardigan",
    "hoodie", "zip-up hoodie", "sweatshirt", "crew neck sweatshirt", "raglan sleeve sweatshirt",
    "jacket", "denim jacket", "trucker jacket", "leather jacket", "bomber jacket", "varsity jacket",
    "motorcycle jacket", "puffer jacket", "quilted jacket", "anorak",
    "coat", "trench coat", "overcoat", "peacoat", "duffle coat", "parka", "winter coat",
    "vest", "sweater vest", "puffer vest", "suit vest", "tunic", "peplum top", "wrap top",

    # Bottoms - Highly Granular
    "jeans", "skinny jeans", "slim fit jeans", "straight leg jeans", "bootcut jeans", "flared jeans",
    "wide leg jeans", "boyfriend jeans", "distressed jeans", "raw denim jeans",
    "denim shorts", "cut-off shorts", "bermuda shorts", "chino shorts", "cargo shorts", "sweat shorts",
    "dress pants", "slim fit dress pants", "straight leg dress pants", "pleated dress pants",
    "trousers", "slim fit trousers", "wide leg trousers", "cropped trousers",
    "khakis", "slim fit khakis", "straight leg khakis",
    "cargo pants", "slim fit cargo pants", "relaxed fit cargo pants",
    "joggers", "slim fit joggers", "relaxed fit joggers", "tech fleece joggers",
    "sweatpants", "classic sweatpants", "slim fit sweatpants",
    "leggings", "active leggings", "casual leggings", "cropped leggings",
    "skirt", "pencil skirt", "a-line skirt", "pleated skirt", "circle skirt", "maxi skirt",
    "midi skirt", "mini skirt", "denim skirt", "leather skirt", "tulle skirt",
    "shorts", "high-waisted shorts", "low-rise shorts", "tailored shorts", "bike shorts",
    "culottes", "palazzo pants",

    # Dresses - Highly Granular
    "casual dress", "t-shirt dress", "tank dress", "sundress", "maxi dress", "midi dress", "mini dress",
    "cocktail dress", "little black dress", "formal dress", "evening gown", "prom dress",
    "wedding dress", "bridesmaid dress", "mother of the bride dress",
    "sweater dress", "wrap dress", "sheath dress", "fit and flare dress", "slip dress", "shirt dress",
    "jumpsuit", "romper",

    # Outerwear - Highly Granular
    "light jacket", "windbreaker", "raincoat", "anorak", "fleece jacket", "softshell jacket",
    "puffer jacket", "down jacket", "quilted jacket", "parka", "winter coat", "trench coat",
    "overcoat", "peacoat", "duffle coat", "cape", "poncho", "shawl", "stole",
    "blazer", "single-breasted blazer", "double-breasted blazer", "cropped blazer", "velvet blazer",

    # Traditional Wear - More Specific
    "kurta (men)", "nehru kurta (men)", "pathani suit (men)", "sherwani (men)", "bandhgala (men)",
    "dhoti (men)", "mundu (men)", "lungi (men)",
    "saree (women)", "kanjeevaram saree (women)", "banarasi saree (women)", "chiffon saree (women)",
    "lehenga (women)", "choli (women)", "dupatta (women)", "anarkali suit (women)",
    "salwar kameez (women)", "patiala salwar (women)", "churidar (women)", "sharara (women)", "gharara (women)",

    # Activewear - Highly Granular
    "tank top (activewear)", "racerback tank top (activewear)",
    "leggings (activewear)",
    "compression leggings (activewear)", "yoga pants", "capri pants (activewear)",
    "shorts (activewear)", "running shorts (activewear)", "bike shorts (activewear)",
    "track pants", "sweatshirt (activewear)", "zip-up jacket (activewear)", "performance tee (activewear)",

    # Sleepwear - More Specific
    "pajamas", "cotton pajamas", "silk pajamas", "flannel pajamas", "nightgown", "slip nightgown",
    "robe", "bathrobe", "silk robe", "fleece robe",

    # Underwear - More Specific
    "t-shirt (underwear)", "briefs (men)", "boxer briefs (men)", "boxers (men)", "trunks (men)",
    "socks", "ankle socks", "crew socks", "knee-high socks", "dress socks", "athletic socks",
    "tights", "sheer tights", "opaque tights", "leggings (underwear)",

    # Accessories (Can be classified if prominent)
    "scarf", "square scarf", "oblong scarf", "infinity scarf",
    "hat", "fedora", "trilby", "panama hat", "baseball cap", "snapback cap", "beanie", "knit hat",
    "sun hat", "bucket hat", "visor",
    "belt", "leather belt", "fabric belt", "skinny belt", "wide belt",
    "tie", "necktie", "bow tie", "skinny tie",
    "gloves", "mittens",
    "handbag", "tote bag", "shoulder bag", "crossbody bag", "clutch", "wristlet",
    "backpack", "duffel bag",
    "sunglasses", "eyeglasses"
]

ui_list = ['shirt', 't-shirt', 'sweater', 'pants', 'dress', 'jacket', 'hoodie', 'coat', 'jeans', 'shorts', 'shoes', 'top', 'skirt']

# Outfit recommendation database
recommendations = {
    "men": {
        "crew neck t-shirt": ["Jeans, Chinos, or Shorts", "Sneakers, Loafers, or Casual Boots"],
        "v-neck t-shirt": ["Jeans or Chinos", "Sneakers or Boat Shoes"],
        "scoop neck t-shirt": ["Jeans or Casual Trousers", "Sneakers or Sandals"],
        "henley shirt": ["Jeans, Chinos, or Cargo Pants", "Casual Boots or Sneakers"],
        "raglan sleeve t-shirt": ["Jeans or Joggers", "Sneakers"],
        "classic polo shirt": ["Chinos, Shorts, or Jeans", "Loafers, Boat Shoes, or Sneakers"],
        "slim fit polo shirt": ["Chinos or Dress Pants", "Loafers or Dress Shoes"],
        "long sleeve polo shirt": ["Chinos or Jeans", "Casual Boots or Sneakers"],
        "button-down shirt": ["Chinos or Dress Pants", "Loafers or Dress Shoes"],
        "oxford shirt": ["Pants or Chinos", "Oxford Shoes or Loafers"],
        "poplin shirt": ["Pants or Chinos", "Loafers or Dress Shoes"],
        "flannel shirt": ["Jeans or Cargo Pants", "Boots or Sneakers"],
        "chambray shirt": ["Jeans or Chinos", "Casual Boots or Sneakers"],
        "dress shirt": ["Pants or Suit Pants", "Oxford Shoes or Loafers"],
        "tuxedo shirt": ["Tuxedo", "Formal Shoes"],
        "tank top": ["Shorts or Joggers", "Sandals or Slip-on Sneakers"],
        "racerback tank top": ["Shorts or Athletic Pants", "Athletic Shoes"],
        "halter top": ["Shorts or Jeans (casual)", "Sandals"],
        "sleeveless top": ["Shorts or Jeans", "Casual Shoes or Sandals"],
        "crop top": ["Jeans or Shorts", "Sneakers or Casual Shoes"],
        "tube top": ["Shorts or Casual Pants (beachwear)"],
        "sweater": ["Jeans, Chinos, or Corduroy Pants", "Casual Boots or Sneakers"],
        "pullover sweater": ["Jeans or Trousers", "Casual Shoes or Boots"],
        "crew neck sweater": ["Jeans, Chinos, or Dress Pants", "Casual or Dress Shoes"],
        "v-neck sweater": ["Jeans or Pants", "Casual or Dress Shoes", "Collared Shirt underneath (optional)"],
        "turtleneck sweater": ["Pants or Jeans", "Boots or Loafers", "Overcoat (optional)"],
        "cable knit sweater": ["Jeans or Chinos", "Casual Boots or Loafers"],
        "cashmere sweater": ["Pants or Jeans", "Loafers or Dress Shoes"],
        "merino wool sweater": ["Chinos or Dress Pants", "Casual or Dress Shoes"],
        "cardigan": ["T-Shirt or Button-Down Shirt + Jeans or Chinos", "Casual Shoes"],
        "shawl cardigan": ["Jeans or Casual Trousers", "Casual Boots or Loafers"],
        "hoodie": ["Joggers or Ripped Jeans", "High-top Sneakers"],
        "zip-up hoodie": ["Joggers or Jeans", "Sneakers"],
        "sweatshirt": ["Joggers or Jeans", "Sneakers"],
        "crew neck sweatshirt": ["Joggers or Jeans", "Sneakers"],
        "raglan sleeve sweatshirt": ["Joggers or Athletic Pants", "Athletic Shoes"],
        "jacket": ["T-Shirt or Sweater + Jeans or Chinos", "Boots or Trainers"],
        "denim jacket": ["T-Shirt or Hoodie + Jeans or Chinos", "Casual Shoes or Boots"],
        "trucker jacket": ["T-Shirt or Flannel Shirt + Jeans", "Boots or Casual Shoes"],
        "leather jacket": ["T-Shirt or Sweater + Jeans or Trousers", "Boots or Stylish Sneakers"],
        "bomber jacket": ["T-Shirt or Sweatshirt + Jeans or Chinos", "Sneakers"],
        "varsity jacket": ["T-Shirt or Hoodie + Jeans or Joggers", "Sneakers"],
        "motorcycle jacket": ["T-Shirt + Jeans or Leather Pants", "Motorcycle Boots"],
        "puffer jacket": ["Sweater or Fleece + Jeans or Snow Pants", "Boots"],
        "quilted jacket": ["Sweater or Long Sleeve Shirt + Jeans or Chinos", "Casual Boots"],
        "anorak": ["T-Shirt or Light Sweater + Casual Pants", "Hiking Boots or Sneakers"],
        "coat": ["Sweater or Turtleneck + Trousers", "Leather Boots"],
        "trench coat": ["Sweater or Shirt + Pants or Chinos", "Shoes or Boots"],
        "overcoat": ["Suit or Pants + Sweater", "Shoes"],
        "peacoat": ["Sweater or Scarf + Jeans or Trousers", "Boots or Loafers"],
        "duffle coat": ["Sweater + Jeans or Corduroy Pants", "Boots"],
        "parka": ["Sweater or Fleece + Jeans or Winter Pants", "Winter Boots"],
        "winter coat": ["Layers underneath + Winter Pants", "Winter Boots"],
        "vest": ["Shirt + Trousers", "Dress Shoes"],
        "sweater vest": ["Button-Down Shirt", "Pants or Chinos", "Loafers or Shoes"],
        "puffer vest": ["Long Sleeve Shirt or Sweater + Jeans", "Casual Boots or Sneakers"],
        "suit vest": ["Shirt", "Suit Pants"],
        "tunic": ["Leggings or Slim-fit Jeans", "Casual Boots or Loafers"],
        "wrap top": ["Jeans or Chinos", "Casual Shoes"],
        "jeans": ["T-Shirt, Shirt, or Sweater", "Sneakers, Boots, or Loafers"],
        "skinny jeans": ["Fitted Top or Sweater", "Stylish Sneakers or Boots"],
        "slim fit jeans": ["t-shirt", "shoes"],
        "straight leg jeans": ["Any Top", "Versatile Footwear"],
        "bootcut jeans": ["Casual Shirt or Sweater", "Boots"],
        "flared jeans": ["Fitted Top or Blouse", "Heels or Platforms"],
        "wide leg jeans": ["Fitted Top or Cropped Sweater", "Platforms or Wedges"],
        "boyfriend jeans": ["Relaxed T-Shirt or Sweater", "Sneakers or Loafers"],
        "distressed jeans": ["Casual T-Shirt or Hoodie", "Sneakers or Boots"],
        "raw denim jeans": ["Any Casual Top", "Durable Footwear"],
        "denim shorts": ["T-Shirt or Tank Top", "Sneakers or Sandals"],
        "cut-off shorts": ["Casual T-Shirt or Tank Top", "Sandals or Flip-flops"],
        "bermuda shorts": ["Polo Shirt or Casual Button-Down", "Boat Shoes or Loafers"],
        "chino shorts": ["Polo Shirt or Button-Down Shirt", "Loafers or Sneakers"],
        "cargo shorts": ["T-Shirt or Casual Button-Down", "Boots or Durable Sneakers"],
        "sweat shorts": ["T-Shirt or Tank Top", "Sneakers"],
        "dress pants": ["Dress Shirt or Blazer", "Dress Shoes"],
        "slim fit dress pants": ["Fitted Dress Shirt or Blazer", "Dress Shoes"],
        "straight leg dress pants": ["Versatile Dress Shirt or Blazer", "Dress Shoes"],
        "pleated dress pants": ["Formal Dress Shirt or Blazer", "Dress Shoes"],
        "trousers": ["Shirt, Sweater, or Blazer", "Loafers or Dress Shoes"],
        "slim fit trousers": ["Fitted Shirt or Sweater", "Loafers or Dress Shoes"],
        "wide leg trousers": ["Fitted Top or Blouse", "Heels or Flats"],
        "cropped trousers": ["Blouse or Sweater", "Flats or Heels"],
        "khakis": ["Polo Shirt, Button-Down, or Sweater", "Loafers or Casual Shoes"],
        "slim fit khakis": ["Fitted Polo or Button-Down", "Loafers or Casual Shoes"],
        "straight leg khakis": ["Versatile Top", "Casual Shoes or Loafers"],
        "cargo pants": ["T-Shirt or Casual Button-Down", "Boots or Durable Sneakers"],
        "slim fit cargo pants": ["Fitted T-Shirt or Casual Shirt", "Stylish Sneakers or Casual Boots"],
        "relaxed fit cargo pants": ["Comfortable T-Shirt or Hoodie", "Durable Sneakers or Boots"],
        "joggers": ["T-Shirt, Hoodie, or Sweatshirt", "Sneakers"],
        "slim fit joggers": ["Fitted T-Shirt or Hoodie", "Stylish Sneakers"],
        "relaxed fit joggers": ["Comfortable T-Shirt or Sweatshirt", "Casual Sneakers"],
        "tech fleece joggers": ["Performance Top or Hoodie", "Athletic Shoes"],
        "sweatpants": ["T-Shirt, Hoodie, or Sweatshirt", "Comfortable Sneakers"],
        "classic sweatpants": ["Relaxed T-Shirt or Sweatshirt", "Casual Sneakers"],
        "slim fit sweatpants": ["Fitted T-Shirt or Hoodie", "Stylish Sneakers"],
        "leggings": ["Long T-Shirt or Tunic", "Casual Shoes or Sneakers"],
        "kurta (men)": ["Churidar or Pajama", "Mojaris or Sandals"],
        "nehru kurta (men)": ["Churidar or Pajama", "Mojaris or Sandals", "Vest (optional)"],
        "pathani suit (men)": ["Salwar", "Mojaris"],
        "sherwani (men)": ["Churidar or Dhoti", "Traditional Juttis"],
        "bandhgala (men)": ["Jodhpuri pants or Trousers", "Mojaris or Formal Shoes"],
        "dhoti (men)": ["Kurta or Shirt", "Angavastram (shoulder cloth)"],
        "mundu (men)": ["Shirt or Kurta"],
        "lungi (men)": ["Shirt or Vest"],
        "scarf": ["Depends on the main outfit", "Adds style and warmth"],
        "hat": ["Depends on the main outfit", "Adds style and sun protection"],
        "beanie": ["Casual or Streetwear outfits", "Adds warmth"],
        "cap": ["Casual or Sporty outfits", "Adds sun protection"],
        "belt": ["Matches shoes or other leather accessories", "Essential for many bottoms"],
        "tie": ["Formal shirts", "Completes a formal look"],
        "gloves": ["Adds warmth in cold weather"],
        "mittens": ["Warmer than gloves for very cold weather"],
        "backpack": ["Carries essentials, worn on the back", "Casual or practical"],
        "duffel bag": ["Large bag for travel or sports"],
        "sunglasses": ["Protects eyes from the sun", "Adds style"],
        "eyeglasses": ["For vision correction", "Can also add style"]
    },
    "women": {
        "crew neck t-shirt": ["Jeans, Skirts, or Shorts", "Sneakers, Flats, or Sandals", "Casual Jewelry", "Sunglasses"],
        "v-neck t-shirt": ["Jeans, Skirts, or Shorts", "Flats, Sandals, or Heels", "Necklace", "Sunglasses"],
        "scoop neck t-shirt": ["Jeans or Casual Skirts", "Sneakers or Sandals", "Bracelet (optional)"],
        "halter top": ["Shorts, Skirts, or Jeans (casual)", "Sandals"],
        "sleeveless top": ["Skirts, Shorts, or Jeans", "Sandals or Heels", "Statement Earrings"],
        "crop top": ["High-Waisted Bottoms (Jeans, Skirts, Shorts)", "Sneakers or Sandals"],
        "tube top": ["High-Waisted Shorts or Skirts (beachwear/casual)"],
        "sweater": ["Jeans, Skirts, or Leggings", "Boots or Flats", "Scarf (optional)"],
        "pullover sweater": ["Jeans, Skirts, or Trousers", "Ankle Boots or Flats"],
        "cardigan": ["Tank Top or Blouse + Jeans, Skirt, or Dress", "Flats or Boots"],
        "hoodie": ["Leggings or Joggers", "Sneakers", "Casual Backpack"],
        "zip-up hoodie": ["Leggings or Jeans", "Sneakers", "Casual Hat"],
        "sweatshirt": ["Leggings or Jeans", "Sneakers", "Casual Hat"],
        "blouse": ["Skirts, Trousers, or Jeans", "Heels, Flats, or Boots", "Necklace or Earrings"],
        "peasant blouse": ["Jeans or Flowy Skirts", "Sandals or Ankle Boots", "Boho Jewelry"],
        "silk blouse": ["Trousers, Skirts (pencil or a-line)", "Heels or Flats", "Elegant Jewelry"],
        "chiffon blouse": ["Skirts or Dress Pants", "Heels or Delicate Flats", "Lightweight Scarf"],
        "tank top (activewear)": ["Leggings or Shorts (activewear)", "Running Shoes"],
        "leggings (activewear)": ["Tank Top", "Running Shoes"],
        "shorts (activewear)": ["T-Shirt or Tank Top", "Running Shoes"],
        "track pants": ["Sweatshirt or Hoodie (activewear)", "Running Shoes"],
        "sweatshirt (activewear)": ["Track Pants or Leggings (activewear)", "Running Shoes"],
        "yoga pants": ["Fitted Top or Tank Top", "Barefoot or Yoga Socks"],
        "jeans": ["Any Top", "Versatile Footwear", "Casual Belt (optional)"],
        "skinny jeans": ["Fitted Top, Blouse, or Sweater", "Boots, Heels, or Stylish Flats"],
        "slim fit jeans": ["Versatile Top", "Versatile Footwear"],
        "straight leg jeans": ["Any Top", "Versatile Footwear"],
        "bootcut jeans": ["Fitted Top or Flowy Blouse", "Heels or Boots"],
        "flared jeans": ["Fitted Top or Blouse", "Heels or Platforms"],
        "wide leg jeans": ["Fitted Top or Cropped Sweater", "Platforms or Wedges"],
        "boyfriend jeans": ["Relaxed T-Shirt or Sweater", "Sneakers or Loafers"],
        "distressed jeans": ["Casual T-Shirt or Hoodie", "Sneakers or Boots"],
        "denim shorts": ["T-Shirt, Tank Top, or Blouse", "Sandals or Sneakers"],
        "high-waisted shorts": ["Crop Top, Fitted Top, or Blouse", "Sandals or Heels"],
        "low-rise shorts": ["Casual T-Shirt or Tank Top", "Sneakers or Sandals"],
        "skirt": ["Blouse, T-Shirt, or Sweater", "Flats, Heels, or Boots"],
        "pencil skirt": ["Fitted Blouse or Sweater", "Heeled Pumps or Loafers"],
        "a-line skirt": ["Blouse, T-Shirt, or Fitted Top", "Flats, Heels, or Boots"],
        "pleated skirt": ["Blouse or Sweater", "Flats, Heels, or Ankle Boots"],
        "circle skirt": ["Fitted Top or Blouse", "Flats or Heels"],
        "maxi skirt": ["Tank Top, Blouse, or Crop Top", "Sandals or Wedges"],
        "midi skirt": ["Blouse, Sweater, or Fitted Top", "Flats, Heels, or Ankle Boots"],
        "mini skirt": ["Crop Top, Fitted Top, or Blouse", "Sneakers, Sandals, or Boots"],
        "denim skirt": ["T-Shirt, Blouse, or Tank Top", "Sneakers, Sandals, or Boots"],
        "leather skirt": ["Fitted Top or Blouse", "Heels or Ankle Boots"],
        "tulle skirt": ["Fitted Top or Blouse", "Flats or Heels"],
        "shorts": ["T-Shirt, Tank Top, Blouse", "Sandals or Sneakers"],
        "culottes": ["Fitted Top or Blouse", "Flats or Heels"],
        "palazzo pants": ["Fitted Top or Blouse", "Flats or Wedges"],
        "leggings": ["Tunic, Long Top, or Dress", "Flats, Boots, or Sneakers"],
        "active leggings": ["Tank Top", "Running Shoes"],
        "casual leggings": ["Long T-Shirt or Sweater", "Flats or Casual Boots"],
        "cropped leggings": ["T-Shirt or Tank Top", "Sneakers or Sandals"],
        "dress": ["Heels or Sandals", "Clutch or Small Bag", "Jewelry"],
        "casual dress": ["Sandals or Sneakers", "Tote Bag", "Sunglasses"],
        "summer dress": ["Sandals or Espadrilles", "Straw Bag", "Sun Hat"],
        "maxi dress": ["Sandals or Wedges", "Light Jewelry", "Large Bag"],
        "midi dress": ["Heels, Flats, or Ankle Boots", "Shoulder Bag"],
        "mini dress": ["Heels, Sandals, or Boots", "Small Bag"],
        "cocktail dress": ["Heels", "Clutch", "Elegant Jewelry"],
        "little black dress": ["Heels", "Clutch", "Versatile Jewelry"],
        "formal dress": ["Elegant Heels", "Clutch", "Statement Jewelry"],
        "evening gown": ["High Heels", "Elegant Clutch", "Sophisticated Jewelry"],
        "sundress": ["Sandals or Espadrilles", "Beach Bag", "Sunglasses", "Wide-brimmed Hat"],
        "sweater dress": ["Boots or Tights + Booties", "Scarf", "Belt (optional)"],
        "wrap dress": ["Heels or Sandals", "Delicate Jewelry", "Small Purse"],
        "sheath dress": ["Heeled Pumps", "Structured Bag", "Minimal Jewelry"],
        "fit and flare dress": ["Heels or Flats", "Shoulder Bag", "Necklace"],
        "slip dress": ["Sandals or Heels", "Layered Necklace", "Light Jacket (optional)"],
        "shirt dress": ["Flats, Sandals, or Ankle Boots", "Belt (optional)", "Casual Bag"],
        "jumpsuit": ["Heels or Flats", "Clutch or Shoulder Bag", "Statement Jewelry"],
        "romper": ["Sandals or Sneakers", "Casual Bag", "Sunglasses"],
        "light jacket": ["Layer over tops and dresses", "Versatile shoes"],
        "windbreaker": ["Casual and sporty outfits", "Sneakers"],
        "raincoat": ["Waterproof shoes or boots", "Umbrella"],
        "puffer jacket": ["Casual and warm outfits", "Boots or Sneakers"],
        "parka": ["Warm and casual outfits", "Boots"],
        "cape": ["Elegant or fashion-forward outfits", "Heels or boots"],
        "blazer": ["Dress pants, skirts, or jeans", "Heels or Loafers", "Work or smart casual"],
        "kurta (women)": ["Leggings, Palazzo, or Salwar", "Juttis or Sandals", "Dupatta (optional)"],
        "saree (women)": ["Blouse and Petticoat", "Heels", "Clutch", "Traditional Jewelry"],
        "lehenga (women)": ["Choli and Dupatta", "Heels or Juttis", "Heavy Traditional Jewelry"],
        "salwar kameez (women)": ["Salwar or Churidar", "Juttis or Sandals", "Dupatta"],
        "churidar (women)": ["Kurti or Kameez", "Juttis"],
        "sharara (women)": ["Short Kurti", "Heels or Juttis"],
        "gharara (women)": ["Short Kurti", "Heels or Juttis"],
        "tank top (activewear)": ["Leggings or Shorts (activewear)", "Running Shoes"],
        "sweatshirt (activewear)": ["Track Pants or Leggings (activewear)", "Running Shoes"],
        "yoga pants": ["Fitted Top or Tank Top", "Barefoot or Yoga Socks"],
        "capri pants (activewear)": ["T-Shirt or Tank Top", "Sneakers"],
        "running shorts (activewear)": ["Performance Tee or Tank Top", "Running Shoes"],
        "bike shorts (activewear)": ["Cycling Jersey or Tank Top", "Cycling Shoes (if applicable)"],
        "track pants": ["Sweatshirt or Hoodie (activewear)", "Running Shoes"],
        "zip-up jacket (activewear)": ["Layer over activewear", "Workout Shoes"],
        "performance tee (activewear)": ["Shorts or Leggings (activewear)", "Running Shoes"],
        "pajamas": ["For sleep or lounging"],
        "t-shirt (underwear)": ["Worn under other tops"],
        "socks": ["Matches shoes (generally)"],
        "tights": ["Worn with skirts or dresses for warmth or style"],
        "scarf": ["Depends on the main outfit", "Adds style and warmth"],
        "hat": ["Depends on the main outfit", "Adds style and sun protection"],
        "beanie": ["Casual outfits", "Adds warmth"],
        "cap": ["Casual outfits", "Adds sun protection"],
        "belt": ["Accentuates the waist or holds up bottoms"],
        "gloves": ["Adds warmth in cold weather"],
        "mittens": ["Warmer than gloves for very cold weather"],
        "handbag": ["Carries essentials", "Adds style"],
        "tote bag": ["Large and practical for everyday use"],
        "shoulder bag": ["Carries essentials, worn over the shoulder"],
        "crossbody bag": ["Hands-free and convenient"],
        "clutch": ["Small and elegant for evenings or special occasions"],
        "wristlet": ["Small bag carried around the wrist"],
        "backpack": ["Carries essentials, worn on the back", "Casual or practical"],
        "duffel bag": ["Large bag for travel or sports"],
        "sunglasses": ["Protects eyes from the sun", "Adds style"],
        "eyeglasses": ["For vision correction", "Can also add style"]
    }
}


def classify_clothing(image_path):
    print('process the image using AI ', image_path)
    image = preprocess(Image.open(image_path)).unsqueeze(0).to(device)
    text = clip.tokenize(clothing_labels).to(device)
    with torch.no_grad():
        logits_per_image, _ = model(image, text)
        probs = logits_per_image.softmax(dim=-1).cpu().numpy()
    best_index = probs[0].argmax()
    return clothing_labels[best_index]


# Function to recommend outfits
def recommend_outfit(gender, clothing_item):
    gender = gender.lower()
    clothing_item = clothing_item.lower()
    if gender not in recommendations:
        print("Gender not recognized.")
        return "Gender not recognized"
    outfit = recommendations[gender].get(clothing_item)
    if not outfit:
        print("No recommendations found for this item.")
        return "No recommendations found for this item"
    print(f"\nDetected: {gender.title()} - {clothing_item.title()}")
    print("Recommended Outfit:")
    recm = 'Recommended Dresses are |'
    for i in range(len(outfit)):
        print(f"  - {outfit[i]}")
        item = outfit[i].lower()
        for j in ui_list:
            if j in item:
                outfit[i] = j
        recm = recm + "|" + outfit[i]
    return recm


UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)


def select_random_file(folder_path):
    files = [f for f in os.listdir(folder_path) if os.path.isfile(os.path.join(folder_path, f))]
    if not files:
        return None
    random_file = random.choice(files)
    return os.path.join(folder_path, random_file)


@app.route('/delete-item', methods=['POST'])
def delete_item():
    item_id = request.form['item_id']
    filename = request.form['filename']
    season = request.form['season']
    occasion = request.form['occasion']
    clothing_type = request.form['clothing_type']
    user_id = session.get('user_id')

    conn = mysql.connector.connect(host='localhost', user='root', password='root', database='wardrobe')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM item_details WHERE id = %s AND username = %s", (item_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()

    # Delete image file using relative path
    image_path = os.path.join('static', 'images', str(user_id), season, occasion, clothing_type, filename)
    if os.path.exists(image_path):
        os.remove(image_path)

    return redirect(url_for('view_items'))


@app.route('/recommend_item', methods=["GET"])
def recommend_item():
    item_id = request.args.get('item_id')
    print("Item ID:", item_id)
    try:
        conn = mysql.connector.connect(host='localhost', user='root', password='root', database='wardrobe')
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM item_details WHERE id = %s", (item_id,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        if not user:
            return "Item not found"

        filename = user['filename']
        clothing_type = user['clothing_type']
        season = user['season']
        occasion = user['occasion']

        user_id = session.get('user_id')
        gender = session.get('gender')
        detected_item = clothing_type
        recm = recommend_outfit(gender, detected_item)
        prediction_list = recm.split("|")
        prediction_list.insert(0, "Predicted Dress is " + detected_item)

        recommended_dresses = [
            item for item in prediction_list if item.strip() and 'Predicted Dress' not in item
        ]

        dress_img = []
        for i in recommended_dresses:
            season_folder = os.path.join("static", "images", str(user_id), season, occasion, i)
            if os.path.isdir(season_folder):
                random_file_path = select_random_file(season_folder)
                dress_img.append(random_file_path)

        return render_template(
            'aipredict.html',
            prediction=detected_item,
            recommended_dresses=recommended_dresses,
            season=season,
            occasion=occasion,
            fname=filename,
            dress_img=dress_img,
            image_url=url_for('static', filename=f'images/{user_id}/{season}/{occasion}/{clothing_type}/{filename}')
        )
    except mysql.connector.Error as err:
        print(f"Database Error: {err}")
        return "Database error occurred."
    except Exception as e:
        print(f"General Error: {e}")
        return "An error occurred."


@app.route('/predict', methods=['POST'])
def predict():
    if 'file' not in request.files:
        return redirect(request.url)
    file = request.files['file']
    if file.filename == '':
        return redirect(request.url)
    if file:
        filename = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filename)

        gender = session.get('gender')
        season = request.form.get("season")
        occasion = request.form.get("occasion")
        detected_item = classify_clothing(filename)
        print(f"\nClothing detected in image: {detected_item}")

        recm = recommend_outfit(gender, detected_item)
        prediction_list = recm.split("|")
        prediction_list.insert(0, "Predicted Dress is " + detected_item)

        dress_img = []
        recommended_dresses = [
            item for item in prediction_list
            if item.strip() and 'Predicted Dress' not in item and 'Recommended Dresses' not in item
        ]
        for i in recommended_dresses:
            season_folder = os.path.join("static", "images", str(session['user_id']), season, occasion, i)
            if os.path.isdir(season_folder):
                random_file_path = select_random_file(season_folder)
                dress_img.append(random_file_path)

        return render_template(
            'aipredict.html',
            prediction=detected_item,
            recommended_dresses=recommended_dresses,
            season=season,
            occasion=occasion,
            fname=filename,
            dress_img=dress_img,
            image_url=url_for('uploaded_file', filename=file.filename)
        )


@app.route('/save-recommendations', methods=['POST'])
def save_recommendations():
    recommended_dresses = session.get('recommended_dresses', [])
    saved_data = []
    for idx, dress in enumerate(recommended_dresses):
        season = request.form.get(f'season_{idx}')
        occasion = request.form.get(f'occasion_{idx}')
        saved_data.append({
            'dress': dress,
            'season': season,
            'occasion': occasion
        })

    for entry in saved_data:
        print(f"Dress: {entry['dress']}, Season: {entry['season']}, Occasion: {entry['occasion']}")

    return render_template('save_success.html', saved_data=saved_data)


def find_clothing_images_from_db(clothing_item, season, gender, occasion=None):
    sql = "SELECT filename, season FROM images WHERE season = %s AND gender = %s AND clothing_type LIKE %s"
    params = [season, gender, f"%{clothing_item}%"]

    if occasion:
        sql += " AND (occasion = %s OR occasion IS NULL)"
        params.append(occasion)

    try:
        mc.execute(sql, params)
        return mc.fetchall()
    except mysql.connector.Error as err:
        print(f"Database error during image search: {err}")
        return []


# --- Routes ---
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route("/", methods=["GET", "POST"])
def index():
    images = None
    username = session.get('user')
    user_gender = session.get('gender')
    user_id = session.get('user_id')

    if request.method == "POST":
        clothing_item = request.form.get("clothing_item")
        season = request.form.get("season")
        occasion = request.form.get("occasion")
        form_gender = request.form.get("gender")
        effective_gender = user_gender or form_gender

        if clothing_item and season and effective_gender:
            image_info_list = find_clothing_images_from_db(clothing_item, season, effective_gender, occasion)

            if user_id:
                try:
                    mc.execute("""
                        INSERT INTO outfit_history (user_id, input_clothing, occasion, season)
                        VALUES (%s, %s, %s, %s)
                    """, (user_id, clothing_item, occasion, season))
                    db.commit()
                except mysql.connector.Error as err:
                    print(f"Error saving search history: {err}")
                    db.rollback()

            image_urls = []
            for img_info in image_info_list:
                relative_path = os.path.join('images', img_info['season'], img_info['filename'])
                image_urls.append(url_for('static', filename=relative_path))

            images = {"image_urls": image_urls}
            if not image_urls:
                images["error"] = (
                    f"No images found matching criteria: '{clothing_item}' "
                    f"({effective_gender}, {season}, {occasion or 'Any Occasion'}). "
                    f"Please check search terms and database records."
                )
        elif not effective_gender:
            images = {"error": "Gender is required. Please select it or log in."}
        else:
            missing = []
            if not clothing_item:
                missing.append("Clothing Item")
            if not season:
                missing.append("Season")
            images = {"error": f"Missing required fields: {', '.join(missing)}."}

    return render_template("index.html", images=images, username=username, user_gender=user_gender)


@app.route("/signup", methods=["GET"])
def signup_form():
    return render_template("signup.html")


@app.route("/aipredict", methods=["GET"])
def aipredict():
    return render_template("aipredict.html")


@app.route("/signup", methods=["POST"])
def signup_submit():
    first_name = request.form.get("first_name")
    last_name = request.form.get("last_name")
    email = request.form.get("email")
    password = request.form.get("password")  # !!! Hash this password before storing in production !!!
    gender = request.form.get("gender")

    if not all([first_name, last_name, email, password, gender]):
        return "Signup failed: All fields are required. <a href='/signup'>Try again</a>"

    try:
        mc.execute("SELECT id FROM users WHERE email = %s", (email,))
        if mc.fetchone():
            return f"Signup failed: Email '{email}' already registered. <a href='/signin'>Sign In?</a> or <a href='/signup'>Try another email</a>"

        mc.execute("""
            INSERT INTO users (first_name, last_name, email, password, gender)
            VALUES (%s, %s, %s, %s, %s)
        """, (first_name, last_name, email, password, gender))
        db.commit()
        return redirect(url_for("signin_form"))
    except mysql.connector.Error as err:
        db.rollback()
        print(f"Signup Database Error: {err}")
        return f"Signup failed due to a database error: {err}. Please try again later."
    except Exception as e:
        print(f"Signup General Error: {e}")
        return "An unexpected error occurred during signup."


@app.route("/signin", methods=["GET", "POST"])
def signin_form():
    if request.method == "GET":
        if 'user_id' in session:
            return redirect(url_for('index'))
        return render_template("signin.html")
    elif request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")  # !!! Verify hashed password here in production !!!

        if not email or not password:
            return "Login failed: Please enter both email and password. <a href='/signin'>Try again</a>"

        try:
            mc.execute(
                "SELECT id, first_name, last_name, gender FROM users WHERE email = %s AND password = %s",
                (email, password)
            )
            user = mc.fetchone()
            if user:
                session['user'] = f"{user['first_name']} {user['last_name']}"
                session['user_id'] = user['id']
                session['gender'] = user['gender']
                print(f"User {user['id']} signed in.")
                return redirect(url_for("index"))
            else:
                return "Login failed: Invalid email or password. <a href='/signin'>Try again</a>"
        except mysql.connector.Error as err:
            print(f"Signin Database Error: {err}")
            return "Login failed due to a database error. Please try again later."
        except Exception as e:
            print(f"Signin General Error: {e}")
            return "An unexpected error occurred during signin."


@app.route("/add-item", methods=["GET", "POST"])
def add_item():
    user_id = session.get('user_id')

    if request.method == "GET":
        return render_template("add_item.html")
    elif request.method == "POST":
        clothing_type = request.form.get("clothing_type")
        season = request.form.get("season")
        occasion = request.form.get("occasion")
        file = request.files.get("image")

        if not all([clothing_type, season, occasion, file]):
            return "All required fields must be filled. <a href='/add-item'>Try again</a>"

        try:
            filename = file.filename
            season_folder = os.path.join("static", "images", str(user_id), season, occasion, clothing_type)
            if not os.path.exists(season_folder):
                os.makedirs(season_folder)
            filepath = os.path.join(season_folder, filename)
            file.save(filepath)

            mc.execute("""
                INSERT INTO item_details (username, filename, clothing_type, season, occasion)
                VALUES (%s, %s, %s, %s, %s)
            """, (user_id, filename, clothing_type, season, occasion))
            db.commit()
            return redirect(url_for("index"))
        except Exception as e:
            db.rollback()
            print(f"Error uploading item: {e}")
            return "Failed to add item. Please try again later."


@app.route("/view-items", methods=["GET", "POST"])
def view_items():
    user_id = session.get('user_id')
    season_filter = request.args.get('season')
    occasion_filter = request.args.get('occasion')

    query = "SELECT * FROM item_details WHERE username = %s"
    params = [user_id]

    if season_filter:
        query += " AND season = %s"
        params.append(season_filter)
    if occasion_filter:
        query += " AND occasion = %s"
        params.append(occasion_filter)

    mc.execute(query, params)
    items = mc.fetchall()
    return render_template("view_items.html", items=items)


@app.route("/logout")
def logout():
    session.pop('user', None)
    session.pop('user_id', None)
    session.pop('gender', None)
    print("User logged out.")
    return redirect(url_for("signin_form"))


if __name__ == "__main__":
    basedir = os.path.dirname(os.path.abspath(__file__))
    static_folder = os.path.join(basedir, 'static')
    images_folder = os.path.join(static_folder, 'images')

    if not os.path.exists(static_folder):
        os.makedirs(static_folder)
    if not os.path.exists(images_folder):
        os.makedirs(images_folder)

    accessory_static_folder = os.path.join(static_folder, 'accessories')
    if not os.path.exists(accessory_static_folder):
        os.makedirs(accessory_static_folder)

    placeholder_path = os.path.join(accessory_static_folder, 'placeholder.jpg')
    if not os.path.exists(placeholder_path):
        try:
           placeholder = Image.new('RGB', (100, 100), color='gray')
            placeholder.save(placeholder_path)
        except Exception as e:
            print(f"Warning: Failed to create placeholder image. Error: {e}")

    atexit.register(lambda: db.close() if db and db.is_connected() else None)
    app.run(debug=True)
