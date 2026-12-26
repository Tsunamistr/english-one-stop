<script setup lang="ts">
import { ArrowRight, BookOpen, Check, ListChecks, Play, RotateCcw } from 'lucide-vue-next'
import { computed } from 'vue'
import { displayPaperTitle } from '../services/displayLabels'

type StudyTodos = { profile_id: number; resume_session: { id: number; mode: string; title: string } | null; review_count: number; frequent_count: number }
// 首页已经用 /startup 的同一批聚合算出了这三张卡片，组件只负责渲染：自己再发
// 一次 /study-todos 会让续练、待复习词汇、高频错题聚合在同一块屏幕上跑两遍。
const props = withDefaults(defineProps<{ tasks?: StudyTodos | null; failed?: boolean }>(), { tasks: null, failed: false })
defineEmits<{ retry: [] }>()
const hasAnyTask = computed(() => {
  const tasks = props.tasks
  return !!tasks && (!!tasks.resume_session || Number(tasks.review_count) > 0 || Number(tasks.frequent_count) > 0)
})
</script>

<template>
  <section class="study-todos" aria-labelledby="study-todos-title">
    <div class="todos-heading"><h2 id="study-todos-title">Today</h2></div>
    <div v-if="failed" class="todos-status" role="status">Today’s plan could not be loaded<button class="button ghost compact" type="button" @click="$emit('retry')"><RotateCcw :size="15" />Retry</button></div>
    <div v-else-if="!tasks" class="todos-grid todos-skeleton" role="status" aria-busy="true" aria-label="Loading today’s plan">
      <div v-for="index in 2" :key="index" class="todo-item skeleton-item" aria-hidden="true"><span class="skeleton-block"></span><span class="todo-copy"><span class="skeleton-line wide"></span><span class="skeleton-line"></span></span></div>
    </div>
    <div v-else-if="!hasAnyTask" class="todos-empty">
      <span class="todos-empty-icon" aria-hidden="true"><Check :size="17" /></span>
      <p><strong>You’re all caught up</strong><span>Pick a section below, or open a paper from the library.</span></p>
    </div>
    <div v-else class="todos-grid" :class="{ 'has-resume': tasks.resume_session }">
      <RouterLink v-if="tasks.resume_session" :to="`/practice/${tasks.resume_session.id}`" class="todo-item resume-task"><Play :size="20" /><span class="todo-copy"><strong>Continue practice</strong><span>{{ displayPaperTitle(tasks.resume_session.title) || 'Unfinished session' }}</span></span><ArrowRight :size="18" /></RouterLink>
      <RouterLink to="/vocabulary?review=scheduled&scope=current" class="todo-item"><BookOpen :size="20" /><span class="todo-copy"><strong>Words due for review <b v-if="tasks.review_count > 0">{{ tasks.review_count }}</b></strong><span>{{ tasks.review_count ? 'Start review' : 'No words due' }}</span></span><ArrowRight :size="18" /></RouterLink>
      <RouterLink to="/wrong?view=frequent" class="todo-item"><ListChecks :size="20" /><span class="todo-copy"><strong>Frequent mistakes <b v-if="tasks.frequent_count > 0">{{ tasks.frequent_count }}</b></strong><span>{{ tasks.frequent_count ? 'Review mistakes' : 'No frequent mistakes' }}</span></span><ArrowRight :size="18" /></RouterLink>
    </div>
  </section>
</template>

<style scoped>
.study-todos{display:grid;gap:12px;padding:0;background:none}.todos-heading{display:flex;align-items:center;justify-content:space-between;gap:12px}.todos-heading h2{margin:0;font-family:var(--font-display);font-size:1.35rem;font-weight:600;line-height:1.4;letter-spacing:-.01em}.todos-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.todos-grid.has-resume{grid-template-columns:repeat(3,minmax(0,1fr))}.todo-item{display:flex;align-items:center;gap:12px;min-width:0;min-height:84px;padding:16px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--ink);text-decoration:none}.todo-item:hover{border-color:var(--primary)}.todo-item>svg{flex-shrink:0;color:var(--primary)}.todo-item>svg:last-child{margin-left:auto}.todo-copy{display:grid;gap:6px;min-width:0}.todo-copy strong{font-size:1rem;line-height:1.5;overflow-wrap:anywhere}.todo-copy b{font-size:1.15rem;margin-left:6px;color:var(--primary)}.todo-copy>span{font-size:.85rem;line-height:1.5;color:var(--muted);overflow-wrap:anywhere}.todos-status{display:flex;align-items:center;gap:12px;min-height:84px;color:var(--muted)}@media(max-width:760px){.todos-grid.has-resume{grid-template-columns:repeat(2,minmax(0,1fr))}.resume-task{grid-column:1/-1}.todo-item{padding:12px;gap:8px}}@media(max-width:420px){.todos-grid,.todos-grid.has-resume{grid-template-columns:1fr}}
.todos-skeleton .todo-item{cursor:default}.todos-skeleton .todo-item:hover{border-color:var(--line)}.skeleton-block{flex:none;width:20px;height:20px;border-radius:6px;background:var(--line)}.skeleton-line{display:block;height:12px;border-radius:6px;background:var(--line)}.skeleton-line.wide{width:132px}
.todos-empty{display:flex;align-items:center;gap:12px;min-height:64px;padding:13px 20px;border:1px solid var(--line);border-radius:var(--radius-lg);background:var(--surface-solid)}
.todos-empty-icon{display:grid;place-items:center;flex:none;width:34px;height:34px;border-radius:10px;background:var(--primary-faint);color:var(--primary)}
.todos-empty p{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px;margin:0;font-size:.84rem;line-height:1.55;color:var(--muted)}
.todos-empty strong{color:var(--ink);font-size:.94rem;font-weight:600}
@media(max-width:760px){.todos-empty{padding:12px 15px;gap:10px}.todos-empty p{display:grid;gap:1px;font-size:.8rem}}
</style>
