<script setup lang="ts">
import type { Component } from 'vue'
import { ArrowLeft } from 'lucide-vue-next'
import { useUiLanguage } from '../services/uiLanguage'

defineProps<{
  title: string
  subtitle?: string
  icon?: Component
}>()

const { t } = useUiLanguage()
</script>

<template>
  <header class="settings-subpage-head">
    <div class="settings-subpage-heading">
      <RouterLink class="settings-back-link" to="/settings">
        <ArrowLeft :size="14" aria-hidden="true" /><span>{{ t('Settings', '设置') }}</span>
      </RouterLink>
      <div class="settings-title-row">
        <span v-if="icon" class="settings-title-icon" aria-hidden="true"><component :is="icon" :size="20" /></span>
        <h1>{{ title }}</h1>
      </div>
      <p v-if="subtitle" class="settings-subtitle">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.actions" class="settings-subpage-actions">
      <slot name="actions" />
    </div>
  </header>
</template>
