<script setup lang="ts">
import { CheckSquare, LibraryBig, MoveRight, PenLine, Play, Trash2, X } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { del, get, post } from '../api'
import { confirmDialog } from '../platform/dialogs'
import OptionSheet from '../components/OptionSheet.vue'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import { loadQuestionBankProfiles, questionBankProfilesState } from '../services/questionBankProfiles'
import { displayPaperTitle, displaySubject } from '../services/displayLabels'
import { useUiLanguage } from '../services/uiLanguage'

const router = useRouter()
const { t } = useUiLanguage()
const emptyHint = computed(() => t('Import a Word paper or an ESQ package from Import first.', '请先到「导入题库」上传 Word 真题或 ESQ 题库包。'))
const papers = ref<any[]>([])
const error = ref('')
const batchMode = ref(false)
const selectedIds = ref<Set<number>>(new Set())
const moveDialogOpen = ref(false)
const moveTargetId = ref<number>(0)
let holdTimer: number | null = null

async function loadPapers() {
  selectedIds.value = new Set()
  try { papers.value = await get('/papers') } catch (e) { error.value = String(e) }
}

onMounted(async () => {
  await Promise.all([loadPapers(), loadQuestionBankProfiles()])
})

async function startPaper(id: number) {
  try {
    const session: any = await post('/practice/sessions', {
      mode: 'paper', paper_id: id, shuffle_options: true,
    })
    router.push(`/practice/${session.id}`)
  } catch (e) { error.value = String(e) }
}

async function restartPaper(id: number) {
  const confirmed = await confirmDialog({
    title: t('Restart this paper?', '重新开始这套试卷？'),
    message: [
      t('Your unfinished attempt for this paper will be discarded.', '重新开始会作废上一次未完成的练习进度。'),
      t('Submitted scores and completed history stay unchanged.', '已提交判分的历史成绩保留不变。'),
    ],
    confirmLabel: t('Restart', '重新开始'),
  })
  if (!confirmed) return
  try {
    const session: any = await post('/practice/sessions', {
      mode: 'paper', paper_id: id, shuffle_options: true, force_new: true,
    })
    router.push(`/practice/${session.id}`)
  } catch (e) { error.value = String(e) }
}

function scoreText(paper: any) {
  const fmt = (value: number) => (Number.isFinite(value) && Number.isInteger(value) ? String(value) : value.toFixed(1))
  return `${fmt(Number(paper.last_score) || 0)}/${fmt(Number(paper.last_max_score) || 0)}`
}

function togglePaper(id: number) {
  if (!batchMode.value) return
  const next = new Set(selectedIds.value)
  next.has(id) ? next.delete(id) : next.add(id)
  selectedIds.value = next
}

function beginHold(id: number) {
  if (holdTimer !== null) window.clearTimeout(holdTimer)
  holdTimer = window.setTimeout(() => {
    batchMode.value = true
    togglePaper(id)
  }, 520)
}

function cancelHold() {
  if (holdTimer !== null) window.clearTimeout(holdTimer)
  holdTimer = null
}

function leaveBatch() {
  batchMode.value = false
  selectedIds.value = new Set()
}

const moveTargets = () => questionBankProfilesState.items.filter(
  item => Number(item.id) !== questionBankProfilesState.activeId,
)

async function moveSelected() {
  const targets = moveTargets()
  if (!targets.length) {
    error.value = t('Create another question bank first.', '请先新建另一个题库配置')
    return
  }
  moveTargetId.value = Number(targets[0].id)
  moveDialogOpen.value = true
}

async function confirmMoveSelected() {
  const targetId = Number(moveTargetId.value)
  if (!moveTargets().some(item => Number(item.id) === targetId)) return
  moveDialogOpen.value = false
  try {
    await post('/papers/batch-move', {
      paper_ids: [...selectedIds.value],
      target_profile_id: targetId,
    })
    leaveBatch()
    await loadPapers()
  } catch (cause) {
    error.value = String(cause)
  }
}

async function deleteSelected() {
  if (!selectedIds.value.size) return
  const confirmed = await confirmDialog({
    title: t(`Move ${selectedIds.value.size} selected ${selectedIds.value.size === 1 ? 'paper' : 'papers'} to Trash?`, `将选中的 ${selectedIds.value.size} 套试卷移入回收站？`),
    message: [
      t('They will no longer appear in the current question bank.', '移动后这些试卷不再出现在当前题库练习列表。'),
      t('Items stay in Trash for seven days and can be restored during that time.', '内容将在回收站保留七天，期间可以恢复。'),
    ],
    confirmLabel: t('Move to Trash', '移入回收站'),
    danger: true,
  })
  if (!confirmed) return
  try {
    for (const id of selectedIds.value) await del(`/papers/${id}`)
    leaveBatch()
    await loadPapers()
  } catch (cause) {
    error.value = String(cause)
  }
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div><h1>{{ t('Library', '题库与练习') }}</h1><span class="muted">{{ t('Practice by year', '按年份练习') }}</span></div>
      <RouterLink class="button secondary compact" to="/subjective"><PenLine :size="16" />{{ t('Writing bank', '写作题管理') }}</RouterLink>
    </div>
    <QuestionBankSwitcher class="library-bank-switcher" @changed="loadPapers">
      <template #actions>
        <span v-if="batchMode" class="bank-batch-status">{{ selectedIds.size }} {{ t('selected', '套已选') }}</span>
        <button v-if="!batchMode" class="button secondary compact" type="button" @click="batchMode=true"><CheckSquare :size="16" />{{ t('Select', '批量管理') }}</button>
        <template v-else>
          <button class="button secondary compact" type="button" :disabled="!selectedIds.size" @click="moveSelected"><MoveRight :size="16" />{{ t('Move', '移动') }}</button>
          <button class="button ghost danger compact" type="button" :disabled="!selectedIds.size" @click="deleteSelected"><Trash2 :size="16" />{{ t('Move to Trash', '移入回收站') }}</button>
          <button class="button ghost compact" type="button" @click="leaveBatch"><X :size="16" />{{ t('Cancel', '取消') }}</button>
        </template>
      </template>
    </QuestionBankSwitcher>
    <div v-if="error" class="warning">{{ error }}</div>
    <div v-if="papers.length" class="grid grid-3">
      <article
        class="card paper-card selectable"
        :class="{ selected: selectedIds.has(paper.id) }"
        v-for="paper in papers"
        :key="paper.id"
        @pointerdown="beginHold(paper.id)"
        @pointerup="cancelHold"
        @pointerleave="cancelHold"
        @click="togglePaper(paper.id)"
      >
        <label v-if="batchMode" class="selection-option" @click.stop @pointerdown.stop><input type="checkbox" :checked="selectedIds.has(paper.id)" :aria-label="t('Select paper', '选择题库')" @change="togglePaper(paper.id)"><span>{{ t('Select', '选择题库') }}</span></label>
        <div class="paper-card-head"><span v-if="paper.active_session_id" class="pill">{{ t('In progress', '进行中') }} · {{ t('done', '已做') }} {{ paper.active_done }}/{{ paper.unit_count }} {{ t('units', '篇') }}</span><span v-else-if="paper.last_score != null" class="pill">{{ scoreText(paper) }}</span></div>
        <h3>{{ displayPaperTitle(paper.title) }}</h3>
        <p class="lead">{{ displaySubject(paper.subject) }} · {{ paper.unit_count }} {{ t('units', '篇') }} · {{ paper.question_count }} {{ t('questions', '题') }}</p>
        <div class="paper-actions">
          <button class="button paper-primary-action" :class="{ secondary: !paper.active_session_id }" :disabled="paper.status !== 'published' || batchMode" @click.stop="startPaper(paper.id)"><span class="paper-action-icon" aria-hidden="true"><Play :size="16" /></span>{{ paper.active_session_id ? t('Continue', '继续练习') : t('Start paper', '开始整卷') }}</button>
          <button v-if="paper.active_session_id" class="button ghost paper-restart-action" :disabled="batchMode" @click.stop="restartPaper(paper.id)">{{ t('Restart', '重新开始') }}</button>
        </div>
      </article>
    </div>
    <div v-else class="card empty illustrated-empty">
      <span class="empty-icon" aria-hidden="true"><LibraryBig :size="22" /></span>
      <strong>{{ t('Your library is empty', '题库还是空的') }}</strong>
      <p>{{ emptyHint }}</p>
      <RouterLink class="button compact empty-action" to="/imports">{{ t('Open Import', '前往导入题库') }}</RouterLink>
    </div>

    <section v-if="moveDialogOpen" class="app-overlay" role="presentation" @click.self="moveDialogOpen=false">
      <div class="app-dialog" role="dialog" aria-modal="true" aria-labelledby="move-dialog-title">
        <header class="app-dialog-head"><h2 id="move-dialog-title">{{ t('Move to another question bank', '移动到哪个题库配置？') }}</h2></header>
        <div class="app-dialog-body">
          <p>{{ t('Move', '将选中的') }} {{ selectedIds.size }} {{ t(selectedIds.size === 1 ? 'selected paper' : 'selected papers', '套试卷') }} {{ t('to the target bank. You can keep practising there right away.', '移动到目标配置；移动后可在该配置下继续练习。') }}</p>
          <OptionSheet v-model="moveTargetId" :items="moveTargets().map(item => ({ value: Number(item.id), label: item.name }))" :title="t('Choose target question bank', '选择目标题库配置')" />
        </div>
        <footer class="app-dialog-actions">
          <button class="button secondary" type="button" @click="moveDialogOpen=false">{{ t('Cancel', '取消') }}</button>
          <button class="button" type="button" @click="confirmMoveSelected">{{ t('Move', '移动') }}</button>
        </footer>
      </div>
    </section>
  </div>
</template>
