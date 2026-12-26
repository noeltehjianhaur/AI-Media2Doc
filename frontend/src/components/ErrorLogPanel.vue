<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { clearErrorEntries, getErrorEntries } from '../utils/errorLog'
import { eventBus } from '../utils/eventBus'

const { t } = useI18n()
const entries = ref(getErrorEntries())
const expanded = ref(false)
const latestMessage = computed(() => entries.value[0]?.message || '')

const refreshEntries = nextEntries => {
  entries.value = nextEntries
  if (nextEntries.length) expanded.value = true
}
const formatTime = timestamp => new Date(timestamp).toLocaleString()
const isQuotaError = entry => entry.status === 429 || /RESOURCE_EXHAUSTED|quota/i.test(entry.message)

const copyEntry = async entry => {
  const lines = [
    `[${formatTime(entry.timestamp)}] ${entry.source || t('errorLog.unknownSource')}`,
    entry.status ? `HTTP ${entry.status}` : '',
    entry.message
  ].filter(Boolean)
  try {
    await navigator.clipboard.writeText(lines.join('\n'))
  } catch (error) {
    console.warn('Could not copy error details', error)
  }
}

onMounted(() => eventBus.on('error-log-updated', refreshEntries))
onBeforeUnmount(() => eventBus.off('error-log-updated', refreshEntries))
</script>

<template>
  <section class="error-log" :class="{ 'is-expanded': expanded }" aria-live="polite">
    <button class="error-log-toggle" type="button" @click="expanded = !expanded">
      <span class="error-log-label">{{ t('errorLog.title') }} <b>{{ entries.length }}</b></span>
      <span v-if="latestMessage" class="error-log-latest">{{ latestMessage }}</span>
      <span class="error-log-chevron">{{ expanded ? '⌄' : '⌃' }}</span>
    </button>
    <div v-if="expanded" class="error-log-panel">
      <header class="error-log-header">
        <strong>{{ t('errorLog.details') }}</strong>
        <button type="button" :disabled="!entries.length" @click="clearErrorEntries">
          {{ t('errorLog.clear') }}
        </button>
      </header>
      <p v-if="!entries.length" class="error-log-empty">{{ t('errorLog.empty') }}</p>
      <ol v-else class="error-log-list">
        <li v-for="entry in entries" :key="entry.id" class="error-log-entry">
          <div class="error-log-entry-meta">
            <strong>{{ isQuotaError(entry) ? t('errorLog.quota') : (entry.source || t('errorLog.unknownSource')) }}</strong>
            <time>{{ formatTime(entry.timestamp) }}</time>
            <span v-if="entry.status" class="error-log-status">HTTP {{ entry.status }}</span>
            <button type="button" @click="copyEntry(entry)">{{ t('errorLog.copy') }}</button>
          </div>
          <p v-if="isQuotaError(entry)" class="error-log-hint">{{ t('errorLog.quotaHint') }}</p>
          <pre>{{ entry.message }}</pre>
        </li>
      </ol>
    </div>
  </section>
</template>

<style scoped>
.error-log {
  position: fixed;
  z-index: 3000;
  left: 260px;
  right: 16px;
  bottom: 0;
  color: #303133;
  font: 13px/1.45 system-ui, sans-serif;
}
.error-log-toggle,
.error-log-header button,
.error-log-entry-meta button {
  border: 0;
  color: inherit;
  font: inherit;
  cursor: pointer;
}
.error-log-toggle {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 36px;
  padding: 6px 12px;
  text-align: left;
  background: #fff1f0;
  border: 1px solid #f2b8b5;
  border-bottom: 0;
  border-radius: 8px 8px 0 0;
}
.error-log-label { flex: 0 0 auto; font-weight: 700; color: #a12622; }
.error-log-label b { margin-left: 5px; }
.error-log-latest { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; color: #60302d; }
.error-log-chevron { margin-left: auto; font-size: 17px; }
.error-log-panel {
  max-height: min(42vh, 360px);
  overflow-y: auto;
  padding: 10px 14px;
  background: #fff;
  border: 1px solid #dcdfe6;
  box-shadow: 0 -4px 18px #0002;
}
.error-log-header,
.error-log-entry-meta { display: flex; align-items: center; gap: 12px; }
.error-log-header { justify-content: space-between; padding-bottom: 8px; }
.error-log-header button,
.error-log-entry-meta button { color: #409eff; background: transparent; }
.error-log-header button:disabled { color: #aaa; cursor: default; }
.error-log-list { list-style: none; }
.error-log-entry { padding: 9px 0; border-top: 1px solid #ebeef5; }
.error-log-entry-meta { flex-wrap: wrap; color: #606266; font-size: 12px; }
.error-log-entry-meta strong { color: #a12622; }
.error-log-status { padding: 1px 5px; border-radius: 4px; background: #fef0f0; color: #c45656; }
.error-log-entry pre { margin: 5px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; color: #303133; }
.error-log-empty { padding: 12px 0; color: #909399; }
.error-log-hint { margin-top: 5px; color: #8a5a00; }
:global(html.dark) .error-log-toggle { background: #3a2525; border-color: #75413e; color: #f0d5d3; }
:global(html.dark) .error-log-label,
:global(html.dark) .error-log-entry-meta strong { color: #ff9b93; }
:global(html.dark) .error-log-latest,
:global(html.dark) .error-log-entry pre { color: #e5e7eb; }
:global(html.dark) .error-log-panel { background: #232425; border-color: #3d3f42; }
:global(html.dark) .error-log-entry { border-color: #3d3f42; }
:global(html.dark) .error-log-entry-meta,
:global(html.dark) .error-log-empty { color: #aeb2b7; }
:global(html.dark) .error-log-hint { color: #e9bd62; }
@media (max-width: 768px) { .error-log { left: 60px; right: 8px; } }
</style>
