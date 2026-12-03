import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发期把 /api 转发到 FastAPI，前端代码里一律写相对路径
export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5174,          // 5173 在本机被系统拒绝监听（EACCES），换 5174
    proxy: {
      // 用 '/api/' 而不是 '/api'：否则 /apidoc（接口文档页）会被误转发到后端
      '/api/': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/openapi.json': { target: 'http://127.0.0.1:8000', changeOrigin: true }
    }
  }
})