<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import {
  fetchGeminiModelSettings,
  getStoredGeminiModel,
  setSelectedGeminiModel,
  type GeminiModelOption
} from '../../apis/geminiModelsService'

const { t } = useI18n()

const options = ref<GeminiModelOption[]>([])
const selectedModel = ref('')
const geminiConfigured = ref<boolean | null>(null)
const loading = ref(true)
const loadError = ref('')

const selectedOption = computed(() =>
  options.value.find(option => option.id === selectedModel.value)
)

async function loadModels() {
  loading.value = true
  loadError.value = ''
  try {
    const settings = await fetchGeminiModelSettings()
    options.value = settings.models
    geminiConfigured.value = settings.configured

    const savedModel = getStoredGeminiModel()
    const initialModel = options.value.find(option => option.id === savedModel)?.id
      || options.value.find(option => option.id === settings.default_model)?.id
      || options.value[0]?.id

    if (initialModel) {
      selectedModel.value = initialModel
      if (!savedModel || savedModel !== initialModel) {
        setSelectedGeminiModel(initialModel)
      }
    }
  } catch (error: any) {
    loadError.value = error?.message || t('settings.models.loadFailed')
  } finally {
    loading.value = false
  }
}

function saveSelection(model: string) {
  if (!model || !options.value.some(option => option.id === model)) return
  if (!setSelectedGeminiModel(model)) {
    ElMessage.error(t('settings.models.saveFailed'))
    return
  }
  ElMessage.success(t('settings.models.saved'))
}

onMounted(loadModels)
</script>

<template>
  <section class="gemini-model-settings">
    <h3>{{ t('settings.models.title') }}</h3>
    <p class="model-description">{{ t('settings.models.description') }}</p>

    <el-alert
      v-if="geminiConfigured === false"
      :title="t('settings.models.notConfigured')"
      type="warning"
      :closable="false"
      show-icon
    />
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    />

    <div class="model-picker">
      <label for="gemini-model-select">{{ t('settings.models.modelLabel') }}</label>
      <p class="model-count">{{ t('settings.models.availableCount', { count: options.length }) }}</p>
      <el-select
        id="gemini-model-select"
        popper-class="gemini-model-select-popper"
        v-model="selectedModel"
        :loading="loading"
        :disabled="loading || !options.length || geminiConfigured === false"
        @change="saveSelection"
      >
        <el-option
          v-for="option in options"
          :key="option.id"
          :label="option.name"
          :value="option.id"
        >
          <div class="model-option">
            <span>{{ option.name }}</span>
            <el-tag v-if="option.preview" size="small" type="warning">Preview</el-tag>
            <code>{{ option.id }}</code>
          </div>
        </el-option>
      </el-select>
      <p v-if="selectedOption" class="model-details">{{ selectedOption.description }}</p>
    </div>

    <p class="model-note">{{ t('settings.models.appliesTo') }}</p>
    <p class="model-note model-quota-note">{{ t('settings.models.quotaNote') }}</p>
  </section>
</template>

<style scoped>
.gemini-model-settings {
  width: 100%;
  max-width: 600px;
}

.gemini-model-settings h3 {
  margin: 0 0 12px;
  color: #1e293b;
  font-size: 18px;
}

.model-description,
.model-note,
.model-details,
.model-count {
  color: #64748b;
  font-size: 14px;
  line-height: 1.55;
}

.model-picker {
  display: grid;
  gap: 10px;
  margin: 22px 0;
}

.model-count {
  margin: 0;
}

.model-option {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  gap: 3px 10px;
  line-height: 1.35;
}

.model-option code {
  grid-column: 1 / -1;
  color: #64748b;
  font-size: 12px;
}

.model-picker label {
  color: #334155;
  font-size: 14px;
  font-weight: 600;
}

.model-picker .el-select {
  width: 100%;
  max-width: 440px;
}

.model-details {
  margin: 0;
}

.model-note {
  padding: 12px 14px;
  border-left: 3px solid #3b82f6;
  border-radius: 4px;
  background: #eff6ff;
}

.model-quota-note {
  margin-top: 10px;
  border-left-color: #f59e0b;
  background: #fffbeb;
}
</style>

<style>
.gemini-model-select-popper {
  z-index: 10001 !important;
}
</style>
