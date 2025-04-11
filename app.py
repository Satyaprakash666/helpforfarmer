from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from pymongo import MongoClient
import gridfs
import base64
import os
import numpy as np
import requests
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing.image import load_img, img_to_array
from io import BytesIO

app = Flask(__name__)
CORS(app)

# Get API key from environment variable
api_key = 'AIzaSyC6llb-ScWOz7JsTK2arAUtdx-mfCt0YVA'

# MongoDB Setup
MONGO_URI = "mongodb+srv://helpforfarmer04:Wp6ONwZ1N6VODNYB@cluster0.hhxrzes.mongodb.net/"
client = MongoClient(MONGO_URI)
db = client['help_for_farmer']
fs = gridfs.GridFS(db, collection="tools")

# Load Plant Disease Model
model = load_model('model/my_model.h5')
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

# Google Maps API Key
GOOGLE_MAPS_API_KEY = "AlzaSyYvBvArbn9Sz3SiQIMOxRSDm1X61SZp_9j"

@app.route('/')
@app.route('/home')
def home():
    return render_template('home.html')

@app.route('/tools')
def tools():
    return render_template('tools.html')

@app.route('/disease')
def disease():
    return render_template('disease.html')

@app.route('/storage')
def storage():
    return render_template('storage.html')

@app.route('/weather')
def weather():
    return render_template('weather.html')

@app.route('/ask-AI')
def ask_ai():
    return render_template('ask-AI.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/navbar')
def navbar():
    return render_template('navbar.html')

@app.route('/footer')
def footer():
    return render_template('footer.html')

# PLANT DISEASE PREDICTION
@app.route('/predict', methods=['POST'])
def predict():
    try:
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

        return jsonify({
            'label': str(predicted_label),
            'confidence': float(confidence)
        })
    except Exception as e:
        return jsonify({'error': str(e)})

# TOOL RETRIEVAL
@app.route('/get-tools', methods=['GET'])
def get_tools():
    try:
        tools = []
        for grid_out in fs.find():
            image_data = base64.b64encode(grid_out.read()).decode('utf-8')
            title = grid_out.metadata.get('title') if grid_out.metadata else 'Untitled'
            description = grid_out.metadata.get('description') if grid_out.metadata else 'No description available'
            tools.append({
                'title': title,
                'description': description,
                'image': f"data:image/jpeg;base64,{image_data}",
                'file_id': str(grid_out._id)
            })
        return jsonify({'tools': tools})
    except Exception as e:
        return jsonify({'error': f'Error retrieving tools: {e}'})

# COLD STORAGE LOCATOR
@app.route('/get-cold-storage', methods=['POST'])
def get_cold_storage():
    pincode = request.form['pincode']
    radius = request.form.get('radius', 10)  # Default to 10km
    try:
        radius = int(radius)
        if radius < 1:
            radius = 10
        elif radius > 100:
            radius = 100
    except (ValueError, TypeError):
        radius = 10
        
    radius_meters = radius * 1000
    geocode_url = f"https://maps.gomaps.pro/maps/api/geocode/json?address={pincode}&key={GOOGLE_MAPS_API_KEY}"
    geo_res = requests.get(geocode_url).json()

    if not geo_res.get('results', []):
        return jsonify({"error": "Invalid PIN code"})

    location = geo_res['results'][0]['geometry']['location']
    lat, lng = location['lat'], location['lng']
    
    nearby_search_url = (
        f"https://maps.gomaps.pro/maps/api/place/nearbysearch/json?"
        f"location={lat},{lng}&radius={radius_meters}&keyword=cold+storage&key={GOOGLE_MAPS_API_KEY}"
    )
    
    nearby_res = requests.get(nearby_search_url).json()
    
    if not nearby_res.get('results', []):
        return jsonify({"error": f"No cold storage facilities found within {radius}km of this location"})
    
    cold_storage = []
    for place in nearby_res.get('results', [])[:20]:
        if 'geometry' in place:
            cold_storage.append({
                "name": place.get('name', 'Unnamed Location'),
                "address": place.get('vicinity', 'Address not available'),
                "lat": place['geometry']['location']['lat'],
                "lng": place['geometry']['location']['lng'],
                "rating": place.get('rating', 'No rating'),
                "place_id": place.get('place_id', '')
            })
    
    next_page_token = nearby_res.get('next_page_token')
    
    return jsonify({
        "cold_storage": cold_storage,
        "has_more": next_page_token is not None
    })

@app.route('/get_crop_info', methods=['POST'])
def get_crop_info():
    try:
        data = request.get_json()
        crop_name = data.get('crop')
        
        if not crop_name:
            return jsonify({"error": "No crop name provided"}), 400

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
        prompt = f"You are a helpful agricultural assistant. Provide detailed but concise information about crops and plants. Provide information about {crop_name} including growing conditions, care tips, common issues, and harvest time. Format your response in a readable way."
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }]
        }
        headers = {'Content-Type': 'application/json'}
        response = requests.post(url, headers=headers, json=payload)

        if response.status_code == 200:
            response_json = response.json()
            crop_info = response_json.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
            if not crop_info:
                return jsonify({"error": "Received empty response from AI service"}), 500
            return jsonify({"info": crop_info})
        else:
            error_message = response.json().get('error', {}).get('message', 'Unknown error')
            if response.status_code == 429:
                return jsonify({"error": "API rate limit exceeded. Please try again later."}), 429
            elif response.status_code in (401, 403):
                return jsonify({"error": "Your Gemini API key is invalid. Please check your API key."}), 401
            else:
                return jsonify({"error": f"Error calling AI service: {error_message}"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='localhost', debug=True, port=5000)
