const chatArea = document.getElementById('chat-area');

// Change this if you deploy the backend on Render / Railway
const API_URL = 'http://127.0.0.1:8000/api';

function addMessage(text, isSystem = false) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message animate-entry shadow-smooth ${isSystem ? 'system-message' : 'ai-message'}`;

    // Convert line breaks to br
    msgDiv.innerHTML = text.replace(/\n/g, '<br>');

    chatArea.appendChild(msgDiv);
    chatArea.scrollTop = chatArea.scrollHeight; // Auto scroll
}

let isChecking = false;
let isFirstLoad = true;

// Logic to check AI Coach status automatically
async function fetchCoachStatus() {
    if (isChecking) return;
    isChecking = true;

    if (isFirstLoad) {
        addMessage('<span class="icon">⏳</span> Verifying updates with corporate servers...', true);
    } else {
        addMessage('<span class="icon">🔔</span> <i>New HR activity detected! AI Coach analyzing...</i>', true);
    }

    try {
        const res = await fetch(`${API_URL}/check-status`);
        const data = await res.json();

        if (data.error) {
            addMessage(`Ups, technical problem: ${data.error}`, true);
        } else if (data.new_messages && data.message) {
            // The LLM returns the Coach's message
            addMessage(data.message);
        } else {
            // Only show the "No updates" fallback if this was their very first explicit load
            if (isFirstLoad) {
                addMessage("No updates from HR for the moment. Stay here or return later!", true);
            }
        }
    } catch (e) {
        if (isFirstLoad) addMessage("Connection with companies was interrupted.", true);
        console.error("Coach fetch error:", e);
    } finally {
        isChecking = false;
        isFirstLoad = false;
    }
}

// Silent Background Poller for the Coach Interface
async function pollForNewUpdates() {
    // Only poll if the AI isn't currently generating a response
    if (isChecking) return;
    
    try {
        const res = await fetch(`${API_URL}/has-updates`);
        const data = await res.json();
        
        // If the polling detects a new unread HR update in the database
        if (data.has_updates) {
            // Automatically trigger the AI Coach to read it and speak dynamically!
            fetchCoachStatus();
        }
    } catch (e) {
        console.error("Silent polling failed:", e);
    }
}

// Check for new DB mutations silently every 12 seconds while the user lingers on the page
setInterval(pollForNewUpdates, 12000);

// Execute the first fetch immediately when the page loads
window.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => {
        fetchCoachStatus();
    }, 800); // 800ms delay to make it fluid with the DOM load animation
});
