const chatArea = document.getElementById('chat-area');
const magicBtn = document.getElementById('trigger-magic-btn');
const statusBtn = document.getElementById('check-status-btn');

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

// Hackathon Button Logic (Simulates process advancement)
magicBtn.addEventListener('click', async () => {
    try {
        const res = await fetch(`${API_URL}/mock-trigger`, { method: 'POST' });
        const data = await res.json();

        if (data.message) {
            addMessage(`[Demo] ⚙️ ${data.message}`, true);
        } else if (data.error) {
            addMessage(`[Demo Error] ⚠️ ${data.error}`, true);
        }
    } catch (e) {
        addMessage(`[Demo Error] ⚠️ Backend server is off or inaccessible.`, true);
    }
});

// User Button Logic (Check coach status)
statusBtn.addEventListener('click', async () => {
    const originalText = statusBtn.innerHTML;
    statusBtn.innerHTML = '<span class="icon">⏳</span> Verifying corporate signatures...';
    statusBtn.disabled = true;

    try {
        const res = await fetch(`${API_URL}/check-status`);
        const data = await res.json();

        if (data.error) {
            addMessage(`Ups, technical problem: ${data.error}`);
        } else if (data.nuevos_mensajes && data.message) {
            // The LLM returns the Coach's message
            addMessage(data.message);
        } else {
            addMessage("No updates from HR for the moment. Keep preparing yourself!");
        }
    } catch (e) {
        addMessage("Sorry, the connection with the companies was interrupted. Try again.");
    } finally {
        statusBtn.innerHTML = originalText;
        statusBtn.disabled = false;
    }
});
