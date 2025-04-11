// Replace with your OpenWeather API key
const API_KEY = '2e34c1f2ffac6685e13f7ced9233cf55';
const BASE_URL = 'https://api.openweathermap.org/data/2.5';

// DOM Elements
const cityInput = document.getElementById('cityInput');
const searchBtn = document.getElementById('searchBtn');
const errorContainer = document.getElementById('errorContainer');
const loader = document.getElementById('loader');
const currentWeather = document.getElementById('currentWeather');
const forecast = document.getElementById('forecast');

// Event Listeners
searchBtn.addEventListener('click', () => {
    const city = cityInput.value.trim();
    if (city) {
        getWeatherData(city);
    }
});

cityInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        const city = cityInput.value.trim();
        if (city) {
            getWeatherData(city);
        }
    }
});

// Fetch weather data
async function getWeatherData(city) {
    showLoader();
    hideError();

    try {
        // Format city name to handle spaces correctly
        const formattedCity = encodeURIComponent(city.trim());
        
        // Fetch current weather
        const weatherResponse = await fetch(
            `${BASE_URL}/weather?q=${formattedCity}&appid=${API_KEY}&units=metric`
        );
        
        if (!weatherResponse.ok) {
            throw new Error('City not found');
        }

        const weatherData = await weatherResponse.json();

        // Fetch air quality data using coordinates
        const airQualityResponse = await fetch(
            `https://api.openweathermap.org/data/2.5/air_pollution?lat=${weatherData.coord.lat}&lon=${weatherData.coord.lon}&appid=${API_KEY}`
        );
        const airQualityData = await airQualityResponse.json();

        // Fetch 5-day forecast
        const forecastResponse = await fetch(
            `${BASE_URL}/forecast?q=${formattedCity}&appid=${API_KEY}&units=metric`
        );
        const forecastData = await forecastResponse.json();

        updateUI(weatherData, forecastData, airQualityData);
        updateBackground(weatherData.weather[0].main);
    } catch (error) {
        console.error('Error fetching weather data:', error);
        showError();
    } finally {
        hideLoader();
    }
}

// Update UI with weather data
function updateUI(weatherData, forecastData, airQualityData) {
    // Update current weather
    document.getElementById('cityName').textContent = weatherData.name;
    const today = new Date();
    document.getElementById('currentDate').innerHTML = `
        ${today.toLocaleDateString('en-GB')}
        <br>
        <span class="day-text">${today.toLocaleDateString('en-US', { weekday: 'long' })}</span>
    `;
    document.getElementById('temperature').textContent = Math.round(weatherData.main.temp);
    document.getElementById('feelsLike').textContent = Math.round(weatherData.main.feels_like);
    document.getElementById('weatherDescription').textContent = 
        weatherData.weather[0].description.charAt(0).toUpperCase() + 
        weatherData.weather[0].description.slice(1);
    document.getElementById('humidity').textContent = weatherData.main.humidity;
    document.getElementById('windSpeed').textContent = weatherData.wind.speed;
    document.getElementById('weatherIcon').src = 
        `https://openweathermap.org/img/wn/${weatherData.weather[0].icon}@2x.png`;

    // Update sunrise and sunset times with correct timezone
    const userTimezoneOffset = new Date().getTimezoneOffset() * 60;
    const cityTimezoneOffset = weatherData.timezone;
    
    const sunriseTime = new Date((weatherData.sys.sunrise + cityTimezoneOffset + userTimezoneOffset) * 1000);
    const sunsetTime = new Date((weatherData.sys.sunset + cityTimezoneOffset + userTimezoneOffset) * 1000);
    
    document.getElementById('sunrise').textContent = sunriseTime.toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
    });
    document.getElementById('sunset').textContent = sunsetTime.toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
    });

    // Update air quality
    updateAirQuality(airQualityData);

    // Update today's 3-hour forecast
    updateTodayForecast(forecastData);

    // Update 5-day forecast
    updateFiveDayForecast(forecastData);

    // Show the weather sections
    currentWeather.style.display = 'block';
    forecast.style.display = 'block';
    
    // Hide detailed forecast section initially
    document.getElementById('detailedForecast').style.display = 'none';
}

function updateTodayForecast(forecastData) {
    const container = document.querySelector('.hourly-forecast-container');
    container.innerHTML = '';

    if (!forecastData || !forecastData.list || forecastData.list.length === 0) {
        container.innerHTML = '<p>No forecast data available</p>';
        return;
    }

    // Get all forecasts for today (next 24 hours)
    const now = new Date();
    const tomorrow = new Date(now);
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(0, 0, 0, 0);

    const todayForecasts = forecastData.list.filter(forecast => {
        const forecastTime = new Date(forecast.dt * 1000);
        return forecastTime >= now && forecastTime < tomorrow;
    });

    if (todayForecasts.length === 0) {
        container.innerHTML = '<p>No forecast data available for today</p>';
        return;
    }

    todayForecasts.forEach(forecast => {
        const forecastTime = new Date(forecast.dt * 1000);
        const time = forecastTime.toLocaleTimeString([], { 
            hour: '2-digit', 
            minute: '2-digit' 
        });

        const card = document.createElement('div');
        card.className = 'hourly-forecast-card';
        card.innerHTML = `
            <div class="time">${time}</div>
            <img src="https://openweathermap.org/img/wn/${forecast.weather[0].icon}.png" alt="Weather icon">
            <div class="temp">${Math.round(forecast.main.temp)}°C</div>
            <div class="feels-like">Feels like: ${Math.round(forecast.main.feels_like)}°C</div>
            <div class="description">${forecast.weather[0].description}</div>
            <div class="humidity">Humidity: ${forecast.main.humidity}%</div>
        `;
        container.appendChild(card);
    });
}

function updateFiveDayForecast(forecastData) {
    const container = document.querySelector('.forecast-container');
    container.innerHTML = '';

    // Get one forecast per day (excluding today)
    const dailyForecasts = forecastData.list.filter(forecast => 
        forecast.dt_txt.includes('12:00:00')
    ).slice(0, 5);

    dailyForecasts.forEach(day => {
        const forecastCard = document.createElement('div');
        forecastCard.className = 'forecast-card';
        forecastCard.innerHTML = `
            <h3>${new Date(day.dt * 1000).toLocaleDateString('en-US', { weekday: 'short' })}</h3>
            <img src="https://openweathermap.org/img/wn/${day.weather[0].icon}@2x.png" alt="Weather icon">
            <p class="temperature">${Math.round(day.main.temp)}°C</p>
            <p>${day.weather[0].description}</p>
        `;

        // Add click event listener
        forecastCard.addEventListener('click', () => {
            showDetailedForecast(day.dt, forecastData);
        });

        container.appendChild(forecastCard);
    });
}

async function showDetailedForecast(timestamp, forecastData) {
    const selectedDate = new Date(timestamp * 1000).setHours(0, 0, 0, 0);
    const detailedSection = document.getElementById('detailedForecast');
    const container = document.querySelector('.detailed-forecast-container');
    
    container.innerHTML = '';
    detailedSection.style.display = 'block';

    // Add date header
    const dateHeader = document.createElement('h3');
    const headerDate = new Date(timestamp * 1000);
    dateHeader.textContent = headerDate.toLocaleDateString('en-US', { 
        weekday: 'long',
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    });
    dateHeader.className = 'detailed-forecast-date';
    container.appendChild(dateHeader);

    // Filter forecasts for selected date
    const dayForecasts = forecastData.list.filter(forecast => {
        const forecastDate = new Date(forecast.dt * 1000).setHours(0, 0, 0, 0);
        return forecastDate === selectedDate;
    });

    dayForecasts.forEach(forecast => {
        const forecastTime = new Date(forecast.dt * 1000);
        const time = forecastTime.toLocaleTimeString([], { 
            hour: '2-digit', 
            minute: '2-digit' 
        });

        const card = document.createElement('div');
        card.className = 'detailed-forecast-card';
        card.innerHTML = `
            <div class="time">${time}</div>
            <img src="https://openweathermap.org/img/wn/${forecast.weather[0].icon}.png" alt="Weather icon">
            <div class="temp">${Math.round(forecast.main.temp)}°C</div>
            <div class="feels-like">Feels like: ${Math.round(forecast.main.feels_like)}°C</div>
            <div class="description">${forecast.weather[0].description}</div>
            <div class="humidity">Humidity: ${forecast.main.humidity}%</div>
            <div class="wind">Wind: ${forecast.wind.speed} m/s</div>
        `;
        container.appendChild(card);
    });

    // Scroll to detailed forecast section
    detailedSection.scrollIntoView({ behavior: 'smooth' });
}

// Update background based on weather
function updateBackground(weatherType) {
    document.body.className = '';
    switch (weatherType.toLowerCase()) {
        case 'clouds':
            document.body.classList.add('cloudy');
            break;
        case 'clear':
            document.body.classList.add('clear');
            break;
        case 'rain':
        case 'drizzle':
        case 'thunderstorm':
            document.body.classList.add('rain');
            break;
    }
}

// Utility functions
function showLoader() {
    loader.style.display = 'flex';
    currentWeather.style.display = 'none';
    forecast.style.display = 'none';
}

function hideLoader() {
    loader.style.display = 'none';
    currentWeather.style.display = 'block';
    forecast.style.display = 'block';
}

function showError() {
    errorContainer.style.display = 'block';
    currentWeather.style.display = 'none';
    forecast.style.display = 'none';
}

function hideError() {
    errorContainer.style.display = 'none';
}

// Add these new utility functions
function getAirQualityText(aqi) {
    switch (aqi) {
        case 1:
            return 'Good';
        case 2:
            return 'Moderate';
        case 3:
            return 'Poor';
        case 4:
            return 'Very Poor';
        case 5:
            return 'Severe';
        default:
            return 'Unknown';
    }
}

function getAirQualityClass(aqi) {
    switch (aqi) {
        case 1:
            return 'good';
        case 2:
            return 'moderate';
        case 3:
            return 'poor';
        case 4:
            return 'very-poor';
        case 5:
            return 'severe';
        default:
            return '';
    }
}

// Add this new function for updating air quality
function updateAirQuality(airQualityData) {
    const airQualityElement = document.getElementById('airQuality');
    if (airQualityData && airQualityData.list && airQualityData.list[0]) {
        const aqi = airQualityData.list[0].main.aqi;
        const airQualityText = getAirQualityText(aqi);
        
        airQualityElement.textContent = airQualityText;
        airQualityElement.className = ''; // Reset classes
        airQualityElement.classList.add(getAirQualityClass(aqi));
    } else {
        airQualityElement.textContent = 'Not available';
    }
} 