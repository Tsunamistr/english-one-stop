<script setup lang="ts">
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Clock3,
  Lightbulb,
  MessageSquareText,
  Mic,
  Repeat2,
  RotateCcw,
  Sparkles,
  Target,
} from 'lucide-vue-next'
import { computed } from 'vue'
import { useUiLanguage } from '../services/uiLanguage'
import {
  formatClock,
  formatMinutes,
  formatSessionDate,
  monogram,
  type TutorSession,
} from '../services/tutor'

const props = defineProps<{ session: TutorSession }>()
const emit = defineEmits<{
  back: []
  retry: []
  changeTopic: []
}>()

const { t } = useUiLanguage()

const role = computed(() => props.session.role || ({} as TutorSession['role']))
const topic = computed(() => props.session.topic || ({} as TutorSession['topic']))
const topicTitle = computed(() => topic.value.title || t('Free talk', '自由闲聊'))
const topicMeta = computed(() => [topic.value.category, `CEFR ${props.session.difficulty}`].filter(Boolean).join(' · '))
const report = computed(() => props.session.report || {
  summary: '',
  highlights: [],
  improvements: [],
  upgrades: [],
  phrases: [],
  next_step: '',
  source: 'local',
})
const stats = computed(() => props.session.stats || {})
const roleName = computed(() => role.value.name || 'Tutor')
const dateLabel = computed(() => formatSessionDate(props.session.ended_at || props.session.updated_at))

const statCards = computed(() => [
  {
    label: t('Speaking time', '开口时长'),
    value: formatClock(Math.round((stats.value.user_speech_ms || 0) / 1000)),
    hint: t(`${stats.value.user_words || 0} words spoken`, `共说了 ${stats.value.user_words || 0} 个英文词`),
    icon: Clock3,
  },
  {
    label: t('Your turns', '发言轮次'),
    value: String(stats.value.user_turns || 0),
    hint: t('times you spoke', '轮英文回应'),
    icon: Mic,
  },
  {
    label: t('Avg. sentence', '平均句长'),
    value: String(stats.value.avg_words || 0),
    hint: t('words per turn', '个词 / 每轮'),
    icon: MessageSquareText,
  },
  {
    label: t('Fillers', '填充词'),
    value: String(stats.value.fillers || 0),
    hint: t('um / uh / you know', 'um / uh / you know 等'),
    icon: Repeat2,
  },
])

const highlights = computed(() => (Array.isArray(report.value.highlights) ? report.value.highlights : []).slice(0, 3))
const improvements = computed(() => (Array.isArray(report.value.improvements) ? report.value.improvements : []).slice(0, 3))
const upgrades = computed(() => (Array.isArray(report.value.upgrades) ? report.value.upgrades : []).slice(0, 4))
const phrases = computed(() => (Array.isArray(report.value.phrases) ? report.value.phrases : []).slice(0, 6))
</script>

<template>
  <div class="tutor-report-page">
    <header class="tutor-report-top">
      <button class="tutor-back-link" type="button" @click="emit('back')">
        <ArrowLeft :size="16" />{{ t('Back to history', '返回练习记录') }}
      </button>
      <button class="button secondary compact" type="button" @click="emit('changeTopic')">
        <Sparkles :size="15" />{{ t('Try another topic', '换个主题') }}
      </button>
    </header>

    <section class="tutor-report-hero card">
      <div class="tutor-report-who">
        <span class="tutor-report-monogram" aria-hidden="true">{{ monogram(roleName) }}</span>
        <div>
          <p class="eyebrow">{{ t('Session review', '对话复盘') }} · {{ topicMeta }}</p>
          <h1>{{ roleName }} <span>×</span> {{ topicTitle }}</h1>
          <p class="tutor-report-meta">
            <span>{{ role.identity || t('Conversation partner', '对话伙伴') }}</span>
            <span v-if="dateLabel">· {{ dateLabel }}</span>
            <span v-if="stats.duration_seconds">· {{ t('Voice total', '语音总时长') }} {{ formatMinutes(Number(stats.duration_seconds) || 0) }}</span>
          </p>
        </div>
      </div>
      <div class="tutor-report-actions">
        <button class="button" type="button" @click="emit('retry')"><RotateCcw :size="16" />{{ t('Practice again', '再练一次') }}</button>
      </div>
    </section>

    <div v-if="report.source === 'local'" class="tutor-report-local-note">
      <Lightbulb :size="16" />
      {{ t('The AI model was unavailable for this review, so it was built from local statistics.', '本次复盘由本地统计生成（模型暂时不可用）；下一次复盘会恢复为 AI 点评。') }}
    </div>

    <section class="tutor-report-stats" :aria-label="t('Session statistics', '本场数据')">
      <article v-for="item in statCards" :key="item.label" class="tutor-stat card">
        <span class="tutor-stat-icon" aria-hidden="true"><component :is="item.icon" :size="18" /></span>
        <div>
          <small>{{ item.label }}</small>
          <strong>{{ item.value }}</strong>
          <p>{{ item.hint }}</p>
        </div>
      </article>
    </section>

    <section v-if="report.summary" class="tutor-report-summary card">
      <p class="eyebrow"><Target :size="14" />{{ t('Overall', '整体评价') }}</p>
      <p>{{ report.summary }}</p>
    </section>

    <section class="tutor-report-columns">
      <article class="tutor-report-card card is-good">
        <header><span><Check :size="16" /></span><h2>{{ t('What went well', '做得好的地方') }}</h2></header>
        <ul v-if="highlights.length">
          <li v-for="(item, index) in highlights" :key="index">{{ item }}</li>
        </ul>
        <p v-else class="tutor-report-empty">{{ t('Keep talking — highlights will show up here.', '继续开口说，亮点会记录在这里。') }}</p>
      </article>
      <article class="tutor-report-card card is-next">
        <header><span><ArrowRight :size="16" /></span><h2>{{ t('Where to improve', '可以改进的地方') }}</h2></header>
        <ul v-if="improvements.length">
          <li v-for="(item, index) in improvements" :key="index">{{ item }}</li>
        </ul>
        <p v-else class="tutor-report-empty">{{ t('No specific issues were found in this session.', '本场没有发现特别需要改进的地方。') }}</p>
      </article>
    </section>

    <section v-if="upgrades.length" class="tutor-upgrades card">
      <header class="tutor-report-section-head">
        <div>
          <p class="eyebrow">{{ t('Upgrade your expressions', '表达升级') }}</p>
          <h2>{{ t('Small changes, more natural English', '换一种说法，更像母语者') }}</h2>
        </div>
      </header>
      <div class="tutor-upgrade-list">
        <article v-for="(item, index) in upgrades" :key="index" class="tutor-upgrade">
          <div class="tutor-upgrade-original">
            <span>{{ t('You said', '你的原句') }}</span>
            <p>{{ item.original || '—' }}</p>
          </div>
          <span class="tutor-upgrade-arrow" aria-hidden="true"><ArrowRight :size="18" /></span>
          <div class="tutor-upgrade-better">
            <span>{{ t('More natural', '更自然的说法') }}</span>
            <p>{{ item.better }}</p>
            <small v-if="item.note">{{ item.note }}</small>
          </div>
        </article>
      </div>
    </section>

    <section v-if="phrases.length || report.next_step" class="tutor-report-columns is-bottom">
      <article v-if="phrases.length" class="tutor-report-card card">
        <header><span><Sparkles :size="16" /></span><h2>{{ t('Worth remembering', '本场值得记住的表达') }}</h2></header>
        <div class="tutor-phrase-chips">
          <span v-for="phrase in phrases" :key="phrase">{{ phrase }}</span>
        </div>
      </article>
      <article v-if="report.next_step" class="tutor-report-card card is-next-step">
        <header><span><Lightbulb :size="16" /></span><h2>{{ t('Next step', '下一步练习') }}</h2></header>
        <p>{{ report.next_step }}</p>
      </article>
    </section>

    <details v-if="session.turns.length" class="tutor-transcript-details card">
      <summary>{{ t('Full transcript', '完整对话记录') }} · {{ session.turns.length }} {{ t('lines', '句') }}</summary>
      <div class="tutor-transcript-list">
        <article v-for="(turn, index) in session.turns" :key="turn.id || index" class="tutor-report-line" :class="turn.role">
          <span>{{ turn.role === 'user' ? t('YOU', '你') : roleName.toUpperCase() }}</span>
          <p>{{ turn.content }}</p>
        </article>
      </div>
    </details>
  </div>
</template>

<style scoped>
.tutor-report-page { display: flex; flex-direction: column; gap: 16px; }
.tutor-report-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.tutor-back-link { display: inline-flex; align-items: center; gap: 6px; border: 0; background: transparent; color: var(--ink-soft); font-size: .82rem; font-weight: 600; padding: 6px 4px; border-radius: 7px; }
.tutor-back-link:hover { color: var(--ink); }

.tutor-report-hero { display: flex; align-items: center; justify-content: space-between; gap: 18px; flex-wrap: wrap; padding: 22px 24px; background: linear-gradient(180deg, color-mix(in srgb, var(--surface) 95%, var(--marker) 5%), var(--surface) 60%); }
.tutor-report-who { display: flex; align-items: center; gap: 16px; min-width: 0; }
.tutor-report-monogram { display: inline-grid; place-items: center; width: 58px; height: 58px; flex: none; border-radius: 50%; background: var(--tutor-avatar-bg); color: var(--tutor-avatar-ink); font-family: var(--font-display); font-weight: 700; box-shadow: 4px 4px 0 0 var(--tutor-avatar-shadow), 5.5px 5.5px 0 0 var(--tutor-avatar-border); }
.tutor-report-who .eyebrow { margin: 0 0 4px; color: var(--muted); font-size: .64rem; letter-spacing: .1em; }
.tutor-report-who h1 { margin: 0; font-size: clamp(1.4rem, 2vw, 1.8rem); line-height: 1.18; }
.tutor-report-who h1 span { color: var(--muted); font-weight: 400; padding: 0 3px; }
.tutor-report-meta { margin: 6px 0 0; color: var(--muted); font-size: .78rem; display: flex; flex-wrap: wrap; gap: 4px 6px; }
.tutor-report-local-note { display: flex; align-items: center; gap: 8px; padding: 10px 13px; border-radius: 10px; border: 1px solid color-mix(in srgb, var(--marker) 55%, var(--line)); background: var(--marker-faint); color: var(--ink-soft); font-size: .8rem; line-height: 1.5; }

.tutor-report-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.tutor-stat { display: flex; align-items: flex-start; gap: 11px; padding: 15px 15px 13px; }
.tutor-stat-icon { display: inline-grid; place-items: center; width: 34px; height: 34px; flex: none; border-radius: 10px; background: var(--marker-faint); color: var(--ink-soft); border: 1px solid var(--line); }
.tutor-stat small { display: block; color: var(--muted); font-size: .68rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
.tutor-stat strong { display: block; font-family: var(--font-display); font-size: 1.65rem; line-height: 1.15; margin-top: 2px; color: var(--ink); }
.tutor-stat p { margin: 3px 0 0; color: var(--muted); font-size: .7rem; line-height: 1.4; }

.tutor-report-summary { padding: 18px 20px; border-left: 4px solid var(--marker); border-radius: 4px 14px 14px 4px; }
.tutor-report-summary .eyebrow { display: flex; align-items: center; gap: 6px; margin: 0 0 7px; color: var(--muted); font-size: .64rem; letter-spacing: .1em; }
.tutor-report-summary > p:last-child { margin: 0; font-family: var(--font-display); font-size: 1.08rem; line-height: 1.68; color: var(--ink); }

.tutor-report-columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.tutor-report-card { padding: 18px 19px; display: flex; flex-direction: column; gap: 11px; }
.tutor-report-card header { display: flex; align-items: center; gap: 9px; }
.tutor-report-card header > span { display: inline-grid; place-items: center; width: 28px; height: 28px; border-radius: 8px; border: 1px solid var(--line); background: var(--surface-raised); color: var(--ink-soft); flex: none; }
.tutor-report-card.is-good header > span { background: var(--marker); color: #172033; border-color: transparent; }
.tutor-report-card h2 { margin: 0; font-size: 1.08rem; line-height: 1.25; }
.tutor-report-card ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 9px; }
.tutor-report-card li { position: relative; padding-left: 17px; color: var(--ink-soft); font-size: .86rem; line-height: 1.65; }
.tutor-report-card li::before { content: ""; position: absolute; left: 3px; top: .68em; width: 5px; height: 5px; border-radius: 50%; background: var(--marker); box-shadow: 0 0 0 1px color-mix(in srgb, var(--ink) 30%, transparent); }
.tutor-report-card.is-next li::before { background: transparent; border: 1px solid var(--muted); box-shadow: none; }
.tutor-report-card.is-next-step p { margin: 0; color: var(--ink-soft); font-size: .88rem; line-height: 1.68; }
.tutor-report-empty { margin: 0; color: var(--muted); font-size: .82rem; line-height: 1.6; }
.tutor-report-columns.is-bottom { align-items: stretch; }

.tutor-upgrades { padding: 18px 20px 20px; }
.tutor-report-section-head { margin-bottom: 12px; }
.tutor-report-section-head .eyebrow { margin: 0 0 4px; color: var(--muted); font-size: .64rem; letter-spacing: .1em; }
.tutor-report-section-head h2 { margin: 0; font-size: 1.14rem; }
.tutor-upgrade-list { display: grid; gap: 10px; }
.tutor-upgrade { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1.08fr); gap: 12px; align-items: stretch; }
.tutor-upgrade-original, .tutor-upgrade-better { padding: 11px 13px; border-radius: 11px; border: 1px solid var(--line); background: var(--surface-raised); min-width: 0; }
.tutor-upgrade-original span, .tutor-upgrade-better span { display: block; margin-bottom: 4px; color: var(--muted); font-size: .63rem; font-weight: 700; letter-spacing: .09em; text-transform: uppercase; }
.tutor-upgrade-original p { margin: 0; color: var(--muted); font-size: .88rem; line-height: 1.55; text-decoration: line-through; text-decoration-color: color-mix(in srgb, var(--muted) 55%, transparent); overflow-wrap: anywhere; }
.tutor-upgrade-better { border-color: color-mix(in srgb, var(--marker) 55%, var(--line)); background: linear-gradient(transparent 0%, var(--marker-faint) 0%, var(--marker-faint) 100%); }
.tutor-upgrade-better p { margin: 0; color: var(--ink); font-family: var(--font-display); font-size: 1.04rem; line-height: 1.45; overflow-wrap: anywhere; }
.tutor-upgrade-better small { display: block; margin-top: 5px; color: var(--muted); font-size: .75rem; line-height: 1.55; }
.tutor-upgrade-arrow { display: grid; place-items: center; color: var(--muted); }

.tutor-phrase-chips { display: flex; flex-wrap: wrap; gap: 7px; }
.tutor-phrase-chips span { padding: 6px 10px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface-raised); color: var(--ink-soft); font-size: .8rem; line-height: 1.4; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }

.tutor-transcript-details { padding: 0; }
.tutor-transcript-details summary { padding: 15px 18px; cursor: pointer; font-size: .84rem; font-weight: 600; color: var(--ink-soft); list-style-position: inside; }
.tutor-transcript-details[open] summary { border-bottom: 1px dashed var(--line); }
.tutor-transcript-list { padding: 15px 18px 18px; display: grid; gap: 12px; }
.tutor-report-line { display: grid; grid-template-columns: 104px minmax(0, 1fr); gap: 12px; align-items: baseline; }
.tutor-report-line span { color: var(--muted); font-size: .62rem; font-weight: 700; letter-spacing: .1em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tutor-report-line p { margin: 0; color: var(--ink); font-size: .9rem; line-height: 1.64; overflow-wrap: anywhere; }
.tutor-report-line.assistant p { font-family: var(--font-display); font-size: .98rem; }
.tutor-report-line.user p { color: var(--ink-soft); }

@media (max-width: 980px) {
  .tutor-report-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tutor-report-columns { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .tutor-report-hero { padding: 17px 16px; }
  .tutor-report-who { gap: 11px; align-items: flex-start; }
  .tutor-report-monogram { width: 46px; height: 46px; font-size: .86rem; }
  .tutor-upgrade { grid-template-columns: 1fr; gap: 5px; }
  .tutor-upgrade-arrow { transform: rotate(90deg); height: 18px; }
  .tutor-report-line { grid-template-columns: 78px minmax(0, 1fr); gap: 8px; }
  .tutor-report-line span { letter-spacing: .04em; }
}
</style>
