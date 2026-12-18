import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import './scroll-fix.css'  // 添加这一行导入全局滚动修复样式
import { LottieAnimation } from 'lottie-web-vue'
import './dark-theme.css'
import i18n from './i18n'
import { initTheme } from './utils/theme'

const app = createApp(App)

initTheme()

app.use(ElementPlus)
app.use(i18n)

app.component('LottieAnimation', LottieAnimation) // 正确注册全局组件

app.mount('#app')
