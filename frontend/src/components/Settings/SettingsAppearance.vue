<template>
    <div class="appearance-settings">
        <div class="setting-block">
            <div class="setting-label">{{ t('settings.appearance.darkMode') }}</div>
            <p class="setting-tip">{{ t('settings.appearance.darkModeTip') }}</p>
            <el-switch :model-value="isDark" :aria-label="t('settings.appearance.darkMode')"
                @change="handleDarkModeChange" />
        </div>
    </div>
</template>

<script setup>
import { ElSwitch, ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { isDark, setTheme } from '../../utils/theme'

const { t } = useI18n()

function handleDarkModeChange(value) {
    setTheme(value ? 'dark' : 'light')
    ElMessage.success(t('common.saved'))
}
</script>

<style scoped>
.appearance-settings {
    display: flex;
    flex-direction: column;
    gap: 28px;
    padding: 8px 2px;
}

.setting-block {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
}

.setting-label {
    font-size: 1.02rem;
    font-weight: 600;
    color: #23272f;
}

.setting-tip {
    margin: 0 0 6px 0;
    font-size: 0.88rem;
    color: #6b7280;
    line-height: 1.6;
}
</style>
