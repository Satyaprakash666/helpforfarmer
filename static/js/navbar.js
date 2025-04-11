// Immediately log that the script is loaded
console.log('navbar.js loaded');

// Function to handle page navigation
function redirectToPage(url) {
    console.log('Redirecting to:', url);
    // Update browser URL without reloading
    window.history.pushState({}, '', url);
    
    // Add headers to ensure proper response
    const headers = new Headers({
        'Accept': 'text/html',
        'Content-Type': 'text/html'
    });
    
    fetch(url, {
        method: 'GET',
        headers: headers,
        credentials: 'same-origin'  // Include cookies if any
    })
    .then(response => {
        console.log('Response status:', response.status);
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.text();
    })
    .then(html => {
        console.log('Received HTML response');
        // Create a temporary div to parse the HTML
        const tempDiv = document.createElement('div');
        tempDiv.innerHTML = html;
        
        // Get the main content container
        const mainContainer = document.querySelector('.container');
        
        if (mainContainer) {
            // Find the new content in the fetched HTML
            const newContent = tempDiv.querySelector('.container');
            if (newContent) {
                console.log('Updating content');
                // Replace the content
                mainContainer.innerHTML = newContent.innerHTML;
                
                // Re-initialize any page-specific scripts
                if (url.includes('/tools')) {
                    console.log('Initializing tools page');
                    // Initialize tools page
                    if (typeof loadTools === 'function') {
                        loadTools();
                    }
                } else if (url.includes('/disease')) {
                    console.log('Initializing disease page');
                    // Initialize disease page
                    if (typeof initDiseasePage === 'function') {
                        initDiseasePage();
                    }
                }
                
                // Re-initialize the navbar and footer
                loadNavbar();
                loadFooter();
            } else {
                console.error('New content not found in fetched HTML');
            }
        } else {
            console.error('Main container not found in current page');
        }
    })
    .catch(error => {
        console.error('Error loading page:', error);
        // If fetch fails, do a regular navigation
        window.location.href = url;
    });
}

// Function to load navbar HTML
function loadNavbar() {
    console.log('Loading navbar HTML');
    fetch("http://127.0.0.1:5000/navbar")
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.text();
        })
        .then(data => {
            console.log('Navbar HTML received');
            const navbarPlaceholder = document.getElementById("navbar-placeholder");
            if (!navbarPlaceholder) {
                console.error('Navbar placeholder not found');
                return;
            }
            navbarPlaceholder.innerHTML = data;
            console.log('Navbar HTML loaded, initializing dropdown');
            // Initialize dropdown after navbar is loaded
            initDropdown();
            // Add event listeners for navbar buttons
            setupNavButtons();
        })
        .catch(error => console.error("Error loading the navbar:", error));
}

// Function to setup navigation buttons
function setupNavButtons() {
    console.log('Setting up navigation buttons');
    const navButtons = document.querySelectorAll('.button-nav');
    console.log('Found buttons:', navButtons.length);
    
    navButtons.forEach(button => {
        // Remove any existing click listeners
        const newButton = button.cloneNode(true);
        button.parentNode.replaceChild(newButton, button);
        
        newButton.addEventListener('click', function(e) {
            e.preventDefault();
            const url = this.getAttribute('href');
            console.log('Button clicked, URL:', url);
            if (url) {
                // Use window.location.href for full page reload
                window.location.href = 'http://127.0.0.1:5000' + url;
            } else {
                console.error('No URL found for button');
            }
        });
    });
}

// Function to load footer HTML
function loadFooter() {
    console.log('Loading footer HTML');
    fetch("http://127.0.0.1:5000/footer")
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.text();
        })
        .then(data => {
            const footerPlaceholder = document.getElementById("footer-placeholder");
            if (footerPlaceholder) {
                footerPlaceholder.innerHTML = data;
                console.log('Footer HTML loaded');
            } else {
                console.error('Footer placeholder not found');
            }
        })
        .catch(error => console.error("Error loading the footer:", error));
}

// Function to initialize the dropdown
function initDropdown() {
    console.log('Initializing dropdown');
    
    // Get the account button and dropdown elements
    const accountButton = document.getElementById('account-button');
    const dropdown = document.getElementById('account-dropdown');
    const logoutButton = document.querySelector('.logout-button');
    
    console.log('Account button found:', accountButton);
    console.log('Dropdown found:', dropdown);
    
    if (!accountButton || !dropdown) {
        console.error('Account button or dropdown not found');
        return;
    }
    
    console.log('Account button and dropdown found');
    
    // Toggle dropdown on button click
    accountButton.addEventListener('click', function(e) {
        console.log('Account button clicked');
        e.stopPropagation();
        dropdown.classList.toggle('show');
        console.log('Dropdown show class toggled:', dropdown.classList.contains('show'));
    });
    
    // Close dropdown when clicking outside
    document.addEventListener('click', function(e) {
        if (!dropdown.contains(e.target) && !accountButton.contains(e.target)) {
            dropdown.classList.remove('show');
            console.log('Dropdown closed - clicked outside');
        }
    });
    
    // Prevent dropdown from closing when clicking inside
    dropdown.addEventListener('click', function(e) {
        e.stopPropagation();
    });
    
    // Handle logout button click
    if (logoutButton) {
        logoutButton.addEventListener('click', function() {
            console.log('Logout button clicked');
            dropdown.classList.remove('show');
            // Add logout logic here
        });
    }
    
    console.log('Navbar dropdown initialized');
}

// Initialize when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
    console.log('DOM content loaded');
    loadNavbar();
    loadFooter();
});

// Also try to initialize when window loads
window.addEventListener('load', () => {
    console.log('Window loaded');
    // If navbar is already loaded, initialize dropdown
    if (document.getElementById('account-button') && document.getElementById('account-dropdown')) {
        initDropdown();
    }
}); 