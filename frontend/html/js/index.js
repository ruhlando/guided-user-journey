/**
 * Document Chatbot - Floating Widget Version
 * Handles all chat logic, API communication, UI interactions and widget toggle
 */

// === Configuration ===
const CONFIG = {
    // Replace with your actual REST API endpoint
    API_URL: "https://etas.dev-depot.de/api/chat",
    //API_URL: "http://localhost:8001/chat",
    // Default thread identifier for conversation continuity
    THREAD_ID: "string",
    
    // API request timeout in milliseconds
    TIMEOUT: 30000,
    
    // Maximum message length
    MAX_MESSAGE_LENGTH: 2000,
    
    // Auto-scroll behavior
    AUTO_SCROLL: true,
    
    // Show welcome message on widget open
    SHOW_WELCOME: true
};

// === State Management ===
const state = {
    messages: [],
    isProcessing: false,
    isWidgetOpen: false,
    welcomeShown: false,
    threadId: null
};

// === DOM Elements ===
const elements = {
    chatWidget: null,
    chatWindow: null,
    chatForm: null,
    chatInput: null,
    sendBtn: null,
    loadingIndicator: null,
    toggleBtn: null,
    closeBtn: null
};

/**
 * Initialize the application when DOM is ready
 */
document.addEventListener('DOMContentLoaded', function() {
    initializeElements();
    initializeThreadId();
    initializeEventListeners();
});

/**
 * Cache DOM elements for better performance
 */
function initializeElements() {
    elements.chatWidget = document.getElementById('chatWidget');
    elements.chatWindow = document.getElementById('chatWindow');
    elements.chatForm = document.getElementById('chatForm');
    elements.chatInput = document.getElementById('chatInput');
    elements.sendBtn = document.getElementById('sendBtn');
    elements.loadingIndicator = document.getElementById('loadingIndicator');
    elements.toggleBtn = document.getElementById('chatToggleBtn');
    elements.closeBtn = document.getElementById('chatCloseBtn');
}

/**
 * Ensure a persistent thread id exists for the visitor
 */
function initializeThreadId() {
    const cookieThreadId = getCookie('chatThreadId');
    if (cookieThreadId) {
        state.threadId = cookieThreadId;
        return;
    }

    const generatedThreadId = generateThreadId();
    state.threadId = generatedThreadId;
    setCookie('chatThreadId', generatedThreadId, 30);
}

/**
 * Set up all event listeners
 */
function initializeEventListeners() {
    // Toggle button to open chat widget
    elements.toggleBtn.addEventListener('click', openChatWidget);
    
    // Close button to close chat widget
    elements.closeBtn.addEventListener('click', closeChatWidget);
    
    // Form submission with preventDefault to avoid page reload
    elements.chatForm.addEventListener('submit', handleFormSubmit);
    
    // Auto-resize textarea on input
    elements.chatInput.addEventListener('input', autoResizeTextarea);
    
    // Enter key to send (Shift+Enter for new line)
    elements.chatInput.addEventListener('keydown', handleKeyPress);
    
    // Close widget when clicking outside (optional)
    // document.addEventListener('click', handleOutsideClick);
}

/**
 * Open the chat widget
 */
function openChatWidget() {
    state.isWidgetOpen = true;
    elements.chatWidget.classList.add('active');
    elements.toggleBtn.classList.add('hidden');
    
    // Show welcome message on first open
    if (CONFIG.SHOW_WELCOME && !state.welcomeShown) {
        displayWelcomeMessage();
        state.welcomeShown = true;
    }
    
    // Focus input field
    setTimeout(() => {
        elements.chatInput.focus();
    }, 300);
}

/**
 * Close the chat widget
 */
function closeChatWidget() {
    state.isWidgetOpen = false;
    elements.chatWidget.classList.remove('active');
    elements.toggleBtn.classList.remove('hidden');
}

/**
 * Handle clicks outside the widget (optional feature)
 */
function handleOutsideClick(e) {
    if (state.isWidgetOpen && 
        !elements.chatWidget.contains(e.target) && 
        !elements.toggleBtn.contains(e.target)) {
        closeChatWidget();
    }
}

/**
 * Display welcome message when chat opens
 */
function displayWelcomeMessage() {
    const welcomeText = "Hallo! Ich bin Ihr Dokument-Chatbot. Wie kann ich Ihnen heute helfen?";
    addMessage(welcomeText, 'ai');
    scrollToBottom();
}

/**
 * Handle form submission
 * @param {Event} e - Submit event
 */
async function handleFormSubmit(e) {
    // CRITICAL: Prevent default form behavior to avoid page reload
    e.preventDefault();
    e.stopPropagation();
    
    // Get and validate user input
    const messageText = elements.chatInput.value.trim();
    if (!messageText || state.isProcessing) return;
    
    // Check message length
    if (messageText.length > CONFIG.MAX_MESSAGE_LENGTH) {
        alert(`Nachricht ist zu lang. Maximal ${CONFIG.MAX_MESSAGE_LENGTH} Zeichen erlaubt.`);
        return;
    }
    
    // Clear input and disable form
    elements.chatInput.value = '';
    autoResizeTextarea(); // Reset textarea height after clearing
    setProcessingState(true);
    
    // Display user message
    addMessage(messageText, 'user');
    scrollToBottom();
    
    // Call API and handle response
    try {
        const response = await callAPI(messageText);
        addMessage(response, 'ai');
    } catch (error) {
        console.error('API Error:', error);
        addMessage('Entschuldigung, es gab einen Fehler bei der Verarbeitung Ihrer Anfrage. Bitte versuchen Sie es erneut.', 'ai');
    } finally {
        setProcessingState(false);
        elements.chatInput.focus();
        scrollToBottom();
    }
}

/**
 * Add a message to the chat window
 * @param {string} text - Message text
 * @param {string} sender - 'user' or 'ai'
 */
function addMessage(text, sender) {
    const timestamp = getCurrentTime();
    
    // Store message in state
    state.messages.push({
        text: text,
        sender: sender,
        timestamp: timestamp
    });
    
    // Create message element
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;
    
    const bubbleDiv = document.createElement('div');
    bubbleDiv.className = 'message-bubble';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = renderMessageContent(text);
    bubbleDiv.appendChild(contentDiv);

    const timestampSpan = document.createElement('span');
    timestampSpan.className = 'timestamp';
    timestampSpan.textContent = timestamp;
    bubbleDiv.appendChild(timestampSpan);

    messageDiv.appendChild(bubbleDiv);
    elements.chatWindow.appendChild(messageDiv);
}

/**
 * Make REST API call to backend
 * @param {string} userMessage - User's message
 * @returns {Promise<string>} - AI response
 */
async function callAPI(userMessage) {
    // Create abort controller for timeout
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CONFIG.TIMEOUT);
    
    try {
        const response = await fetch(CONFIG.API_URL, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                // Add any authentication headers here
                // 'Authorization': 'Bearer YOUR_TOKEN'
            },
            body: JSON.stringify({
                query: userMessage,
                thread_id: state.threadId || CONFIG.THREAD_ID
            }),
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        // Check if response is OK
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.message || `HTTP Error ${response.status}`);
        }
        
        // Parse response
        const data = await response.json();
        
        // Adjust this based on your API's response structure
        const helpfulResponse = data.helpful_response || data.response || data.message || data.text || '';
        const sourceDocument = data.source_document;

        // Combine primary answer with optional source information for display
        if (!helpfulResponse && !sourceDocument) {
            return 'Keine Antwort erhalten.';
        }

        if (helpfulResponse && sourceDocument) {
            return `${helpfulResponse}\n\nQuelle: ${sourceDocument}`;
        }

        return helpfulResponse || `Quelle: ${sourceDocument}`;
        
    } catch (error) {
        if (error.name === 'AbortError') {
            throw new Error('Anfrage hat zu lange gedauert. Bitte versuchen Sie es erneut.');
        }
        throw error;
    }
}

/**
 * Create high-entropy identifiers compatible with the API
 */
function generateThreadId() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') {
        return window.crypto.randomUUID();
    }

    return 'thread-' + Math.random().toString(36).slice(2, 10) + '-' + Date.now().toString(36);
}

function setCookie(name, value, days) {
    const maxAge = days ? days * 24 * 60 * 60 : 0;
    const encodedValue = encodeURIComponent(value);
    const maxAgePart = maxAge ? `; max-age=${maxAge}` : '';
    document.cookie = `${name}=${encodedValue}; path=/${maxAgePart}`;
}

function getCookie(name) {
    const cookies = document.cookie ? document.cookie.split('; ') : [];
    for (const cookie of cookies) {
        const [cookieName, ...rest] = cookie.split('=');
        if (cookieName === name) {
            return decodeURIComponent(rest.join('='));
        }
    }
    return null;
}

/**
 * Set processing state (loading, disabled inputs)
 * @param {boolean} isProcessing - Whether app is processing
 */
function setProcessingState(isProcessing) {
    state.isProcessing = isProcessing;
    elements.chatInput.disabled = isProcessing;
    elements.sendBtn.disabled = isProcessing;
    
    if (isProcessing) {
        elements.loadingIndicator.classList.add('active');
    } else {
        elements.loadingIndicator.classList.remove('active');
    }
}

/**
 * Scroll chat window to bottom smoothly
 */
function scrollToBottom() {
    if (CONFIG.AUTO_SCROLL) {
        requestAnimationFrame(() => {
            elements.chatWindow.scrollTop = elements.chatWindow.scrollHeight;
        });
    }
}

/**
 * Auto-resize textarea based on content
 */
function autoResizeTextarea() {
    elements.chatInput.style.height = 'auto';
    const newHeight = Math.min(elements.chatInput.scrollHeight, 100);
    elements.chatInput.style.height = newHeight + 'px';
}

/**
 * Handle keyboard shortcuts
 * @param {KeyboardEvent} e - Keyboard event
 */
function handleKeyPress(e) {
    // Send on Enter (without Shift)
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        e.stopPropagation();
        
        // Manually trigger form submission
        handleFormSubmit(e);
        
        return false;
    }
}

/**
 * Get current time formatted as HH:MM
 * @returns {string} - Formatted time
 */
function getCurrentTime() {
    const now = new Date();
    const hours = now.getHours().toString().padStart(2, '0');
    const minutes = now.getMinutes().toString().padStart(2, '0');
    return `${hours}:${minutes}`;
}

/**
 * Escape HTML to prevent XSS attacks
 * @param {string} text - Raw text
 * @returns {string} - Escaped text
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * Render message text as sanitized HTML with Markdown support
 * @param {string} text - Raw message text
 * @returns {string} - Safe HTML output
 */
function renderMessageContent(text) {
    try {
        if (window.marked && window.DOMPurify) {
            const markdownHtml = window.marked.parse(text, { breaks: true });
            return window.DOMPurify.sanitize(markdownHtml);
        }
    } catch (error) {
        console.warn('Markdown rendering failed, falling back to plain text.', error);
    }
    return escapeHtml(text).replace(/\n/g, '<br>');
}

/**
 * Optional: Export chat history
 * @returns {Array} - Array of messages
 */
function exportChatHistory() {
    return state.messages;
}

/**
 * Optional: Clear chat history
 */
function clearChat() {
    state.messages = [];
    elements.chatWindow.innerHTML = '';
    state.welcomeShown = false;
    if (state.isWidgetOpen && CONFIG.SHOW_WELCOME) {
        displayWelcomeMessage();
    }
}
