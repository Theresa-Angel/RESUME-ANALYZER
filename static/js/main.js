document.addEventListener('DOMContentLoaded', () => {
    // Initialize Theme
    initTheme();

    // Route-specific Initialization
    if (document.getElementById('upload-form')) {
        initUploadForm();
    }
    
    if (document.getElementById('ats-score-dashboard')) {
        initResultsDashboard();
    }
});

/* --- Theme Management --- */
function initTheme() {
    const themeToggle = document.getElementById('theme-toggle');
    if (!themeToggle) return;

    const currentTheme = localStorage.getItem('theme') || 'dark';
    document.documentElement.setAttribute('data-theme', currentTheme);
    updateThemeIcon(currentTheme);

    themeToggle.addEventListener('click', () => {
        const theme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('theme', theme);
        updateThemeIcon(theme);
    });
}

function updateThemeIcon(theme) {
    const btn = document.getElementById('theme-toggle');
    if (!btn) return;
    
    if (theme === 'light') {
        btn.innerHTML = `
            <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364-6.364l-.707.707M6.343 17.657l-.707.707m0-12.728l.707.707m11.314 11.314l.707.707M12 7a5 5 0 100 10 5 5 0 000-10z" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
            </svg>
        `;
    } else {
        btn.innerHTML = `
            <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" fill="currentColor"/>
            </svg>
        `;
    }
}

/* --- Drag and Drop + Upload Form Logic --- */
function initUploadForm() {
    const form = document.getElementById('upload-form');
    const uploadZone = document.getElementById('upload-zone');
    const fileInput = document.getElementById('resume-file');
    const submitBtn = document.getElementById('submit-btn');
    const progressContainer = document.getElementById('progress-container');
    const progressBarFill = document.getElementById('progress-bar-fill');
    const progressPercent = document.getElementById('progress-percent');
    
    const scannerOverlay = document.getElementById('scanner-overlay');
    const scannerSubtext = document.getElementById('scanner-subtext');
    
    let selectedFile = null;

    // Loading status texts for scanning experience
    const loadingTexts = [
        "Uploading resume file...",
        "Parsing document structure...",
        "Extracting layout and sections...",
        "Verifying technical skills database...",
        "Contacting Gemini AI Analysis...",
        "Matching resume against Job Description...",
        "Analyzing skill gaps...",
        "Generating professional recommendations...",
        "Calculating ATS compatibility score...",
        "Structuring final review report..."
    ];
    
    let loadingIndex = 0;
    let loadingInterval = null;

    function startScannerAnimations() {
        scannerOverlay.classList.add('active');
        loadingIndex = 0;
        scannerSubtext.textContent = loadingTexts[0];
        
        loadingInterval = setInterval(() => {
            loadingIndex = (loadingIndex + 1) % loadingTexts.length;
            scannerSubtext.textContent = loadingTexts[loadingIndex];
        }, 2200);
    }

    function stopScannerAnimations() {
        clearInterval(loadingInterval);
        scannerOverlay.classList.remove('active');
    }

    // Trigger File Input Click
    uploadZone.addEventListener('click', () => {
        fileInput.click();
    });

    // Drag-over highlights
    ['dragenter', 'dragover'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadZone.classList.add('dragover');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadZone.classList.remove('dragover');
        }, false);
    });

    // Handle File Drop
    uploadZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length) {
            handleFileSelection(files[0]);
        }
    });

    // Handle File Select via click
    fileInput.addEventListener('change', (e) => {
        if (fileInput.files.length) {
            handleFileSelection(fileInput.files[0]);
        }
    });

    // File selection validation
    function handleFileSelection(file) {
        const ext = file.name.split('.').pop().toLowerCase();
        const allowedExts = ['pdf', 'docx'];
        const maxSize = 10 * 1024 * 1024; // 10MB

        if (!allowedExts.includes(ext)) {
            showToast("Invalid file type. Please upload a PDF or DOCX file.");
            return;
        }

        if (file.size > maxSize) {
            showToast("File size too large. Maximum size is 10MB.");
            return;
        }

        selectedFile = file;
        submitBtn.disabled = false;
        
        // Show file details in upload zone
        uploadZone.innerHTML = `
            <div class="upload-icon" style="background: rgba(16, 185, 129, 0.1); color: var(--success);">
                <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/>
                </svg>
            </div>
            <h3 style="color: var(--success);">File Selected!</h3>
            <p style="font-weight: 600; font-size: 1rem;">${file.name}</p>
            <p class="file-specs">${(file.size / 1024).toFixed(1)} KB (Click or drag another file to replace)</p>
        `;
    }

    // Form Submit handling (AJAX upload with progress)
    form.addEventListener('submit', (e) => {
        e.preventDefault();
        if (!selectedFile) return;

        const formData = new FormData();
        formData.append('resume', selectedFile);
        
        const jdText = document.getElementById('job-description').value.trim();
        formData.append('job_description', jdText);

        progressContainer.style.display = 'block';
        submitBtn.disabled = true;

        const xhr = new XMLHttpRequest();
        xhr.open('POST', '/analyze', true);

        // Upload progress listener
        xhr.upload.onprogress = (event) => {
            if (event.lengthComputable) {
                const percentComplete = Math.round((event.loaded / event.total) * 100);
                progressBarFill.style.width = percentComplete + '%';
                progressPercent.textContent = percentComplete + '%';
                
                if (percentComplete === 100) {
                    startScannerAnimations();
                }
            }
        };

        xhr.onload = function() {
            stopScannerAnimations();
            
            if (xhr.status === 200) {
                try {
                    const response = JSON.parse(xhr.responseText);
                    window.location.href = '/result';
                } catch(e) {
                    showToast("Failed to process analyzer response.");
                    resetUploadZone();
                }
            } else {
                let errorMsg = "An error occurred during parsing.";
                try {
                    const response = JSON.parse(xhr.responseText);
                    if (response.error) errorMsg = response.error;
                } catch(e) {}
                
                showToast(errorMsg);
                resetUploadZone();
            }
        };

        xhr.onerror = function() {
            stopScannerAnimations();
            showToast("Network connection failure. Please try again.");
            resetUploadZone();
        };

        xhr.send(formData);
    });

    function resetUploadZone() {
        selectedFile = null;
        submitBtn.disabled = true;
        progressContainer.style.display = 'none';
        progressBarFill.style.width = '0%';
        progressPercent.textContent = '0%';
        
        uploadZone.innerHTML = `
            <div class="upload-icon">
                <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path d="M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96zM14 13v4h-4v-4H7l5-5 5 5h-3z"/>
                </svg>
            </div>
            <h3>Drag & Drop Resume</h3>
            <p>Support PDF and DOCX files up to 10MB</p>
            <button type="button" class="upload-btn">Browse Files</button>
            <span class="file-specs">Strictly PDF and DOCX format</span>
        `;
    }
}

/* --- Results Dashboard Animations --- */
function initResultsDashboard() {
    const scoreContainer = document.getElementById('ats-score-dashboard');
    if (!scoreContainer) return;

    const targetScore = parseInt(scoreContainer.getAttribute('data-score')) || 0;
    const completenessVal = parseInt(document.getElementById('completeness-fill').getAttribute('data-val')) || 0;
    const readabilityVal = parseInt(document.getElementById('readability-fill').getAttribute('data-val')) || 0;
    const skillMatchVal = parseInt(document.getElementById('skill-match-fill').getAttribute('data-val')) || 0;

    // 1. Circular Chart Animation
    const circleFill = document.querySelector('.circle-fill');
    if (circleFill) {
        // Circumference is 502 (~ 2 * PI * r(r=80))
        const offset = 502 - (502 * targetScore / 100);
        setTimeout(() => {
            circleFill.style.strokeDashoffset = offset;
        }, 200);
    }

    // 2. Bar Stats Animations
    setTimeout(() => {
        const complBar = document.getElementById('completeness-fill');
        if (complBar) complBar.style.width = completenessVal + '%';

        const readBar = document.getElementById('readability-fill');
        if (readBar) readBar.style.width = readabilityVal + '%';

        const skillBar = document.getElementById('skill-match-fill');
        if (skillBar) skillBar.style.width = skillMatchVal + '%';
    }, 450);
}

/* --- Global Toast Message Service --- */
function showToast(message, type = "error") {
    let toast = document.getElementById('global-toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'global-toast';
        toast.className = 'toast';
        document.body.appendChild(toast);
    }
    
    // Set text and class
    toast.textContent = message;
    if (type === "success") {
        toast.className = 'toast success active';
    } else {
        toast.className = 'toast active';
    }
    
    // Auto hide after 4 seconds
    setTimeout(() => {
        toast.classList.remove('active');
    }, 4000);
}
