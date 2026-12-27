<script setup lang="ts">
import { MessageCircle } from 'lucide-vue-next'
import { COMMUNITY_LINKS } from '../services/communityLinks'
import { useUiLanguage } from '../services/uiLanguage'

const { t } = useUiLanguage()
</script>

<template>
  <a class="button secondary feedback-link" :href="COMMUNITY_LINKS.qq" :aria-label="t('Send feedback (QQ group 1012639381)', '问题反馈（QQ 群 1012639381）')" :title="t('QQ group 1012639381', 'QQ 群 1012639381')">
    <MessageCircle :size="16" aria-hidden="true" /><span>{{ t('Send feedback', '问题反馈') }}</span>
  </a>
</template>

<style scoped>
.feedback-link { white-space:nowrap; flex:0 0 auto; }
</style>
