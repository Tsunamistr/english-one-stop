<script setup lang="ts">
import { CheckSquare, MoveRight, Play, Trash2, X } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { del, get, post } from '../api'
import { confirmDialog } from '../platform/dialogs'
import OptionSheet from '../components/OptionSheet.vue'
import QuestionBankSwitcher from '../components/QuestionBankSwitcher.vue'
import { loadQuestionBankProfiles, questionBankProfilesState } from '../services/questionBankProfiles'
import { displayPaperTitle, displaySubject } from '../services/displayLabels'

const router = useRouter()
const emptyHint = 'Import a Word paper or an ESQ package from Import first.'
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
    title: 'Restart this paper?',
    message: [
      'Your unfinished attempt for this paper will be discarded.',
      'Submitted scores and completed history stay unchanged.',
    ],
    confirmLabel: 'Restart',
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
    error.value = 'Create another question bank first.'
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
    title: `Move ${selectedIds.value.size} selected ${selectedIds.value.size === 1 ? 'paper' : 'papers'} to Trash?`,
    message: [
      'They will no longer appear in the current question bank.',
      'Items stay in Trash for seven days and can be restored during that time.',
    ],
    confirmLabel: 'Move to Trash',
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
    <div class="page-head"><div><h1>Library</h1><span class="muted">Practice by year</span></div></div>
    <QuestionBankSwitcher class="library-bank-switcher" @changed="loadPapers">
      <template #actions>
        <span v-if="batchMode" class="bank-batch-status">{{ selectedIds.size }} selected</span>
        <button v-if="!batchMode" class="button secondary compact" type="button" @click="batchMode=true"><CheckSquare :size="16" />Select</button>
        <template v-else>
          <button class="button secondary compact" type="button" :disabled="!selectedIds.size" @click="moveSelected"><MoveRight :size="16" />Move</button>
          <button class="button ghost danger compact" type="button" :disabled="!selectedIds.size" @click="deleteSelected"><Trash2 :size="16" />Move to Trash</button>
          <button class="button ghost compact" type="button" @click="leaveBatch"><X :size="16" />Cancel</button>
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
        <label v-if="batchMode" class="selection-option" @click.stop @pointerdown.stop><input type="checkbox" :checked="selectedIds.has(paper.id)" aria-label="Select paper" @change="togglePaper(paper.id)"><span>Select</span></label>
        <div class="paper-card-head"><span v-if="paper.active_session_id" class="pill">In progress · {{ paper.active_done }}/{{ paper.unit_count }} units</span><span v-else-if="paper.last_score != null" class="pill">{{ scoreText(paper) }}</span></div>
        <h3>{{ displayPaperTitle(paper.title) }}</h3>
        <p class="lead">{{ displaySubject(paper.subject) }} · {{ paper.unit_count }} units · {{ paper.question_count }} questions</p>
        <div class="paper-actions">
          <button class="button paper-primary-action" :class="{ secondary: !paper.active_session_id }" :disabled="paper.status !== 'published' || batchMode" @click.stop="startPaper(paper.id)"><Play :size="16" />{{ paper.active_session_id ? 'Continue' : 'Start paper' }}</button>
          <button v-if="paper.active_session_id" class="button ghost paper-restart-action" :disabled="batchMode" @click.stop="restartPaper(paper.id)">Restart</button>
        </div>
      </article>
    </div>
    <div v-else class="card empty illustrated-empty">
      <img src="/assets/quiet-study-empty.webp" alt="" />
      <strong>Your library is empty</strong>
      <p>{{ emptyHint }}</p>
      <RouterLink class="button compact empty-action" to="/imports">Open Import</RouterLink>
    </div>

    <section v-if="moveDialogOpen" class="app-overlay" role="presentation" @click.self="moveDialogOpen=false">
      <div class="app-dialog" role="dialog" aria-modal="true" aria-labelledby="move-dialog-title">
        <header class="app-dialog-head"><h2 id="move-dialog-title">Move to another question bank</h2></header>
        <div class="app-dialog-body">
          <p>Move {{ selectedIds.size }} selected {{ selectedIds.size === 1 ? 'paper' : 'papers' }} to the target bank. You can keep practising there right away.</p>
          <OptionSheet v-model="moveTargetId" :items="moveTargets().map(item => ({ value: Number(item.id), label: item.name }))" title="Choose target question bank" />
        </div>
        <footer class="app-dialog-actions">
          <button class="button secondary" type="button" @click="moveDialogOpen=false">Cancel</button>
          <button class="button" type="button" @click="confirmMoveSelected">Move</button>
        </footer>
      </div>
    </section>
  </div>
</template>
