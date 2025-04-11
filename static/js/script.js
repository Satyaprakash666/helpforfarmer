document.getElementById('predict-button').addEventListener('click', () => {
  const selectedSymptoms = Array.from(document.querySelectorAll('input[name="symptom"]:checked'))
    .map(input => input.value);
  alert(`Selected Symptoms: ${selectedSymptoms.join(', ')}`);
});
  
document.getElementById('search-button').addEventListener('click', () => {
  const searchTerm = document.getElementById('disease-search').value;
  alert(`Searching for: ${searchTerm}`);
});
  
function redirectToPage(url) {
    console.log("redirectToPage called with URL:", url);
    
    // Add a click animation
    const element = event.currentTarget;
    console.log("Clicked element:", element);
    
    // Check if it's a card or a navbar button
    if (element.classList.contains('card')) {
        console.log("Adding card-clicked class");
        element.classList.add('card-clicked');
    } else if (element.classList.contains('button-nav')) {
        console.log("Adding button-clicked class");
        element.classList.add('button-clicked');
    }
    
    // Redirect after a short delay to allow the animation to play
    setTimeout(() => {
        console.log("Redirecting to:", url);
        window.location.href = url;
    }, 200);
}

// Add hover effects to all cards
document.addEventListener('DOMContentLoaded', function() {
    console.log("DOMContentLoaded event fired");
    
    // Add effects to cards
    const cards = document.querySelectorAll('.card');
    console.log("Found cards:", cards.length);
    
    cards.forEach(card => {
        // Add hover effect
        card.addEventListener('mouseenter', function() {
            this.classList.add('card-hover');
        });
        
        card.addEventListener('mouseleave', function() {
            this.classList.remove('card-hover');
        });
        
        // Add keyboard accessibility
        card.setAttribute('tabindex', '0');
        card.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                const url = this.getAttribute('onclick').match(/'([^']+)'/)[1];
                redirectToPage(url);
            }
        });
    });
    
    // Add effects to navbar buttons
    const navButtons = document.querySelectorAll('.button-nav');
    console.log("Found navbar buttons:", navButtons.length);
    
    navButtons.forEach(button => {
        // Add keyboard accessibility
        button.setAttribute('tabindex', '0');
        button.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                const url = this.getAttribute('onclick').match(/'([^']+)'/)[1];
                redirectToPage(url);
            }
        });
    });
});
