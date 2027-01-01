<script setup lang="ts">
import {
  ArrowLeft,
  CircleStop,
  EyeOff,
  Lightbulb,
  LoaderCircle,
  Mic,
  PhoneOff,
  PanelRightClose,
  PanelRightOpen,
  RefreshCw,
  Square,
  Volume2,
  X,
} from 'lucide-vue-next'
import { useUiLanguage } from '../services/uiLanguage'
import type { TutorSession, TutorVoice } from '../services/tutor'
import { useTutorRoomSession } from '../composables/useTutorRoomSession'

const props = defineProps<{
  session: TutorSession
  voices: TutorVoice[]
  audioOnly?: boolean
}>()

const emit = defineEmits<{
  exit: []
  finished: [session: TutorSession]
}>()

const { t } = useUiLanguage()

const {
  turns, phase, asrPartial, rawAssistant, errorMessage, notice, warningMessage, blocked, disconnected,
  finishing, hint, hintLoading, briefOpen, audioOnly, transcriptEl, elapsedSeconds, audioOnlyText,
  role, topic, topicTitle, topicMeta, stageSubtitle, roleName, monogramText, liveAssistant,
  userTurnsCount, stageLine, stageSpeaker, stageState, primaryHint, elapsedLabel, targetLabel,
  canReplay, canHint, canEnd, onPrimaryDown, onPrimaryUp, onPrimaryClick, replayLast,
  requestHint, finishConversation, exitRoom, reconnect,
} = useTutorRoomSession(props, emit)
</script>

<template>
  <div class="tutor-room" :class="{ 'is-busy': finishing }">
    <header class="tutor-room-top">
      <button class="tutor-ghost-btn" type="button" @click="exitRoom">
        <ArrowLeft :size="17" />
        {{ t('Leave', '退出对话') }}
      </button>
      <div class="tutor-room-meta">
        <span class="tutor-time-chip">{{ elapsedLabel }} <small>/ {{ targetLabel }}</small></span>
        <span class="tutor-turn-chip">{{ t('Turn', '轮次') }} {{ userTurnsCount }}</span>
        <span v-if="audioOnly" class="tutor-mode-chip" :title="t('Audio-only mode was chosen before entering; it cannot be changed in the room.', '盲听模式是在进入房间前选定的，房间内不可修改。')">
          <EyeOff :size="14" aria-hidden="true" />{{ t('Audio only', '盲听模式') }}
        </span>
        <button v-if="!audioOnly" class="tutor-ghost-btn brief-toggle" type="button" :aria-expanded="briefOpen" @click="briefOpen = !briefOpen">
          <PanelRightClose v-if="briefOpen" :size="17" />
          <PanelRightOpen v-else :size="17" />
          {{ t('Scene brief', '场景简报') }}
        </button>
      </div>
    </header>

    <div v-if="errorMessage || warningMessage || notice" class="tutor-banner-stack">
      <div v-if="errorMessage" class="tutor-banner is-error" role="alert">
        <span>{{ errorMessage }}</span>
        <button v-if="disconnected" class="tutor-banner-action" type="button" @click="reconnect">
          <RefreshCw :size="14" />{{ t('Reconnect', '重新连接') }}
        </button>
        <button v-else class="tutor-banner-close" type="button" :aria-label="t('Dismiss', '关闭')" @click="errorMessage = ''"><X :size="15" /></button>
      </div>
      <div v-if="warningMessage" class="tutor-banner is-warning" role="status">
        <span>{{ warningMessage }}</span>
        <button class="tutor-banner-close" type="button" :aria-label="t('Dismiss', '关闭')" @click="warningMessage = ''"><X :size="15" /></button>
      </div>
      <div v-if="notice" class="tutor-banner is-note" role="status">{{ notice }}</div>
    </div>

    <div class="tutor-room-body" :class="{ 'is-audio-only': audioOnly }">
      <section class="tutor-stage card" :class="`phase-${phase}`" :aria-label="t('Conversation stage', '对话舞台')">
        <div class="tutor-stage-head">
          <span class="tutor-monogram is-large" aria-hidden="true">{{ monogramText }}</span>
          <div class="tutor-stage-title">
            <p class="eyebrow">{{ stageState }}</p>
            <h1>{{ roleName }}</h1>
            <p class="tutor-stage-sub">{{ stageSubtitle }}</p>
          </div>
          <span class="tutor-phase-badge" :class="`phase-${phase}`">
            <LoaderCircle v-if="phase === 'thinking'" :size="14" class="tutor-spin" />
            <span v-else class="tutor-phase-dot" aria-hidden="true"></span>
            {{ stageState }}
          </span>
        </div>

        <div class="tutor-now-card">
          <div class="tutor-now-head">
            <span class="tutor-line-who">{{ stageSpeaker }}</span>
            <span class="tutor-now-wave" :class="`phase-${phase}`" aria-hidden="true">
              <i></i><i></i><i></i><i></i><i></i>
            </span>
          </div>
          <p v-if="phase === 'thinking'" class="tutor-now-line is-thinking">
            <LoaderCircle :size="18" class="tutor-spin" /> {{ t('Putting the reply together…', '正在组织回应…') }}
          </p>
          <p v-else-if="audioOnly" class="tutor-now-line is-audio-only">
            <span class="tutor-audio-pulse" :class="`phase-${phase}`" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>
            <span>{{ audioOnlyText }}</span>
          </p>
          <p v-else class="tutor-now-line">{{ stageLine }}<span v-if="phase === 'listening' || phase === 'speaking'" class="tutor-caret" aria-hidden="true"></span></p>
        </div>

        <div ref="transcriptEl" class="tutor-transcript" aria-live="polite">
          <div v-if="audioOnly" class="tutor-transcript-hidden">
            <span class="tutor-transcript-hidden-icon" aria-hidden="true"><EyeOff :size="22" /></span>
            <strong>{{ t('Audio-only mode', '盲听模式') }}</strong>
            <p>{{ t('The script stays hidden for this session. The full transcript is still saved and will be available in the review afterwards.', '本场对话文字保持隐藏；结束后可在复盘里查看完整记录。') }}</p>
          </div>
          <template v-else>
            <p v-if="!turns.length && !asrPartial && !liveAssistant" class="tutor-transcript-empty">
              {{ t('The conversation will appear here like a script.', '对话会像剧本一样记录在这里。') }}
            </p>
            <article v-for="(turn, index) in turns" :key="turn.id || `turn-${index}`" class="tutor-line" :class="turn.role">
              <span class="tutor-line-who">{{ turn.role === 'user' ? t('YOU', '你') : roleName.toUpperCase() }}</span>
              <p>{{ turn.content }}</p>
            </article>
            <article v-if="asrPartial || phase === 'listening'" class="tutor-line user is-live">
              <span class="tutor-line-who">{{ t('YOU', '你') }}</span>
              <p>{{ asrPartial || t('Listening…', '正在听…') }}<span class="tutor-caret" aria-hidden="true"></span></p>
            </article>
            <article v-if="liveAssistant" class="tutor-line assistant is-live">
              <span class="tutor-line-who">{{ roleName.toUpperCase() }}</span>
              <p>{{ liveAssistant }}<span class="tutor-caret" aria-hidden="true"></span></p>
            </article>
          </template>
        </div>

        <div class="tutor-dock">
          <div class="tutor-dock-side">
            <button class="tutor-tool-btn" type="button" :disabled="!canReplay" :title="t('Replay the tutor’s last line', '重播 AI 上一句')" @click="replayLast">
              <Volume2 :size="18" /><span>{{ t('Replay', '重播上句') }}</span>
            </button>
            <button v-if="!audioOnly" class="tutor-tool-btn" type="button" :disabled="!canHint" :title="t('Suggest what to say next', '给我一个下一句提示')" @click="requestHint">
              <LoaderCircle v-if="hintLoading" :size="18" class="tutor-spin" />
              <Lightbulb v-else :size="18" /><span>{{ t('Hint', '提示') }}</span>
            </button>
          </div>

          <div class="tutor-talk-wrap">
            <button
              class="tutor-talk-btn"
              :class="`phase-${phase}`"
              type="button"
              data-tutor-talk
              :disabled="phase === 'thinking' || finishing || (blocked && phase === 'idle')"
              :aria-label="phase === 'speaking' ? t('Interrupt the tutor', '打断 AI 说话') : t('Hold to talk', '按住说话')"
              @pointerdown="onPrimaryDown"
              @pointerup="onPrimaryUp"
              @pointercancel="onPrimaryUp"
              @click="onPrimaryClick"
            >
              <CircleStop v-if="phase === 'speaking'" :size="28" :stroke-width="1.8" />
              <Mic v-else-if="phase === 'listening'" :size="28" :stroke-width="1.8" />
              <Square v-else-if="phase === 'thinking'" :size="22" :stroke-width="1.8" />
              <Mic v-else :size="28" :stroke-width="1.8" />
            </button>
            <span class="tutor-talk-label">{{ primaryHint }}</span>
          </div>

          <div class="tutor-dock-side is-end">
            <button class="tutor-tool-btn is-end" type="button" :disabled="!canEnd" @click="finishConversation">
              <PhoneOff :size="18" /><span>{{ t('End conversation', '结束对话') }}</span>
            </button>
          </div>
        </div>
      </section>

      <aside v-if="!audioOnly" class="tutor-brief card" :class="{ open: briefOpen }" :aria-label="t('Scene brief', '场景简报')">
        <header class="tutor-brief-head">
          <div>
            <p class="eyebrow">{{ t('Scene brief', '场景简报') }}</p>
            <h2>{{ topicTitle }}</h2>
            <p class="tutor-brief-meta">{{ topicMeta }}</p>
          </div>
          <button class="tutor-brief-close" type="button" :aria-label="t('Close brief', '收起简报')" @click="briefOpen = false"><X :size="17" /></button>
        </header>

        <p v-if="topic.description" class="tutor-brief-desc">{{ topic.description }}</p>
        <p v-else-if="!topic.title" class="tutor-brief-desc">{{ t('No fixed topic — talk about anything you like. The tutor will follow your lead.', '没有固定主题，想聊什么就聊什么；角色会跟着你的话题自然回应。') }}</p>

        <div v-if="topic.learner_goal" class="tutor-brief-block is-goal">
          <span>{{ t('Your goal', '你的目标') }}</span>
          <p>{{ topic.learner_goal }}</p>
        </div>

        <div class="tutor-brief-role">
          <span class="tutor-monogram" aria-hidden="true">{{ monogramText }}</span>
          <div>
            <strong>{{ roleName }} <small>{{ role.identity }}</small></strong>
            <p v-if="topic.ai_stance">{{ t('Their stance: ', '对方立场：') }}{{ topic.ai_stance }}</p>
          </div>
        </div>

        <div v-if="topic.key_phrases?.length" class="tutor-brief-block">
          <span>{{ t('Useful phrases', '关键句型') }}</span>
          <ul class="tutor-phrases">
            <li v-for="phrase in topic.key_phrases" :key="phrase">{{ phrase }}</li>
          </ul>
        </div>

        <div v-if="hint" class="tutor-hint">
          <span>{{ t('Try saying', '可以这样说') }}</span>
          <p>{{ hint.hint }}</p>
          <small v-if="hint.translation">{{ hint.translation }}</small>
        </div>

        <p class="tutor-brief-foot">{{ t('Transcripts stay on this device. Voice audio is not saved.', '对话只保存在本机；不会保存录音文件。') }}</p>
      </aside>
    </div>

    <div v-if="finishing" class="tutor-finishing" role="status">
      <LoaderCircle :size="22" class="tutor-spin" />
      <span>{{ t('Putting together your review…', '正在整理本场复盘…') }}</span>
    </div>
  </div>
</template>

<style scoped>
.tutor-room {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: var(--app-vh);
  max-height: var(--app-vh);
  padding: 18px clamp(16px, 2.4vw, 34px) 20px;
  overflow: hidden;
}
.tutor-room.is-busy .tutor-stage { opacity: .82; }

.tutor-room-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex: none;
}
.tutor-ghost-btn {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 8px 11px; border: 1px solid transparent; border-radius: 9px;
  background: transparent; color: var(--ink-soft); font-size: .82rem; font-weight: 600;
  white-space: nowrap;
}
.tutor-ghost-btn:hover { border-color: var(--line); background: var(--surface); color: var(--ink); }
.tutor-room-meta { display: flex; align-items: center; gap: 8px; flex: none; margin-left: auto; }
.tutor-time-chip, .tutor-turn-chip {
  padding: 6px 11px; border: 1px solid var(--line); border-radius: 999px;
  background: var(--surface); color: var(--ink); font-size: .78rem; font-variant-numeric: tabular-nums; white-space: nowrap;
}
.tutor-time-chip small { color: var(--muted); font-size: .7rem; margin-left: 2px; }
.tutor-turn-chip { color: var(--ink-soft); }
.brief-toggle { border-color: var(--line); background: var(--surface); }
.tutor-mode-chip {
  display: inline-flex; align-items: center; gap: 5px; padding: 6px 11px;
  border: 1px solid color-mix(in srgb, var(--marker) 72%, var(--line));
  border-radius: 999px; background: var(--marker-faint); color: var(--ink-soft);
  font-size: .76rem; font-weight: 600; white-space: nowrap; cursor: default;
}

.tutor-banner-stack { display: grid; gap: 6px; flex: none; }
.tutor-banner {
  display: flex; align-items: center; gap: 10px; padding: 9px 13px; border-radius: 10px;
  border: 1px solid var(--line); font-size: .82rem; line-height: 1.5;
}
.tutor-banner span { flex: 1; min-width: 0; }
.tutor-banner.is-error { background: var(--danger-soft); border-color: color-mix(in srgb, var(--danger) 36%, var(--line)); color: var(--danger); }
.tutor-banner.is-warning { background: var(--marker-faint); border-color: color-mix(in srgb, var(--marker) 55%, var(--line)); color: var(--ink-soft); }
.tutor-banner.is-note { background: var(--surface); color: var(--muted); justify-content: center; }
.tutor-banner-action, .tutor-banner-close {
  display: inline-flex; align-items: center; gap: 5px; border: 0; background: transparent; color: inherit;
  font-size: .78rem; font-weight: 600; padding: 3px 5px; border-radius: 6px; white-space: nowrap;
}
.tutor-banner-action:hover, .tutor-banner-close:hover { background: color-mix(in srgb, currentColor 12%, transparent); }

.tutor-room-body {
  display: grid; grid-template-columns: minmax(0, 1fr) 316px; gap: 16px;
  flex: 1; min-height: 0;
}
.tutor-room-body.is-audio-only { grid-template-columns: minmax(0, 1fr); }

.tutor-stage {
  display: flex; flex-direction: column; min-height: 0; gap: 14px;
  padding: 20px 22px 16px;
  background:
    linear-gradient(180deg, color-mix(in srgb, var(--surface) 96%, var(--marker) 4%), var(--surface) 34%);
  overflow: hidden;
}
.tutor-stage-head { display: flex; align-items: center; gap: 14px; flex: none; }
.tutor-monogram {
  display: inline-grid; place-items: center; width: 42px; height: 42px; flex: none;
  border-radius: 50%; background: var(--tutor-avatar-bg); color: var(--tutor-avatar-ink);
  font-family: var(--font-display); font-size: .88rem; font-weight: 700; letter-spacing: .02em;
  box-shadow: 3px 3px 0 0 var(--tutor-avatar-shadow), 4.5px 4.5px 0 0 var(--tutor-avatar-border);
}
.tutor-monogram.is-large { width: 58px; height: 58px; font-size: 1.08rem; box-shadow: 4px 4px 0 0 var(--tutor-avatar-shadow), 5.5px 5.5px 0 0 var(--tutor-avatar-border); }
.tutor-stage-title { min-width: 0; flex: 1; }
.tutor-stage-title .eyebrow { margin: 0 0 2px; color: var(--muted); font-size: .64rem; letter-spacing: .1em; }
.tutor-stage-title h1 { margin: 0; font-size: clamp(1.45rem, 2.1vw, 1.9rem); line-height: 1.12; letter-spacing: -.02em; }
.tutor-stage-sub { margin: 4px 0 0; color: var(--muted); font-size: .78rem; line-height: 1.5; overflow-wrap: anywhere; }
.tutor-phase-badge {
  display: inline-flex; align-items: center; gap: 6px; padding: 5px 10px; border-radius: 999px;
  border: 1px solid var(--line); background: var(--surface); color: var(--ink-soft);
  font-size: .72rem; font-weight: 700; letter-spacing: .02em; white-space: nowrap; flex: none;
}
.tutor-phase-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); }
.tutor-phase-badge.phase-listening { border-color: color-mix(in srgb, var(--marker) 70%, var(--line)); background: var(--marker-faint); color: var(--ink); }
.tutor-phase-badge.phase-listening .tutor-phase-dot { background: var(--ink); animation: tutor-pulse 1.1s ease-in-out infinite; }
.tutor-phase-badge.phase-speaking { border-color: var(--ink); background: var(--ink); color: var(--surface); }
.tutor-phase-badge.phase-speaking .tutor-phase-dot { background: var(--marker); animation: tutor-pulse 1.1s ease-in-out infinite; }
.tutor-phase-badge.phase-thinking .tutor-phase-dot { background: var(--muted); }

.tutor-now-card {
  position: relative; flex: none; padding: 14px 18px 16px; border-radius: 14px;
  border: 1px solid var(--line); background: var(--surface-raised);
  box-shadow: 4px 4px 0 var(--marker-faint);
}
.tutor-now-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 7px; }
.tutor-now-line {
  margin: 0; font-family: var(--font-display); font-size: clamp(1.08rem, 1.55vw, 1.38rem);
  line-height: 1.48; color: var(--ink); letter-spacing: -.005em;
  display: inline; white-space: pre-wrap; overflow-wrap: anywhere;
}
.tutor-now-line.is-thinking { display: inline-flex; align-items: center; gap: 8px; color: var(--muted); font-family: inherit; font-size: .9rem; }
.tutor-now-line.is-audio-only {
  display: flex; align-items: center; gap: 12px; margin: 0;
  font-family: var(--font-ui); font-size: .86rem; font-weight: 600; color: var(--ink-soft);
}
.tutor-audio-pulse { display: inline-flex; align-items: center; gap: 3px; height: 18px; flex: none; }
.tutor-audio-pulse i { display: block; width: 3px; height: 5px; border-radius: 2px; background: var(--muted); opacity: .5; }
.tutor-audio-pulse.phase-listening i,
.tutor-audio-pulse.phase-speaking i { background: var(--ink); opacity: .9; animation: tutor-wave 1s ease-in-out infinite; }
.tutor-audio-pulse.phase-listening i:nth-child(2), .tutor-audio-pulse.phase-speaking i:nth-child(2) { animation-delay: .12s; }
.tutor-audio-pulse.phase-listening i:nth-child(3), .tutor-audio-pulse.phase-speaking i:nth-child(3) { animation-delay: .24s; }
.tutor-audio-pulse.phase-listening i:nth-child(4), .tutor-audio-pulse.phase-speaking i:nth-child(4) { animation-delay: .36s; }
.tutor-audio-pulse.phase-listening i:nth-child(5), .tutor-audio-pulse.phase-speaking i:nth-child(5) { animation-delay: .48s; }
.tutor-now-wave { display: inline-flex; align-items: center; gap: 3px; height: 16px; }
.tutor-now-wave i { display: block; width: 3px; height: 5px; border-radius: 2px; background: var(--muted); opacity: .45; }
.tutor-now-wave.phase-listening i, .tutor-now-wave.phase-speaking i { background: var(--ink); opacity: .85; animation: tutor-wave 1s ease-in-out infinite; }
.tutor-now-wave.phase-listening i:nth-child(2), .tutor-now-wave.phase-speaking i:nth-child(2) { animation-delay: .12s; }
.tutor-now-wave.phase-listening i:nth-child(3), .tutor-now-wave.phase-speaking i:nth-child(3) { animation-delay: .24s; }
.tutor-now-wave.phase-listening i:nth-child(4), .tutor-now-wave.phase-speaking i:nth-child(4) { animation-delay: .36s; }
.tutor-now-wave.phase-listening i:nth-child(5), .tutor-now-wave.phase-speaking i:nth-child(5) { animation-delay: .48s; }
.tutor-caret { display: inline-block; width: 2px; height: 1em; margin-left: 3px; vertical-align: -.12em; background: var(--ink); animation: tutor-blink 1s steps(1) infinite; }

.tutor-transcript {
  flex: 1; min-height: 80px; overflow-y: auto; padding: 4px 4px 4px 2px;
  display: flex; flex-direction: column; gap: 14px; scrollbar-width: thin;
}
.tutor-transcript-empty { margin: auto 0; color: var(--muted); font-size: .82rem; text-align: center; }
.tutor-transcript-hidden {
  margin: auto; display: flex; flex-direction: column; align-items: center; gap: 8px;
  max-width: 420px; padding: 24px 18px; text-align: center;
}
.tutor-transcript-hidden-icon {
  display: grid; place-items: center; width: 46px; height: 46px; margin-bottom: 2px;
  border: 1px dashed var(--line-strong); border-radius: 50%; background: var(--surface-raised); color: var(--muted);
}
.tutor-transcript-hidden strong { color: var(--ink); font-family: var(--font-ui); font-size: .9rem; font-weight: 650; }
.tutor-transcript-hidden p { margin: 0; color: var(--muted); font-size: .78rem; line-height: 1.65; }
.tutor-line { display: grid; grid-template-columns: 104px minmax(0, 1fr); gap: 12px; align-items: baseline; }
.tutor-line-who {
  color: var(--muted); font-size: .64rem; font-weight: 700; letter-spacing: .1em;
  text-transform: uppercase; padding-top: 2px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.tutor-line p {
  margin: 0; font-size: .95rem; line-height: 1.66; color: var(--ink);
  overflow-wrap: anywhere; white-space: pre-wrap;
}
.tutor-line.assistant p { font-family: var(--font-display); font-size: 1.02rem; line-height: 1.55; }
.tutor-line.user p {
  justify-self: start; padding: 2px 7px 3px; margin-left: -7px; border-radius: 4px;
  background: linear-gradient(transparent 46%, var(--marker-soft) 46%, var(--marker-soft) 92%, transparent 92%);
}
.tutor-line.user.is-live p { background: linear-gradient(transparent 46%, var(--marker-faint) 46%, var(--marker-faint) 92%, transparent 92%); color: var(--ink-soft); }
.tutor-line.is-live p { color: var(--ink-soft); }

.tutor-dock {
  position: relative; flex: none; display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center; gap: 14px; padding: 12px 0 30px; border-top: 1px dashed var(--line);
}
.tutor-dock-side { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tutor-dock-side.is-end { justify-content: flex-end; }
.tutor-tool-btn {
  display: inline-flex; align-items: center; gap: 7px; padding: 8px 11px;
  border: 1px solid var(--line); border-radius: 10px; background: var(--surface);
  color: var(--ink-soft); font-size: .78rem; font-weight: 600; white-space: nowrap;
  transition: border-color .15s ease, color .15s ease, background-color .15s ease;
}
.tutor-tool-btn:hover:not(:disabled) { border-color: var(--ink); color: var(--ink); background: var(--surface-raised); }
.tutor-tool-btn:disabled { opacity: .42; cursor: not-allowed; }
.tutor-tool-btn.is-end { color: var(--danger); border-color: color-mix(in srgb, var(--danger) 34%, var(--line)); }
.tutor-tool-btn.is-end:hover:not(:disabled) { border-color: var(--danger); background: var(--danger-soft); color: var(--danger); }

.tutor-talk-wrap { position: relative; display: flex; align-items: center; justify-content: center; }
.tutor-talk-btn {
  position: relative; display: grid; place-items: center;
  width: 72px; height: 72px; border-radius: 50%;
  border: 0; background: var(--tutor-avatar-bg); color: var(--tutor-avatar-ink);
  box-shadow: 4px 4px 0 0 var(--tutor-avatar-shadow), 5.25px 5.25px 0 0 var(--tutor-avatar-border);
  touch-action: none; user-select: none; -webkit-user-select: none;
  transition: transform .1s ease, background-color .15s ease, color .15s ease, box-shadow .1s ease;
}
.tutor-talk-btn:hover:not(:disabled):not(.phase-listening) { transform: translateY(-1px); }
.tutor-talk-btn:active:not(:disabled) {
  transform: translate(3.5px, 3.5px);
  box-shadow: 0.5px 0.5px 0 0 var(--tutor-avatar-shadow), 1.75px 1.75px 0 0 var(--tutor-avatar-border);
}
.tutor-talk-btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 4px; }
.tutor-talk-btn:disabled { opacity: .55; cursor: not-allowed; }
.tutor-talk-btn.phase-listening {
  background: var(--marker); color: #172033;
  transform: translate(3.5px, 3.5px);
  box-shadow: 0.5px 0.5px 0 0 var(--tutor-avatar-shadow), 1.75px 1.75px 0 0 var(--tutor-avatar-border);
}
.tutor-talk-btn.phase-speaking { background: var(--tutor-avatar-bg); color: var(--tutor-avatar-ink); }
.tutor-talk-btn.phase-thinking { background: var(--surface); color: var(--muted); border-color: var(--line-strong); box-shadow: none; }
.tutor-talk-label {
  position: absolute; top: calc(100% + 13px); left: 50%; transform: translateX(-50%);
  width: max-content; max-width: 230px; color: var(--muted); font-size: .7rem; line-height: 1.4; text-align: center;
}

.tutor-brief {
  display: flex; flex-direction: column; gap: 13px; min-height: 0; overflow-y: auto;
  padding: 18px 18px 16px; background: var(--surface);
}
.tutor-brief-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.tutor-brief-head .eyebrow { margin: 0 0 4px; color: var(--muted); font-size: .64rem; letter-spacing: .12em; }
.tutor-brief-head h2 { margin: 0; font-size: 1.25rem; line-height: 1.2; letter-spacing: -.01em; }
.tutor-brief-meta { margin: 5px 0 0; color: var(--muted); font-size: .72rem; }
.tutor-brief-close { display: none; border: 0; background: transparent; color: var(--muted); padding: 4px; border-radius: 6px; }
.tutor-brief-desc { margin: 0; color: var(--ink-soft); font-size: .82rem; line-height: 1.65; }
.tutor-brief-block { display: grid; gap: 5px; }
.tutor-brief-block > span, .tutor-hint > span {
  color: var(--muted); font-size: .64rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase;
}
.tutor-brief-block p { margin: 0; font-size: .82rem; line-height: 1.6; color: var(--ink-soft); }
.tutor-brief-block.is-goal { padding: 10px 11px; border-left: 3px solid var(--marker); border-radius: 0 8px 8px 0; background: var(--marker-faint); }
.tutor-brief-block.is-goal p { color: var(--ink); }
.tutor-brief-role { display: flex; gap: 10px; align-items: flex-start; padding: 11px 0; border-top: 1px dashed var(--line); border-bottom: 1px dashed var(--line); }
.tutor-brief-role strong { display: block; font-size: .86rem; color: var(--ink); }
.tutor-brief-role strong small { font-weight: 500; color: var(--muted); margin-left: 4px; font-size: .72rem; }
.tutor-brief-role p { margin: 4px 0 0; color: var(--muted); font-size: .76rem; line-height: 1.55; }
.tutor-phrases { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.tutor-phrases li {
  padding: 6px 9px; border: 1px solid var(--line); border-radius: 8px;
  background: var(--surface-raised); color: var(--ink-soft); font-size: .78rem; line-height: 1.45;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
.tutor-hint { padding: 11px 12px; border: 1px solid color-mix(in srgb, var(--marker) 60%, var(--line)); border-radius: 11px; background: var(--marker-faint); display: grid; gap: 5px; }
.tutor-hint p { margin: 0; font-family: var(--font-display); font-size: .98rem; line-height: 1.45; color: var(--ink); }
.tutor-hint small { color: var(--muted); font-size: .74rem; line-height: 1.5; }
.tutor-brief-foot { margin: auto 0 0; padding-top: 9px; color: var(--muted); font-size: .68rem; line-height: 1.55; border-top: 1px dashed var(--line); }

.tutor-finishing {
  position: absolute; inset: 0; display: grid; place-content: center; justify-items: center; gap: 10px;
  background: color-mix(in srgb, var(--bg) 72%, transparent); backdrop-filter: blur(4px);
  color: var(--ink); font-size: .9rem; font-weight: 600; z-index: 5;
}
.tutor-spin { animation: tutor-rotate 1s linear infinite; }
@keyframes tutor-rotate { to { transform: rotate(360deg); } }
@keyframes tutor-pulse { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: .35; transform: scale(.82); } }
@keyframes tutor-blink { 50% { opacity: 0; } }
@keyframes tutor-wave { 0%, 100% { height: 5px; } 50% { height: 15px; } }

@media (max-width: 1180px) {
  .tutor-room-body { grid-template-columns: minmax(0, 1fr) 280px; }
}
@media (max-width: 1020px) {
  .tutor-room { height: auto; max-height: none; min-height: var(--app-vh); padding: 12px 12px 96px; overflow: visible; }
  .tutor-room-body { grid-template-columns: minmax(0, 1fr); }
  .tutor-stage { min-height: 72vh; }
  .tutor-brief { display: none; }
  .tutor-brief.open {
    display: flex; position: fixed; right: 12px; bottom: 86px; left: 12px; z-index: 40;
    max-height: 62vh; border-radius: 16px; box-shadow: var(--shadow);
  }
  .tutor-brief.open .tutor-brief-close { display: inline-flex; }
  .tutor-room-top { flex-wrap: wrap; }
}
@media (max-width: 700px) {
  .tutor-stage { padding: 16px 14px 12px; }
  .tutor-room-meta { flex-wrap: wrap; justify-content: flex-end; }
  .tutor-stage-head { align-items: flex-start; }
  .tutor-phase-badge { display: none; }
  .tutor-line { grid-template-columns: 82px minmax(0, 1fr); gap: 8px; }
  .tutor-line-who { letter-spacing: .04em; }
  .tutor-dock { grid-template-columns: 1fr; justify-items: center; gap: 10px; padding-bottom: 0; }
  .tutor-dock-side { order: 2; justify-content: center; }
  .tutor-dock-side.is-end { order: 3; justify-content: center; }
  .tutor-talk-wrap { order: 1; flex-direction: column; gap: 13px; }
  .tutor-talk-label { position: static; transform: none; width: auto; }
  .tutor-talk-btn { width: 66px; height: 66px; }
}
@media (max-height: 720px) and (min-width: 1021px) {
  .tutor-room { height: auto; max-height: none; min-height: var(--app-vh); overflow: visible; }
  .tutor-stage { min-height: 640px; }
}
@media (prefers-reduced-motion: reduce) {
  .tutor-now-wave i, .tutor-phase-dot, .tutor-audio-pulse i, .tutor-caret { animation: none !important; }
}
</style>
