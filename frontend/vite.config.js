import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const aemBasicToken = process.env.AEM_BASIC_AUTH || Buffer.from('admin:admin').toString('base64')

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/product-api': {
        target: 'http://localhost:8001',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/product-api/, ''),
      },
      '/cart-api': {
        target: 'http://localhost:8002',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/cart-api/, ''),
      },
      '/checkout-api': {
        target: 'http://localhost:8003',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/checkout-api/, ''),
      },
      '/loyalty-api': {
        target: 'http://localhost:8004',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/loyalty-api/, ''),
      },
      '/aem-api': {
        target: 'http://localhost:4502',
        changeOrigin: true,
        headers: {
          Authorization: `Basic ${aemBasicToken}`,
        },
        rewrite: (path) => path.replace(/^\/aem-api/, ''),
      },
    },
  },
})
