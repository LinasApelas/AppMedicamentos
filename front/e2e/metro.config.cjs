const path = require('node:path');
const { getDefaultConfig } = require('expo/metro-config');

// Expo SQLite loads its actual WebAssembly asset on the web.
const config = getDefaultConfig(path.resolve(__dirname, '..'));
config.resolver.assetExts = [...new Set([...config.resolver.assetExts, 'wasm'])];

module.exports = config;
