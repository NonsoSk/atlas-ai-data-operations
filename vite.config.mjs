import {defineConfig} from 'vite';
export default defineConfig({build:{outDir:'web/dist',emptyOutDir:true,chunkSizeWarningLimit:650},server:{host:'127.0.0.1',proxy:{'/api':'http://127.0.0.1:8765'}}});
