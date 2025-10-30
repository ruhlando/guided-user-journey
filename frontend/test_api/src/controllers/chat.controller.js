/**
 * Chat Controller
 * Handles chat-related business logic
 */

/**
 * Handle incoming chat message
 * @param {Object} req - Express request object
 * @param {Object} res - Express response object
 */
exports.sendMessage = async (req, res) => {
    try {
        // Extract message from request body
        const { message, timestamp } = req.body;

        // Validate input
        if (!message || message.trim() === '') {
            return res.status(400).json({
                success: false,
                error: 'Message is required'
            });
        }

        // Log incoming message 
        console.log('Received message:', message);
        console.log('Timestamp:', timestamp);

        // Simulate processing delay (optional)
        await new Promise(resolve => setTimeout(resolve, 500));

        // Send response (back to client)
        const response = {
            success: true,
            response: 'Blubb', // Simple response for testing
            timestamp: new Date().toISOString(),
            receivedMessage: message
        };

        res.status(200).json(response);

    } catch (error) {
        console.error('Error in sendMessage:', error);
        res.status(500).json({
            success: false,
            error: 'Internal server error',
            message: error.message
        });
    }
};

/**
 * Health check endpoint
 * @param {Object} req - Express request object
 * @param {Object} res - Express response object
 */
exports.healthCheck = (req, res) => {
    res.status(200).json({
        success: true,
        message: 'Chat API is running',
        timestamp: new Date().toISOString()
    });
};
