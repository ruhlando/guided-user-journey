/**
 * Server Entry Point
 * Starts the Express application
 */

require('dotenv').config();
const app = require('./src/app');
const config = require('./src/config/app.config');

const PORT = config.port;

// Start server
app.listen(PORT, () => {
    console.log('=================================');
    console.log(`Environment: ${config.nodeEnv}`);
    console.log(`Server running on port ${PORT}`);
    console.log(`API URL: http://localhost:${PORT}`);
    console.log('=================================');
});
