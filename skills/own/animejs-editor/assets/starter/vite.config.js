import { defineConfig } from 'vite';
import editor from '@animatorkit/editor/vite';

// 编辑器只在 vite dev 下注入，vite build / preview 不会加载它。
export default defineConfig({
  plugins: [editor()],
});