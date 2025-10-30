/**
 * Express Application Setup
 * Configures middleware, routes, and error handling
 */

const express = require('express');
const corsMiddleware = require('./middleware/cors.middleware');
const chatRoutes = require('./routes/chat.routes');

const app = express();

// ===== Middleware =====

// Enable CORS
app.use(corsMiddleware);

// Parse JSON request bodies
app.use(express.json());

// Parse URL-encoded request bodies
app.use(express.urlencoded({ extended: true }));

// Request logging middleware (development)
if (process.env.NODE_ENV === 'development') {
    app.use((req, res, next) => {
        console.log(`${new Date().toISOString()} - ${req.method} ${req.path}`);
        next();
    });
}

// ===== Routes =====

// Root endpoint
app.get('/', (req, res) => {
    res.json({
        message: 'Document Chatbot API',
        version: '1.0.0',
        endpoints: {
            chat: '/api/chat',
            health: '/api/chat/health'
        }
    });
});

// Chat routes
app.use('/api/chat', chatRoutes);

// ===== Error Handling =====

// 404 handler
app.use((req, res) => {
    res.status(404).json({
        success: false,
        error: 'Endpoint not found'
    });
});

// Global error handler
app.use((err, req, res, next) => {
    console.error('Error:', err.message);
    
    // CORS errors
    if (err.message === 'Not allowed by CORS') {
        return res.status(403).json({
            success: false,
            error: 'CORS policy violation'
        });
    }
    
    // Generic error
    res.status(500).json({
        success: false,
        error: 'Internal server error',
        message: process.env.NODE_ENV === 'development' ? err.message : undefined
    });
});

module.exports = app;
