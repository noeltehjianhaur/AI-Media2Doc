<template>
    <div class="language-settings">
        <div class="setting-block">
            <div class="setting-label">{{ t('settings.language.displayLanguage') }}</div>
            <p class="setting-tip">{{ t('settings.language.displayLanguageTip') }}</p>
            <el-radio-group v-model="displayLocale" @change="handleLocaleChange">
                <el-radio-button v-for="item in SUPPORTED_LOCALES" :key="item.value" :value="item.value">
                    {{ item.label }}
                </el-radio-button>
            </el-radio-group>
        </div>

        <div class="setting-block">
            <div class="setting-label">{{ t('settings.language.documentLanguages') }}</div>
            <p class="setting-tip">{{ t('settings.language.documentLanguagesTip') }}</p>
            <div v-for="(language, index) in documentLanguages" :key="index" class="setting-block">
                {{ t(index === 0 ? 'upload.language1' : 'upload.language2') }}
                <el-select :model-value="language" class="output-select" :teleported="false"
                    :aria-label="t(index === 0 ? 'upload.language1' : 'upload.language2')"
                    @change="value => handleDocumentLanguageChange(index, value)">
                    <el-option v-for="item in GENERATION_LANGUAGES" :key="item.value"
                        :value="item.value" :label="t(item.labelKey)"
                        :disabled="item.value === documentLanguages[1 - index]" />
                </el-select>
            </div>
        </div>

        <div class="setting-block">
            <div class="setting-label">{{ t('settings.language.outputLanguage') }}</div>
            <p class="setting-tip">{{ t('settings.language.outputLanguageTip') }}</p>
            <el-select v-model="outputLanguage" class="output-select" :teleported="false"
                :aria-label="t('settings.language.outputLanguage')"
                :placeholder="t('settings.language.original')" @change="handleOutputChange">
                <el-option v-for="item in TARGET_LANGUAGES" :key="item.value" :value="item.value"
                    :label="t(item.labelKey)" />
            </el-select>
        </div>
    </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElRadioGroup, ElRadioButton, ElSelect, ElOption, ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { SUPPORTED_LOCALES, setLocale, getStoredLocale } from '../../i18n'
import { TARGET_LANGUAGES, getTargetLanguage, setTargetLanguage } from '../../apis/translationService'
import { GENERATION_LANGUAGES, getGenerationLanguageDefaults, setGenerationLanguageDefaults } from '../../utils/generationConfig'

const { t } = useI18n()

const displayLocale = ref(getStoredLocale())
const outputLanguage = ref(getTargetLanguage())
const documentLanguages = ref(getGenerationLanguageDefaults())

function handleLocaleChange(value) {
    setLocale(value)
    ElMessage.success(t('common.saved'))
}

function handleOutputChange(value) {
    setTargetLanguage(value)
    ElMessage.success(t('common.saved'))
}

function handleDocumentLanguageChange(index, value) {
    const next = [...documentLanguages.value]
    next[index] = value
    try {
        setGenerationLanguageDefaults(next)
    } catch (error) {
        console.error('Could not save default document languages', error)
        ElMessage.error(t('settings.language.documentLanguagesSaveError'))
        return
    }
    documentLanguages.value = next
    ElMessage.success(t('common.saved'))
}
</script>

<style scoped>
.language-settings {
    display: flex;
    flex-direction: column;
    gap: 28px;
    padding: 8px 2px;
}

.setting-block {
    display: flex;
    flex-direction: column;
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

.output-select {
    max-width: 320px;
}
</style>
