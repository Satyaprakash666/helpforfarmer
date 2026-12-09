const rootUrl = '';

console.log('navbar.js loaded');

function redirectToPage(url) {
    console.log('Redirecting to:', url);
    window.history.pushState({}, '', url);
    
    const headers = new Headers({
        'Accept': 'text/html',
        'Content-Type': 'text/html'
    });
    
    fetch(url, {
        method: 'GET',
        headers: headers,
        credentials: 'same-origin'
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
        const tempDiv = document.createElement('div');
        tempDiv.innerHTML = html;
        
        const mainContainer = document.querySelector('.container');
        
        if (mainContainer) {
            const newContent = tempDiv.querySelector('.container');
            if (newContent) {
                console.log('Updating content');
                mainContainer.innerHTML = newContent.innerHTML;
                
                if (url.includes('/tools')) {
                    console.log('Initializing tools page');
                    if (typeof loadTools === 'function') {
                        loadTools();
                    }
                } else if (url.includes('/disease')) {
                    console.log('Initializing disease page');
                    if (typeof initDiseasePage === 'function') {
                        initDiseasePage();
                    }
                }
                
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
        window.location.href = url;
    });
}

let navGlobalListenersBound = false;

function setMobileNavState(isOpen) {
    const nav = document.querySelector('nav.site-nav, nav:not(.breadcrumb-nav)');
    const toggle = nav ? nav.querySelector('.nav-toggle') : null;
    if (!nav || !toggle) {
        return;
    }
    nav.classList.toggle('is-open', isOpen);
    toggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
}

function setupMobileNav() {
    const nav = document.querySelector('nav.site-nav, nav:not(.breadcrumb-nav)');
    const toggle = nav ? nav.querySelector('.nav-toggle') : null;
    const navLinks = nav ? nav.querySelector('#primary-nav-links, .nav-links') : null;

    if (!nav || !toggle || !navLinks) {
        return;
    }

    if (toggle.dataset.mobileNavBound !== 'true') {
        toggle.dataset.mobileNavBound = 'true';
        toggle.addEventListener('click', function () {
            const isCurrentlyOpen = nav.classList.contains('is-open');
            setMobileNavState(!isCurrentlyOpen);
        });
    }

    if (!navGlobalListenersBound) {
        navGlobalListenersBound = true;

        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') {
                const activeNav = document.querySelector('nav.site-nav.is-open');
                if (activeNav) {
                    const activeToggle = activeNav.querySelector('.nav-toggle');
                    setMobileNavState(false);
                    if (activeToggle) {
                        activeToggle.focus();
                    }
                }
            }
        });

        document.addEventListener('click', function (e) {
            const activeNav = document.querySelector('nav.site-nav.is-open');
            if (activeNav && !activeNav.contains(e.target)) {
                setMobileNavState(false);
            }
        });

        window.addEventListener('resize', function () {
            if (window.innerWidth > 960) {
                setMobileNavState(false);
            }
        });
    }
}

// Function to load navbar HTML
function loadNavbar() {
    const navbarPlaceholder = document.getElementById("navbar-placeholder");
    if (!navbarPlaceholder) {
        console.error('Navbar placeholder not found');
        return;
    }
    if (navbarPlaceholder.children.length > 0) {
        setupNavButtons();
        setupMobileNav();
        return;
    }
    console.log('Loading navbar HTML');
    fetch(`${rootUrl}/navbar`)
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.text();
        })
        .then(data => {
            console.log('Navbar HTML received');
            navbarPlaceholder.innerHTML = data;
            console.log('Navbar HTML loaded');
            setupNavButtons();
            setupMobileNav();
        })
        .catch(error => console.error("Error loading the navbar:", error));
}

function setupNavButtons() {
    console.log('Setting up navigation buttons');
    const navButtons = document.querySelectorAll('.button-nav');
    console.log('Found buttons:', navButtons.length);
    
    navButtons.forEach(button => {
        const newButton = button.cloneNode(true);
        button.parentNode.replaceChild(newButton, button);
        
        newButton.addEventListener('click', function(e) {
            e.preventDefault();
            setMobileNavState(false);
            const url = this.getAttribute('href');
            console.log('Button clicked, URL:', url);
            if (url) {
                window.location.href = `${rootUrl}` + url;
            } else {
                console.error('No URL found for button');
            }
        });
    });
}

function loadFooter() {
    const footerPlaceholder = document.getElementById("footer-placeholder");
    if (!footerPlaceholder) {
        console.error('Footer placeholder not found');
        return;
    }
    if (footerPlaceholder.children.length > 0) {
        return;
    }
    console.log('Loading footer HTML');
    fetch(`${rootUrl}/footer`)
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.text();
        })
        .then(data => {
            footerPlaceholder.innerHTML = data;
            console.log('Footer HTML loaded');
        })
        .catch(error => console.error("Error loading the footer:", error));
}

document.addEventListener("DOMContentLoaded", () => {
    console.log('DOM content loaded');
    loadNavbar();
    loadFooter();
});
