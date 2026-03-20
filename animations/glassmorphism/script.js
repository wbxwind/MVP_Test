document.addEventListener('DOMContentLoaded', () => {
    // ── Card Tilt Effect ────────────────────────────────────
    // (Used if any cards are present in the new layout, 
    // though the main views are now persistent panels)
    const cards = document.querySelectorAll('.card');
    cards.forEach(card => {
        card.addEventListener('mousemove', (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;
            const rotateX = ((y - centerY) / centerY) * -10;
            const rotateY = ((x - centerX) / centerX) * 10;

            card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale(1.02)`;
        });

        card.addEventListener('mouseleave', () => {
            card.style.transform = 'perspective(1000px) rotateX(0) rotateY(0) scale(1)';
        });
    });

    // Handle smooth scrolling for chat history
    const chatHistory = document.getElementById('chat-history');
    if (chatHistory) {
        const observer = new MutationObserver(() => {
            chatHistory.scrollTop = chatHistory.scrollHeight;
        });
        observer.observe(chatHistory, { childList: true });
    }
});