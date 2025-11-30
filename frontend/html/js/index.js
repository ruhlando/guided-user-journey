/**
 * Unified Application Script
 * Handles Chatbot Widget AND Document Search functionality
 */

// === Configuration ===
const CONFIG = {
    // --- Chat Configuration ---
    CHAT: {
        //API_URL: "https://etas.dev-depot.de/api/chat",
        API_URL: "http://localhost:8001/chat",
        THREAD_ID: "string",
        TIMEOUT: 30000,
        MAX_MESSAGE_LENGTH: 2000,
        AUTO_SCROLL: true,
        SHOW_WELCOME: true
    },

    // --- Search Configuration ---
    SEARCH: {
        //API_URL: 'https://etas.dev-depot.de/api/search',
        API_URL: 'http://localhost:8001/search',
        TOKEN_URL_TEMPLATE: 'https://dxf-services.bosch.com/dxf-download-service-2-0-0/v1/dxf-etas-v5/etas/file/{{id}}/download?watermarkingEnabled=false',
        HEADERS: {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Origin": "https://www.etas.com",
            "Referer": "https://www.etas.com/",
            "Connection": "keep-alive",
        }
    }
};

// === State Management ===
const state = {
    // Chat State
    messages: [],
    isProcessing: false,
    isWidgetOpen: false,
    welcomeShown: false,
    threadId: null,
    
    // Search State (optional, keeps track if needed)
    isSearching: false
};

// === DOM Elements ===
const elements = {
    // Chat Elements
    chatWidget: null,
    chatWindow: null,
    chatForm: null,
    chatInput: null,
    sendBtn: null,
    loadingIndicator: null,
    toggleBtn: null,
    closeBtn: null,

    // Search Elements
    searchInput: null,
    searchButton: null,
    modal: null,
    closeModalBtn: null,
    resultsContainer: null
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
    // Chat DOM
    elements.chatWidget = document.getElementById('chatWidget');
    elements.chatWindow = document.getElementById('chatWindow');
    elements.chatForm = document.getElementById('chatForm');
    elements.chatInput = document.getElementById('chatInput');
    elements.sendBtn = document.getElementById('sendBtn');
    elements.loadingIndicator = document.getElementById('loadingIndicator');
    elements.toggleBtn = document.getElementById('chatToggleBtn');
    elements.closeBtn = document.getElementById('chatCloseBtn');

    // Search DOM
    elements.searchInput = document.getElementById('searchInput');
    elements.searchButton = document.getElementById('searchButton');
    elements.modal = document.getElementById('resultModal');
    elements.closeModalBtn = document.getElementById('closeModal');
    elements.resultsContainer = document.getElementById('resultsContainer');
}

/**
 * Set up all event listeners
 */
function initializeEventListeners() {
    // --- Chat Listeners ---
    if (elements.toggleBtn) elements.toggleBtn.addEventListener('click', openChatWidget);
    if (elements.closeBtn) elements.closeBtn.addEventListener('click', closeChatWidget);
    if (elements.chatForm) elements.chatForm.addEventListener('submit', handleChatSubmit);
    if (elements.chatInput) {
        elements.chatInput.addEventListener('input', autoResizeTextarea);
        elements.chatInput.addEventListener('keydown', handleChatKeyPress);
    }

    // --- Search Listeners ---
    // Only attach if elements exist (prevents errors on pages without search)
    if (elements.closeModalBtn && elements.modal) {
        elements.closeModalBtn.addEventListener('click', () => {
            elements.modal.style.display = 'none';
        });
    }

    // Close modal when clicking outside
    window.addEventListener('click', (event) => {
        if (elements.modal && event.target === elements.modal) {
            elements.modal.style.display = 'none';
        }
    });

    // Search Button Click
    if (elements.searchButton && elements.searchInput) {
        elements.searchButton.addEventListener('click', () => {
            const query = elements.searchInput.value.trim();
            if (query) handleSearch(query);
        });
    }

    // Search Input Enter Key
    if (elements.searchInput) {
        elements.searchInput.addEventListener('keypress', event => {
            if (event.key === 'Enter') {
                const query = elements.searchInput.value.trim();
                if (query) handleSearch(query);
            }
        });
    }
}

// ==========================================
//             SEARCH LOGIC
// ==========================================

async function handleSearch(query) {
    if (!elements.resultsContainer) return;
    
    elements.resultsContainer.innerHTML = ''; // Clear previous results
    // Optional: Add a loading spinner to results container here
    
    const k = 10;

    try {
        const response = await fetch(CONFIG.SEARCH.API_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, k })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP-Fehler! Status: ${response.status}`);
        }
        
        const data = await response.json();
        showResultsModal(data.results);
    } catch (error) {
        console.error('API Fehler:', error);
        alert('Fehler bei der Suchanfrage. Bitte später erneut versuchen.');
    }
}

/**
 * Shows the modal with results and download buttons
 */
function showResultsModal(results) {
    if (!elements.resultsContainer || !elements.modal) return;

    elements.resultsContainer.innerHTML = '';
    
    if (!results || results.length === 0) {
        elements.resultsContainer.innerHTML = '<p>Keine Ergebnisse gefunden.</p>';
    } else {
        results.forEach(item => {
            // Main container
            const itemDiv = document.createElement('div');
            itemDiv.style.display = 'flex';
            itemDiv.style.justifyContent = 'space-between';
            itemDiv.style.alignItems = 'center';
            itemDiv.style.padding = '8px 0';
            itemDiv.style.borderBottom = '1px solid #eee';

            // Text content container
            const textContentDiv = document.createElement('div');

            const nameDiv = document.createElement('div');
            nameDiv.textContent = item.name;
            nameDiv.style.fontWeight = '700';
            nameDiv.style.color = '#164293';

            const infoDiv = document.createElement('div');
            infoDiv.textContent = `${item.product} | ${item.type} | Score: ${item.score.toFixed(3)} | ID: ${item.id}`;
            infoDiv.style.fontSize = '12px';
            infoDiv.style.color = '#666';

            textContentDiv.appendChild(nameDiv);
            textContentDiv.appendChild(infoDiv);

            // Download Button
            const downloadButton = document.createElement('button');
            downloadButton.className = 'btn btn-primary btn-sm';
            downloadButton.style.marginLeft = '10px';
            downloadButton.setAttribute('aria-label', `Download ${item.name}`);

            const icon = document.createElement('i');
            icon.className = 'bi bi-download';
            downloadButton.appendChild(icon);

            downloadButton.onclick = () => {
                getDownloadTokenAndStart(item.id, downloadButton);
            };

            itemDiv.appendChild(textContentDiv);
            itemDiv.appendChild(downloadButton);

            elements.resultsContainer.appendChild(itemDiv);
        });
    }
    
    elements.modal.style.display = 'flex';
    // Focus on modal title for accessibility if it exists
    const modalTitle = document.getElementById('modalTitle');
    if (modalTitle) modalTitle.focus();
}

/**
 * Fetches a token and starts download
 */
async function getDownloadTokenAndStart(id, button) {
    const url = CONFIG.SEARCH.TOKEN_URL_TEMPLATE.replace("{{id}}", id);
    console.log(`Fetching download token from: ${url}`);

    // Disable button and show loading state
    button.disabled = true;
    const icon = button.querySelector('i');
    const originalIconClass = icon.className;
    icon.className = 'bi bi-hourglass-split';

    try {
        const response = await fetch(url, {
            method: 'GET',
            headers: CONFIG.SEARCH.HEADERS
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();
        const token = data.token;

        if (token) {
            console.log(`✅ Fetched download token for id '${id}'`);
            triggerDownload(token, id);
        } else {
            console.error(`❌ No download token found in response for id '${id}'`);
            alert(`Fehler: Es konnte kein Download-Link für ID ${id} gefunden werden.`);
        }
    } catch (error) {
        console.error(`❌ Error fetching download token for id '${id}':`, error);
        alert(`Ein Fehler ist aufgetreten: ${error.message}`);
    } finally {
        // Reset button state
        button.disabled = false;
        icon.className = originalIconClass;
    }
}

/**
 * Triggers an artificial download in the browser
 */
function triggerDownload(downloadUrl, filename) {
    console.log(`Triggering download for URL: ${downloadUrl}`);
    const a = document.createElement('a');
    a.href = downloadUrl;
    a.download = filename || 'download';
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}


// ==========================================
//             CHATBOT LOGIC
// ==========================================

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

function openChatWidget() {
    state.isWidgetOpen = true;
    elements.chatWidget.classList.add('active');
    elements.toggleBtn.classList.add('hidden');
    
    // Show welcome message on first open
    if (CONFIG.CHAT.SHOW_WELCOME && !state.welcomeShown) {
        displayWelcomeMessage();
        state.welcomeShown = true;
    }
    
    // Focus input field
    setTimeout(() => {
        elements.chatInput.focus();
    }, 300);
}

function closeChatWidget() {
    state.isWidgetOpen = false;
    elements.chatWidget.classList.remove('active');
    elements.toggleBtn.classList.remove('hidden');
}

function displayWelcomeMessage() {
    const welcomeText = "Hallo! Ich bin Ihr Dokument-Chatbot. Wie kann ich Ihnen heute helfen?";
    addMessage(welcomeText, 'ai');
    scrollToBottom();
}

/**
 * Handle Chat form submission
 */
async function handleChatSubmit(e) {
    e.preventDefault();
    e.stopPropagation();
    
    const messageText = elements.chatInput.value.trim();
    if (!messageText || state.isProcessing) return;
    
    if (messageText.length > CONFIG.CHAT.MAX_MESSAGE_LENGTH) {
        alert(`Nachricht ist zu lang. Maximal ${CONFIG.CHAT.MAX_MESSAGE_LENGTH} Zeichen erlaubt.`);
        return;
    }
    
    elements.chatInput.value = '';
    autoResizeTextarea();
    setProcessingState(true);
    
    addMessage(messageText, 'user');
    scrollToBottom();
    
    try {
        const response = await callChatAPI(messageText);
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
 */
function addMessage(text, sender) {
    const timestamp = getCurrentTime();
    
    state.messages.push({
        text: text,
        sender: sender,
        timestamp: timestamp
    });
    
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
 * Make REST API call to CHAT backend
 */
async function callChatAPI(userMessage) {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CONFIG.CHAT.TIMEOUT);
    
    try {
        const response = await fetch(CONFIG.CHAT.API_URL, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                query: userMessage,
                thread_id: state.threadId || CONFIG.CHAT.THREAD_ID
            }),
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.message || `HTTP Error ${response.status}`);
        }
        
        const data = await response.json();
        
        const helpfulResponse = data.helpful_response || data.response || data.message || data.text || '';
        const sourceDocument = data.source_document;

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

// === Helper Functions (Shared/Utils) ===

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

function setProcessingState(isProcessing) {
    state.isProcessing = isProcessing;
    if(elements.chatInput) elements.chatInput.disabled = isProcessing;
    if(elements.sendBtn) elements.sendBtn.disabled = isProcessing;
    
    if (isProcessing && elements.loadingIndicator) {
        elements.loadingIndicator.classList.add('active');
    } else if (elements.loadingIndicator) {
        elements.loadingIndicator.classList.remove('active');
    }
}

function scrollToBottom() {
    if (CONFIG.CHAT.AUTO_SCROLL && elements.chatWindow) {
        requestAnimationFrame(() => {
            elements.chatWindow.scrollTop = elements.chatWindow.scrollHeight;
        });
    }
}

function autoResizeTextarea() {
    if (!elements.chatInput) return;
    elements.chatInput.style.height = 'auto';
    const newHeight = Math.min(elements.chatInput.scrollHeight, 100);
    elements.chatInput.style.height = newHeight + 'px';
}

function handleChatKeyPress(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        e.stopPropagation();
        handleChatSubmit(e);
        return false;
    }
}

function getCurrentTime() {
    const now = new Date();
    const hours = now.getHours().toString().padStart(2, '0');
    const minutes = now.getMinutes().toString().padStart(2, '0');
    return `${hours}:${minutes}`;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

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