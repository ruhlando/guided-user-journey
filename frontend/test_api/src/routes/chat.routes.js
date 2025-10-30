/**
 * Chat Routes
 * Defines all chat-related API endpoints
 */

const express = require('express');
const router = express.Router();
const chatController = require('../controllers/chat.controller');

// POST /api/chat - Send message to chatbot
router.post('/', chatController.sendMessage);

// GET /api/chat/health - Health check
router.get('/health', chatController.healthCheck);

module.exports = router;
