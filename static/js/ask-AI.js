document.addEventListener('DOMContentLoaded', function() {
  // DOM Elements
  const cropSearchForm = document.getElementById('crop-search-form');
  const cropNameInput = document.getElementById('crop-name');
  const searchBtn = document.getElementById('search-btn');
  const loadingContainer = document.getElementById('loading-container');
  const resultContainer = document.getElementById('result-container');
  const resultContent = document.getElementById('result-content');
  const resultTitle = document.getElementById('result-title');
  const printBtn = document.getElementById('print-btn');
  const popularTags = document.querySelectorAll('.tag');

  // Handle form submission
  cropSearchForm.addEventListener('submit', async function(e) {
    e.preventDefault();
    
    const cropName = cropNameInput.value.trim();
    if (!cropName) return;
    
    searchCrop(cropName);
  });

  // Handle popular tag clicks
  popularTags.forEach(tag => {
    tag.addEventListener('click', function() {
      const cropName = this.getAttribute('data-crop');
      cropNameInput.value = cropName;
      searchCrop(cropName);
    });
  });

  // Handle print button
  printBtn.addEventListener('click', function() {
    window.print();
  });

  // Main search function
  async function searchCrop(cropName) {
    // Show loading spinner
    loadingContainer.style.display = 'block';
    resultContainer.style.display = 'none';
    
    try {
      // Call the backend API to get crop information
      const response = await fetchCropInformation(cropName);
      
      // Update result title
      resultTitle.textContent = `${cropName} Information`;
      
      // Display the results
      displayResults(response);
      
      // Scroll to results
      resultContainer.scrollIntoView({ behavior: 'smooth' });
    } catch (error) {
      console.error('Error fetching crop information:', error);
      displayError('Failed to fetch crop information. Please try again later.');
    } finally {
      // Hide loading spinner
      loadingContainer.style.display = 'none';
    }
  }

  // Function to fetch crop information from the backend
  async function fetchCropInformation(cropName) {
    try {
      const response = await fetch('/get_crop_info', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ crop: cropName }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || 'Failed to fetch crop information');
      }

      const data = await response.json();
      return {
        cropName: cropName,
        info: data.info
      };
    } catch (error) {
      console.error('Error fetching crop information:', error);
      throw error;
    }
  }

  // Function to parse markdown to HTML
  function parseMarkdown(text) {
    // First handle headers (before other replacements to avoid conflicts)
    // Handle h1 headers (# Header)
    text = text.replace(/^# (.+)$/gm, '<h1>$1</h1>');
    
    // Handle h2 headers (## Header)
    text = text.replace(/^## (.+)$/gm, '<h2>$1</h2>');
    
    // Handle h3 headers (### Header)
    text = text.replace(/^### (.+)$/gm, '<h3>$1</h3>');
    
    // Handle h4 headers (#### Header)
    text = text.replace(/^#### (.+)$/gm, '<h4>$1</h4>');
    
    // Replace bold text (surrounded by **)
    text = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Replace italic text (surrounded by single *)
    text = text.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    
    // Replace bullet points (* at beginning of line)
    text = text.replace(/^\s*\*\s+(.+)$/gm, '<li>$1</li>');
    
    // Wrap lists in ul tags
    text = text.replace(/<li>(.+)<\/li>(\s*<li>(.+)<\/li>)+/g, function(match) {
      return '<ul>' + match + '</ul>';
    });
    
    // Replace paragraphs (two newlines)
    text = text.replace(/\n\n/g, '</p><p>');
    
    // Replace single newlines with breaks
    text = text.replace(/\n/g, '<br>');
    
    // Wrap in paragraph tags if not already a header or paragraph
    if (!text.startsWith('<h') && !text.startsWith('<p>')) {
      text = '<p>' + text + '</p>';
    }
    
    return text;
  }

  // Function to display the results
  function displayResults(data) {
    const parsedContent = parseMarkdown(data.info);
    resultContent.innerHTML = parsedContent;
    resultContainer.style.display = 'block';
  }

  // Function to display error messages
  function displayError(message) {
    resultContent.innerHTML = `
      <div class="error-message">
        <p>${message}</p>
      </div>
    `;
    
    resultContainer.style.display = 'block';
  }
});

