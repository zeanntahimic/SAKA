// Metro (the app's bundler) settings.
// expo-sqlite ships a .wasm file for the browser version; Metro must accept it as a file,
// otherwise the web version (e.g. Safari on an iPhone) does not build.
// On the web the app keeps its saved data in the browser's own localStorage, not in SQLite.
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);
config.resolver.assetExts.push('wasm');

module.exports = config;
