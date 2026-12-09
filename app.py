from flask import Flask, Response, abort, redirect, request, jsonify, render_template, url_for
from flask_cors import CORS
import base64, os, re, numpy as np, requests
import xml.etree.ElementTree as ET
from pymongo import MongoClient
import gridfs
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing.image import load_img, img_to_array
from io import BytesIO
from dotenv import load_dotenv

from blog_data import BLOG_POSTS, BLOG_POSTS_BY_SLUG

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")

app = Flask(__name__)
CORS(app)
load_dotenv(dotenv_path=ENV_PATH)

MONGO_URI = os.environ.get("MONGO_URI")
if not MONGO_URI and os.path.isfile(ENV_PATH):
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    MONGO_URI = os.environ.get("MONGO_URI")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY")
WEATHER_API_KEY = os.environ.get("WEATHER_API_KEY")

client = MongoClient(MONGO_URI or "mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
db = client['help_for_farmer']
fs = gridfs.GridFS(db, collection="tools")

model = load_model(os.path.join(BASE_DIR, 'model', 'my_model.h5'))
code = {
    'Apple___Apple_scab': 0, 'Apple___Black_rot': 1, 'Apple___Cedar_apple_rust': 2, 'Apple___healthy': 3,
    'Blueberry___healthy': 4, 'Cherry_(including_sour)___Powdery_mildew': 5, 'Cherry_(including_sour)___healthy': 6,
    'Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot': 7, 'Corn_(maize)___Common_rust_': 8,
    'Corn_(maize)___Northern_Leaf_Blight': 9, 'Corn_(maize)___healthy': 10, 'Grape___Black_rot': 11,
    'Grape___Esca_(Black_Measles)': 12, 'Grape___Leaf_blight_(Isariopsis_Leaf_Spot)': 13, 'Grape___healthy': 14,
    'Orange___Haunglongbing_(Citrus_greening)': 15, 'Peach___Bacterial_spot': 16, 'Peach___healthy': 17,
    'Pepper,_bell___Bacterial_spot': 18, 'Pepper,_bell___healthy': 19, 'Potato___Early_blight': 20,
    'Potato___Late_blight': 21, 'Potato___healthy': 22, 'Raspberry___healthy': 23, 'Soybean___healthy': 24,
    'Squash___Powdery_mildew': 25, 'Strawberry___Leaf_scorch': 26, 'Strawberry___healthy': 27,
    'Tomato___Bacterial_spot': 28, 'Tomato___Early_blight': 29, 'Tomato___Late_blight': 30,
    'Tomato___Leaf_Mold': 31, 'Tomato___Septoria_leaf_spot': 32,
    'Tomato___Spider_mites Two-spotted_spider_mite': 33, 'Tomato___Target_Spot': 34,
    'Tomato___Tomato_Yellow_Leaf_Curl_Virus': 35, 'Tomato___Tomato_mosaic_virus': 36, 'Tomato___healthy': 37
}
inv_code = {v: k for k, v in code.items()}

DEFAULT_PRODUCTION_SITE_URL = "https://helpforfarmer.app"
SITE_NAME = "HelpForFarmer"
SITE_ALTERNATE_NAME = "Help For Farmer"
SITE_EMAIL = "helpforfarmer04@gmail.com"
SITE_DESCRIPTION = (
    "HelpForFarmer is a digital agricultural assistance platform offering AI plant "
    "disease prediction, weather forecasts, cold storage lookup, farming tools "
    "information, and AI crop guidance."
)
SITE_LOGO_PATH = "images/helpforfarmer-logo-1.webp"
SITE_LOGO_WIDTH = 361
SITE_LOGO_HEIGHT = 361
DEFAULT_OG_IMAGE_PATH = "images/og-default.jpg"

ROBOTS_DISALLOW_PATHS = (
    "/predict",
    "/get-cold-storage",
    "/get_crop_info",
    "/get-api-key",
)


def get_site_url():
    raw_url = (os.environ.get("SITE_URL") or DEFAULT_PRODUCTION_SITE_URL).strip().rstrip("/")
    if raw_url.startswith("http://"):
        raw_url = "https://" + raw_url[len("http://"):]
    elif not raw_url.startswith("https://"):
        raw_url = "https://" + raw_url.lstrip("/")
    return raw_url


SEO_METADATA = {
    "home": {
        "title": "HelpForFarmer — Digital Agricultural Assistance",
        "description": "HelpForFarmer offers AI crop disease detection, local weather forecasts, cold storage locator, farming tools, and AI crop guidance for farmers.",
        "og_type": "website",
        "image": "images/og-default.jpg",
        "breadcrumb_label": None,
        "related_links": [],
    },
    "tools": {
        "title": "Modern Agricultural Tools & Equipment | HelpForFarmer",
        "description": "Explore modern agricultural tools and farming technologies on HelpForFarmer, complete with photos, detailed descriptions, and direct buying links.",
        "og_type": "website",
        "image": "images/drone-700.jpg",
        "breadcrumb_label": "Agricultural Tools",
        "related_links": [
            {
                "path": "/disease",
                "label": "AI Plant Disease Prediction",
                "summary": "Upload a leaf image to diagnose crop diseases early and plan protective treatments.",
            },
            {
                "path": "/ask-ai",
                "label": "Ask AI Crop Assistant",
                "summary": "Get crop-specific growing conditions, care tips, and harvest advice for your farm.",
            },
            {
                "path": "/storage",
                "label": "Cold Storage Locator",
                "summary": "Find nearby cold storage facilities by PIN code to preserve harvested produce.",
            },
            {
                "path": "/blog/",
                "label": "Farming Guides & Blog",
                "summary": "Read practical articles on crop health, weather planning, and Ask-AI guidance.",
            },
        ],
    },
    "disease": {
        "title": "AI Plant & Crop Disease Prediction | HelpForFarmer",
        "description": "Upload a plant leaf photo for instant AI crop disease prediction and confidence scores to spot leaf infections early and protect your harvest.",
        "og_type": "website",
        "image": "images/Keep_Garden-Header-700.jpg",
        "breadcrumb_label": "Disease Prediction",
        "related_links": [
            {
                "path": "/ask-ai",
                "label": "Ask AI Crop Care Assistant",
                "summary": "Look up care instructions, soil conditions, and disease recovery steps for any crop.",
            },
            {
                "path": "/weather",
                "label": "Agricultural Weather Forecast",
                "summary": "Track local humidity, rainfall, and temperature trends that influence plant health.",
            },
            {
                "path": "/blog/how-to-identify-plant-diseases-from-leaf-pictures/",
                "label": "Guide: Identify Plant Diseases from Leaf Pictures",
                "summary": "Step-by-step tips on leaf inspection, photo capture, and confirming AI results.",
            },
        ],
    },
    "storage": {
        "title": "Find Cold Storage Facilities Near You | HelpForFarmer",
        "description": "Find nearby cold storage facilities by PIN code and search radius on an interactive map, with ratings, addresses, and directions on HelpForFarmer.",
        "og_type": "website",
        "image": "images/NE-Cold-Storage-Rendering-700.jpg",
        "breadcrumb_label": "Cold Storage Locator",
        "related_links": [
            {
                "path": "/weather",
                "label": "Local Weather Forecast",
                "summary": "Check local temperature and rain forecasts before harvesting and transporting crops.",
            },
            {
                "path": "/tools",
                "label": "Modern Farming Tools",
                "summary": "Browse agricultural tools and equipment for efficient harvesting and handling.",
            },
            {
                "path": "/blog/",
                "label": "Farming Guides & Blog",
                "summary": "Explore HelpForFarmer's practical guides on crop protection and farm planning.",
            },
        ],
    },
    "weather": {
        "title": "Farm & Agricultural Weather Forecast | HelpForFarmer",
        "description": "Check real-time local weather, air quality, humidity, wind speed, hourly updates, and 5-day forecasts by city or location to plan farm operations.",
        "og_type": "website",
        "image": "images/cloud-weather-with-sun-and-rain-vector-17952012-700.jpg",
        "breadcrumb_label": "Weather Forecast",
        "related_links": [
            {
                "path": "/disease",
                "label": "AI Plant Disease Prediction",
                "summary": "Detect moisture- and weather-related leaf infections early using AI diagnosis.",
            },
            {
                "path": "/storage",
                "label": "Cold Storage Locator",
                "summary": "Locate nearby cold storage facilities to safeguard harvests during heat or rain.",
            },
            {
                "path": "/blog/weather-forecast-for-farmers/",
                "label": "Guide: Weather Forecast for Farmers",
                "summary": "Learn how to use 5-day forecasts to schedule irrigation, spraying, and harvest.",
            },
        ],
    },
    "ask_ai": {
        "title": "Ask AI Crop & Plant Care Assistant | HelpForFarmer",
        "description": "Ask our AI assistant for detailed crop and plant guidance, including growing conditions, care tips, common issues, and harvest advice for your farm.",
        "og_type": "website",
        "image": "images/close-up-700.jpg",
        "breadcrumb_label": "Ask AI",
        "related_links": [
            {
                "path": "/disease",
                "label": "AI Plant Disease Prediction",
                "summary": "Upload a leaf photo for instant visual diagnosis of common plant diseases.",
            },
            {
                "path": "/weather",
                "label": "Agricultural Weather Forecast",
                "summary": "Check real-time local weather and 5-day forecasts to time irrigation and care.",
            },
            {
                "path": "/blog/ai-farming-assistant/",
                "label": "Guide: How Ask-AI Helps Farmers",
                "summary": "Tips for framing clear farming questions and verifying AI crop advice.",
            },
        ],
    },
    "about": {
        "title": "About HelpForFarmer — Agricultural Mission & Team",
        "description": "Learn about HelpForFarmer, our mission to support sustainable farming with AI and digital tools, our core values, and the team behind the platform.",
        "og_type": "website",
        "image": "images/about.png",
        "breadcrumb_label": "About",
        "related_links": [
            {
                "path": "/disease",
                "label": "AI Disease Prediction",
                "summary": "Identify crop leaf diseases early with our TensorFlow-powered image classifier.",
            },
            {
                "path": "/weather",
                "label": "Weather Forecast Dashboard",
                "summary": "Access local weather conditions, air quality, and 5-day farm forecasts.",
            },
            {
                "path": "/storage",
                "label": "Cold Storage Locator",
                "summary": "Search nearby cold storage facilities by PIN code and distance radius.",
            },
            {
                "path": "/tools",
                "label": "Agricultural Tools Information",
                "summary": "Browse modern farming equipment and technology descriptions.",
            },
            {
                "path": "/ask-ai",
                "label": "Ask AI Crop Assistant",
                "summary": "Query AI-powered growing, care, and harvest guidance for any crop.",
            },
            {
                "path": "/blog/",
                "label": "Farming Guides & Blog",
                "summary": "Read in-depth agricultural articles on leaf diagnosis, weather, and Ask-AI.",
            },
        ],
    },
    "blog_index": {
        "title": "Farming Guides and Agricultural Blog | HelpForFarmer",
        "description": "Read practical farming guides on crop disease identification, weather forecasting for farm planning, and using HelpForFarmer's Ask-AI crop assistant.",
        "og_type": "website",
        "image": "images/og-default.jpg",
        "breadcrumb_label": "Blog",
        "related_links": [
            {
                "path": "/ask-ai",
                "label": "Ask AI Crop Assistant",
                "summary": "Get instant growing conditions, care tips, common issues, and harvest guidance.",
            },
            {
                "path": "/disease",
                "label": "AI Disease Prediction",
                "summary": "Upload a leaf image to screen plants for 38 common crop-leaf classes.",
            },
            {
                "path": "/weather",
                "label": "Weather Forecast Dashboard",
                "summary": "View live weather conditions, air quality, and 5-day farm forecasts.",
            },
            {
                "path": "/storage",
                "label": "Cold Storage Locator",
                "summary": "Locate nearby cold storage facilities by PIN code and search radius.",
            },
            {
                "path": "/tools",
                "label": "Agricultural Tools Information",
                "summary": "Discover modern agricultural equipment and farming technologies.",
            },
        ],
    },
    "blog_post": {
        "title": "HelpForFarmer Blog Article",
        "description": "Practical agricultural guidance from HelpForFarmer.",
        "og_type": "article",
        "image": "images/og-default.jpg",
        "breadcrumb_label": "Article",
        "related_links": [
            {
                "path": "/ask-ai",
                "label": "Ask AI Crop Assistant",
                "summary": "Ask crop-specific growing, care, and harvest questions in Ask-AI.",
            },
            {
                "path": "/disease",
                "label": "AI Disease Prediction",
                "summary": "Upload a clear leaf picture to check for common plant leaf diseases.",
            },
            {
                "path": "/weather",
                "label": "Weather Forecast Dashboard",
                "summary": "Check 3-hour and 5-day forecasts to time irrigation and spraying.",
            },
            {
                "path": "/storage",
                "label": "Cold Storage Locator",
                "summary": "Find nearby cold storage facilities by PIN code after harvest.",
            },
        ],
    },
}


INDEXABLE_ENDPOINTS = [
    "home",
    "tools",
    "disease",
    "storage",
    "weather",
    "ask_ai",
    "about",
    "blog_index",
]


def _resolve_social_image_url(image_rel_path, site_url):
    candidate = image_rel_path or DEFAULT_OG_IMAGE_PATH
    static_file = os.path.join(app.static_folder, candidate)
    if not os.path.isfile(static_file):
        candidate = DEFAULT_OG_IMAGE_PATH
    return f"{site_url}{url_for('static', filename=candidate)}"


PAGE_SCHEMA_TYPES = {
    "home": "WebPage",
    "tools": "CollectionPage",
    "disease": "WebPage",
    "storage": "WebPage",
    "weather": "WebPage",
    "ask_ai": "WebPage",
    "about": "AboutPage",
    "blog_index": "CollectionPage",
    "blog_post": "WebPage",
}


def build_organization_schema(site_url):
    logo_url = f"{site_url}{url_for('static', filename=SITE_LOGO_PATH)}"
    return {
        "@type": "Organization",
        "@id": f"{site_url}/#organization",
        "name": SITE_NAME,
        "alternateName": SITE_ALTERNATE_NAME,
        "url": f"{site_url}/",
        "email": SITE_EMAIL,
        "description": SITE_DESCRIPTION,
        "logo": {
            "@type": "ImageObject",
            "url": logo_url,
            "width": SITE_LOGO_WIDTH,
            "height": SITE_LOGO_HEIGHT,
        },
    }


def build_website_schema(site_url):
    return {
        "@type": "WebSite",
        "@id": f"{site_url}/#website",
        "name": SITE_NAME,
        "url": f"{site_url}/",
        "description": SEO_METADATA["home"]["description"],
        "publisher": {"@id": f"{site_url}/#organization"},
    }


def build_webpage_schema(
    page_key,
    site_url,
    canonical_url,
    title,
    description,
    breadcrumb_schema=None,
    article_schema=None,
):
    schema_type = PAGE_SCHEMA_TYPES.get(page_key, "WebPage")
    schema = {
        "@type": schema_type,
        "@id": canonical_url,
        "url": canonical_url,
        "name": title,
        "description": description,
        "inLanguage": "en",
        "isPartOf": {"@id": f"{site_url}/#website"},
    }
    if breadcrumb_schema:
        schema["breadcrumb"] = {"@id": breadcrumb_schema["@id"]}
    if article_schema:
        schema["mainEntity"] = {"@id": article_schema["@id"]}
    elif page_key == "about":
        schema["mainEntity"] = {"@id": f"{site_url}/#organization"}
    else:
        schema["about"] = {"@id": f"{site_url}/#organization"}
    return schema


def build_article_schema(article, site_url, canonical_url, fallback_description):
    if not article or not article.get("headline"):
        return None

    schema = {
        "@type": article.get("schema_type", "BlogPosting"),
        "@id": f"{canonical_url}#article",
        "headline": article["headline"],
        "description": article.get("description") or fallback_description,
        "url": canonical_url,
        "mainEntityOfPage": {"@id": canonical_url},
        "publisher": {"@id": f"{site_url}/#organization"},
        "isPartOf": {"@id": f"{site_url}/#website"},
    }

    if article.get("schema_images"):
        resolved_images = []
        for img_spec in article["schema_images"]:
            candidate = img_spec.get("path")
            if candidate and os.path.isfile(os.path.join(app.static_folder, candidate)):
                img_obj = {
                    "@type": "ImageObject",
                    "url": f"{site_url}{url_for('static', filename=candidate)}",
                }
                if img_spec.get("width") and img_spec.get("height"):
                    img_obj["width"] = img_spec["width"]
                    img_obj["height"] = img_spec["height"]
                resolved_images.append(img_obj)
        if resolved_images:
            schema["image"] = resolved_images if len(resolved_images) > 1 else resolved_images[0]
    elif article.get("image"):
        candidate = article["image"]
        if os.path.isfile(os.path.join(app.static_folder, candidate)):
            schema["image"] = f"{site_url}{url_for('static', filename=candidate)}"
    if article.get("datePublished"):
        schema["datePublished"] = article["datePublished"]
    if article.get("dateModified"):
        schema["dateModified"] = article["dateModified"]
    if article.get("author"):
        author_val = article["author"]
        if isinstance(author_val, dict):
            schema["author"] = author_val
        else:
            author_type = article.get("author_type", "Person")
            if author_type == "Organization" and author_val == SITE_NAME:
                schema["author"] = {"@id": f"{site_url}/#organization"}
            else:
                author_obj = {
                    "@type": author_type,
                    "name": author_val,
                }
                author_url = article.get("author_url")
                if author_url:
                    author_obj["url"] = author_url
                schema["author"] = author_obj
    if article.get("articleBody"):
        schema["articleBody"] = article["articleBody"]

    return schema


def build_seo_context(page_key, **overrides):
    meta = SEO_METADATA[page_key]
    site_url = get_site_url()
    if overrides.get("canonical_path"):
        canonical_path = overrides["canonical_path"]
    elif page_key == "home":
        canonical_path = "/"
    else:
        canonical_path = url_for(request.endpoint, **(overrides.get("url_kwargs") or {}))
    canonical_url = f"{site_url}{canonical_path}"

    title = overrides.get("title") or meta["title"]
    description = overrides.get("description") or meta["description"]
    og_title = overrides.get("og_title") or title
    og_description = overrides.get("og_description") or description
    og_type = overrides.get("og_type") or meta.get("og_type", "website")
    og_image = _resolve_social_image_url(overrides.get("image") or meta.get("image"), site_url)
    twitter_card = overrides.get("twitter_card") or "summary_large_image"
    twitter_title = overrides.get("twitter_title") or og_title
    twitter_description = overrides.get("twitter_description") or og_description
    twitter_image = overrides.get("twitter_image") or og_image

    breadcrumbs = overrides.get("breadcrumbs")
    if breadcrumbs is None:
        breadcrumb_label = meta.get("breadcrumb_label")
        if page_key != "home" and breadcrumb_label:
            breadcrumbs = [
                {"name": "Home", "path": "/"},
                {"name": breadcrumb_label, "path": canonical_path},
            ]
        else:
            breadcrumbs = []

    breadcrumb_schema = None
    if breadcrumbs:
        breadcrumb_schema = {
            "@type": "BreadcrumbList",
            "@id": f"{canonical_url}#breadcrumb",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx,
                    "name": crumb["name"],
                    "item": f"{site_url}{crumb['path']}",
                }
                for idx, crumb in enumerate(breadcrumbs, start=1)
            ],
        }

    article_schema = build_article_schema(
        overrides.get("article"),
        site_url,
        canonical_url,
        description,
    )
    webpage_schema = build_webpage_schema(
        page_key,
        site_url,
        canonical_url,
        title,
        description,
        breadcrumb_schema=breadcrumb_schema,
        article_schema=article_schema,
    )

    graph = [
        build_organization_schema(site_url),
        build_website_schema(site_url),
        webpage_schema,
    ]
    if breadcrumb_schema:
        graph.append(breadcrumb_schema)
    if article_schema:
        graph.append(article_schema)

    structured_data = {
        "@context": "https://schema.org",
        "@graph": graph,
    }

    return {
        "site_name": SITE_NAME,
        "title": title,
        "description": description,
        "canonical_url": canonical_url,
        "og_title": og_title,
        "og_description": og_description,
        "og_type": og_type,
        "og_image": og_image,
        "twitter_card": twitter_card,
        "twitter_title": twitter_title,
        "twitter_description": twitter_description,
        "twitter_image": twitter_image,
        "breadcrumbs": breadcrumbs,
        "breadcrumb_schema": breadcrumb_schema,
        "structured_data": structured_data,
        "related_links": overrides.get("related_links", meta.get("related_links", [])),
    }


def _redirect_with_query(endpoint, **values):
    target = url_for(endpoint, **values)
    if request.query_string:
        target = f"{target}?{request.query_string.decode('utf-8')}"
    return redirect(target, code=301)


def _extract_article_plain_text(post):
    parts = [post["title"]]
    for section in post["sections"]:
        parts.append(section["heading"])
        parts.extend(section["paragraphs"])
        parts.extend(section.get("bullets", []))
        for sub in section.get("subsections", []):
            parts.append(sub["heading"])
            parts.extend(sub["paragraphs"])
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", " ".join(parts))).strip()


@app.route('/')
def home():
    return render_template('home.html', seo=build_seo_context('home'))


@app.route('/home')
@app.route('/index')
def home_legacy_redirect():
    return _redirect_with_query('home')


@app.route('/tools')
def tools():
    return render_template('tools.html', seo=build_seo_context('tools'))


@app.route('/disease')
def disease():
    return render_template('disease.html', seo=build_seo_context('disease'))


@app.route('/storage')
def storage():
    return render_template('storage.html', API_KEY=GOOGLE_MAPS_API_KEY, seo=build_seo_context('storage'))


@app.route('/weather')
def weather():
    return render_template('weather.html', API_KEY=WEATHER_API_KEY, seo=build_seo_context('weather'))


@app.route('/ask-ai')
def ask_ai():
    return render_template('ask-AI.html', seo=build_seo_context('ask_ai'))


@app.route('/ask-AI')
def ask_ai_legacy_redirect():
    return _redirect_with_query('ask_ai')


@app.route('/about')
def about():
    return render_template('about.html', seo=build_seo_context('about'))


@app.route('/blog/')
def blog_index():
    return render_template(
        'blog/index.html',
        posts=BLOG_POSTS,
        seo=build_seo_context('blog_index'),
    )


@app.route('/blog')
def blog_index_redirect():
    return _redirect_with_query('blog_index')


@app.route('/blog/<slug>/')
def blog_post(slug):
    post = BLOG_POSTS_BY_SLUG.get(slug)
    if not post:
        abort(404)

    canonical_path = url_for('blog_post', slug=slug)
    seo = build_seo_context(
        'blog_post',
        canonical_path=canonical_path,
        title=post['seo_title'],
        description=post['meta_description'],
        og_type='article',
        image=post['image'],
        breadcrumbs=[
            {'name': 'Home', 'path': '/'},
            {'name': 'Blog', 'path': '/blog/'},
            {'name': post['short_title'], 'path': canonical_path},
        ],
        article={
            'schema_type': 'BlogPosting',
            'headline': post['title'],
            'description': post['meta_description'],
            'image': post['image'],
            'schema_images': post.get('schema_images'),
            'datePublished': post['date_published'],
            'dateModified': post['date_modified'],
            'author': post['author'],
            'author_type': post.get('author_type', 'Organization'),
            'author_url': post.get('author_url'),
            'articleBody': _extract_article_plain_text(post),
        },
    )
    other_posts = [p for p in BLOG_POSTS if p['slug'] != slug]
    return render_template('blog/post.html', post=post, other_posts=other_posts, seo=seo)


@app.route('/blog/<slug>')
def blog_post_redirect(slug):
    if slug not in BLOG_POSTS_BY_SLUG:
        abort(404)
    return _redirect_with_query('blog_post', slug=slug)


# Priority and changefreq config for static pages
_SITEMAP_STATIC_CONFIG = {
    "home":       {"priority": "1.0", "changefreq": "weekly"},
    "blog_index": {"priority": "0.9", "changefreq": "weekly"},
    "disease":    {"priority": "0.8", "changefreq": "monthly"},
    "ask_ai":     {"priority": "0.8", "changefreq": "monthly"},
    "weather":    {"priority": "0.8", "changefreq": "monthly"},
    "storage":    {"priority": "0.8", "changefreq": "monthly"},
    "tools":      {"priority": "0.7", "changefreq": "monthly"},
    "about":      {"priority": "0.6", "changefreq": "yearly"},
}


@app.route('/sitemap.xml')
def sitemap_xml():
    site_url = get_site_url()
    urlset = ET.Element(
        "urlset",
        xmlns="http://www.sitemaps.org/schemas/sitemap/0.9",
        **{"xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
           "xsi:schemaLocation": (
               "http://www.sitemaps.org/schemas/sitemap/0.9 "
               "http://www.sitemaps.org/schemas/sitemap/0.9/sitemap.xsd"
           )},
    )

    seen_urls = set()
    for endpoint in INDEXABLE_ENDPOINTS:
        path = "/" if endpoint == "home" else url_for(endpoint)
        loc = f"{site_url}{path}"
        if loc in seen_urls:
            continue
        seen_urls.add(loc)
        cfg = _SITEMAP_STATIC_CONFIG.get(endpoint, {})
        url_el = ET.SubElement(urlset, "url")
        ET.SubElement(url_el, "loc").text = loc
        if cfg.get("changefreq"):
            ET.SubElement(url_el, "changefreq").text = cfg["changefreq"]
        if cfg.get("priority"):
            ET.SubElement(url_el, "priority").text = cfg["priority"]

    for post in BLOG_POSTS:
        path = url_for('blog_post', slug=post['slug'])
        loc = f"{site_url}{path}"
        if loc in seen_urls:
            continue
        seen_urls.add(loc)
        url_el = ET.SubElement(urlset, "url")
        ET.SubElement(url_el, "loc").text = loc
        lastmod = post.get("date_modified") or post.get("date_published")
        if lastmod:
            ET.SubElement(url_el, "lastmod").text = lastmod
        ET.SubElement(url_el, "changefreq").text = "monthly"
        ET.SubElement(url_el, "priority").text = "0.8"

    xml_bytes = ET.tostring(urlset, encoding="utf-8", xml_declaration=True)
    return Response(xml_bytes, status=200, mimetype="application/xml")


@app.route('/robots.txt')
def robots_txt():
    site_url = get_site_url()
    lines = [
        "User-agent: *",
        "Allow: /",
        "",
        "# Block POST-only inference/proxy APIs and internal config endpoint",
        *[f"Disallow: {path}" for path in ROBOTS_DISALLOW_PATHS],
        "",
        f"Sitemap: {site_url}/sitemap.xml",
        "",
    ]
    return Response("\n".join(lines), status=200, mimetype="text/plain")

@app.route('/navbar')
def navbar():
    return render_template('navbar.html')

@app.route('/footer')
def footer():
    return render_template('footer.html')

@app.route('/get-api-key')
def get_api_key():
    return jsonify({'apiKey': WEATHER_API_KEY})

@app.route('/predict', methods=['POST'])
def predict():
    if 'image' not in request.files:
        return jsonify({'error': 'No image uploaded'})
    file = request.files['image']
    img = load_img(BytesIO(file.read()), target_size=(100, 100))
    img_array = img_to_array(img) / 255.0
    img_array = np.expand_dims(img_array, axis=0)
    prediction = model.predict(img_array)
    predicted_index = np.argmax(prediction)
    confidence = round(100 * np.max(prediction), 2)
    predicted_label = inv_code[predicted_index]
    return jsonify({'label': predicted_label, 'confidence': float(confidence)})

@app.route('/get-tools', methods=['GET'])
def get_tools():
    try:
        tools = []
        for grid_out in fs.find():
            image_data = base64.b64encode(grid_out.read()).decode('utf-8')
            metadata = grid_out.metadata if grid_out.metadata else {}
            title = metadata.get('title', 'Untitled')
            description = metadata.get('description', 'No description available')
            link = metadata.get('link', '#')
            
            tools.append({
                'title': title,
                'description': description,
                'link': link,
                'image': f"data:image/jpeg;base64,{image_data}",
                'file_id': str(grid_out._id)
            })
        return jsonify({'tools': tools})
    except Exception as e:
        print(f"Error retrieving tools: {str(e)}")  # Debug log
        return jsonify({'error': f'Error retrieving tools: {e}'})

@app.route('/get-cold-storage', methods=['POST'])
def get_cold_storage():
    pincode = request.form['pincode']
    radius = int(request.form.get('radius', 10)) * 1000

    geocode_url = (
        f"https://maps.googleapis.com/maps/api/geocode/json"
        f"?address={pincode}&key={GOOGLE_MAPS_API_KEY}"
    )

    geo_res = requests.get(geocode_url).json()

    if geo_res.get('status') != "OK":
        return jsonify({
            # "error": "There is a problem.",
            "error": "You have exceeded your available API quota. Please check your billing account and add credits or upgrade your plan to continue using the service.",
            "status": geo_res.get('status')
        })

    loc = geo_res['results'][0]['geometry']['location']

    nearby_url = (
        f"https://maps.googleapis.com/maps/api/place/nearbysearch/json"
        f"?location={loc['lat']},{loc['lng']}"
        f"&radius={radius}"
        f"&keyword=cold+storage"
        f"&key={GOOGLE_MAPS_API_KEY}"
    )

    nearby_res = requests.get(nearby_url).json()
    print(nearby_res)

    cold_storage = [{
        "name": p.get('name'),
        "address": p.get('vicinity'),
        "lat": p['geometry']['location']['lat'],
        "lng": p['geometry']['location']['lng'],
        "rating": p.get('rating', 'No rating'),
        "place_id": p.get('place_id')
    } for p in nearby_res.get('results', [])]

    return jsonify({
        "cold_storage": cold_storage,
        "has_more": 'next_page_token' in nearby_res
    })


@app.route('/get_crop_info', methods=['POST'])
def get_crop_info():
    crop_name = request.get_json().get('crop')

    if not crop_name:
        return jsonify({"error": "No crop name provided"}), 400

    # Payload for Groq
    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": [
            {
                "role": "user",
                # "content": f"Provide detailed info about {crop_name}: growing conditions, care tips, issues, and harvest."
                "content": "You are an agricultural assistant. Provide accurate, practical information about crop cultivation. Organize the answer using clear headings and short paragraphs or bullet points. STRICT FORMATTING RULE: Never use tables, Markdown tables, HTML tables, or rows and columns to present information. Do not use the pipe character | to organize content. Present all information as normal text under descriptive headings, with bullet points when appropriate. Cover growing conditions, climate, soil requirements, water management, fertilizers, care tips, common diseases and pests, and harvesting when relevant. Keep the answer concise, useful, and easy for farmers to read."
            }
        ],
        "temperature": .8,
        "max_tokens": 900
    }

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {GROQ_API_KEY}'
    }

    # Groq API endpoint
    url = "https://api.groq.com/openai/v1/chat/completions"

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()

            # Extract the generated response
            text = (
                result.get('choices', [{}])[0]
                .get('message', {})
                .get('content', '')
            )

            return jsonify({"info": text})

        return jsonify({
            "error": f"API Error: {response.text}"
        }), response.status_code

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.after_request
def add_static_cache_headers(response):
    """Apply appropriate Cache-Control headers to static assets without caching HTML."""
    if response.status_code == 200 and request.path.startswith("/static/"):
        if request.path.startswith("/static/fonts/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif request.path.startswith("/static/images/"):
            response.headers["Cache-Control"] = "public, max-age=2592000"
        elif request.path.startswith(("/static/css/", "/static/js/")):
            response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@app.errorhandler(404)
def page_not_found(error):
    return render_template('404.html'), 404


if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
