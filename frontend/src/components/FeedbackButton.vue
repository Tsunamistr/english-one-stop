<script setup lang="ts">
import { MessageCircle } from 'lucide-vue-next'
import { COMMUNITY_LINKS } from '../services/communityLinks'
import { useUiLanguage } from '../services/uiLanguage'

const { t } = useUiLanguage()
</script>

<template>
  <a class="button secondary feedback-link" :href="COMMUNITY_LINKS.issues" target="_blank" rel="noopener noreferrer" :aria-label="t('Report an issue on GitHub', '在 GitHub 提交问题反馈')" :title="t('Report an issue on GitHub', '在 GitHub 提交问题反馈')">
    <MessageCircle :size="16" aria-hidden="true" /><span>{{ t('Send feedback', '问题反馈') }}</span>
  </a>
</template>

<style scoped>
.feedback-link { white-space:nowrap; flex:0 0 auto; }
</style>
