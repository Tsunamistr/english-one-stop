<script setup lang="ts">
import { Award, CheckCircle2, ChevronRight, X } from 'lucide-vue-next'
import { computed } from 'vue'
import { formatScore, summarizePaper } from '../services/practiceFormat'

const props = withDefaults(defineProps<{
  session: any
  mode: 'unit' | 'session'
  unitId: number | null
  subjectiveItems?: any[]
}>(), { subjectiveItems: () => [] })

const emit = defineEmits<{
  close: []
  continuePending: [unitId: number]
  openUnit: [unitId: number]
  wrongBook: []
  openSubjectiveReview: [questionId: number]
}>()

const resultUnit = computed(() =>
  props.session?.units?.find((unit: any) => unit.id === props.unitId)
  || props.session?.units?.[0]
  || null,
)

const paperSummary = computed(() => summarizePaper(props.session, props.subjectiveItems))
const overallResult = computed(() =>
  props.session?.status === 'submitted' ? paperSummary.value.objective : null,
)

function subjectiveStatusText(attempt: any) {
  if (!attempt || !attempt.status || attempt.status === 'draft' || attempt.status === 'submitted') return '未提交'
  if (attempt.status === 'grading') return 'AI 评分中…'
  if (attempt.status === 'failed') return '评分失败'
  return attempt.band || 'AI 参考分'
}

const hasPendingUnits = computed(() =>
  Boolean(props.session?.units?.some((unit: any) => !unit.submission?.submitted)),
)
</script>

<template>
  <section
    class="result-overlay"
    role="dialog"
    aria-modal="true"
    aria-labelledby="practice-result-title"
    @click.self="emit('close')"
  >
    <div class="result-dialog card">
      <button
        class="result-dialog-close"
        type="button"
        aria-label="关闭成绩面板"
        @click="emit('close')"
      >
        <X :size="19" />
      </button>

      <template v-if="mode === 'unit' && resultUnit?.submission?.submitted">
        <div class="result-dialog-heading">
          <span class="result-icon"><CheckCircle2 :size="27" /></span>
          <div>
            <span class="eyebrow">UNIT COMPLETE</span>
            <h2 id="practice-result-title">{{ resultUnit.title }}已提交</h2>
            <p>本篇成绩已保存，其他篇目仍可继续作答。</p>
          </div>
        </div>
        <div class="result-score-hero">
          <span>本篇得分</span>
          <strong>
            {{ formatScore(resultUnit.submission.score) }}
            <small>/ {{ formatScore(resultUnit.submission.max_score) }}</small>
          </strong>
        </div>
        <div class="result-stat-grid">
          <div class="result-stat correct">
            <span>答对</span>
            <strong>{{ resultUnit.submission.correct_count ?? 0 }}</strong>
            <small>共 {{ resultUnit.submission.question_count ?? resultUnit.questions.length }} 题</small>
          </div>
          <div class="result-stat wrong">
            <span>答错</span>
            <strong>{{ resultUnit.submission.wrong_count ?? 0 }}</strong>
            <small>{{ resultUnit.submission.wrong_count ? '已自动加入错题本' : '本篇全部答对' }}</small>
          </div>
        </div>
        <div class="result-dialog-actions">
          <button class="button secondary" type="button" @click="emit('close')">
            查看本篇对错
          </button>
          <button
            v-if="hasPendingUnits"
            class="button"
            type="button"
            @click="emit('continuePending', resultUnit.id)"
          >
            继续下一篇<ChevronRight :size="16" />
          </button>
          <button v-else class="button" type="button" @click="emit('close')">
            完成
          </button>
        </div>
      </template>

      <template v-else-if="overallResult">
        <div class="result-dialog-heading">
          <span class="result-icon paper"><Award :size="29" /></span>
          <div>
            <span class="eyebrow">PAPER COMPLETE</span>
            <h2 id="practice-result-title">{{ session.units[0]?.year || '' }} 年整卷成绩</h2>
            <p v-if="paperSummary.subjective.pending">客观题已判分，主观题 AI 参考评分中，结果会自动更新。</p>
            <p v-else-if="paperSummary.subjective.failed">部分主观题评分未完成，可点进复盘查看并重新评分。</p>
            <p v-else-if="paperSummary.hasSubjective">客观题与主观题均已评分，主观题分数仅供参考。</p>
            <p v-else>所有客观题已判分，各篇成绩如下。</p>
          </div>
        </div>
        <div class="paper-result-overview">
          <div class="result-score-hero paper">
            <span>{{ paperSummary.subjective.pending ? '整卷当前总分（主观题评分中）' : '整卷总分' }}</span>
            <strong>
              {{ formatScore(paperSummary.totalScore) }}
              <small>/ {{ formatScore(paperSummary.totalMax) }}</small>
            </strong>
          </div>
          <div class="paper-result-counts">
            <span v-if="!paperSummary.hasSubjective"><b>{{ overallResult.correct_count }}</b> 题答对</span>
            <span v-if="!paperSummary.hasSubjective"><b>{{ overallResult.wrong_count }}</b> 题答错</span>
            <span>共 {{ overallResult.question_count }} 道客观题</span>
            <template v-if="paperSummary.hasSubjective">
              <span>客观题 <b>{{ formatScore(paperSummary.objective.score) }}</b> / {{ formatScore(paperSummary.objective.max_score) }}</span>
              <span>主观题 <b>{{ formatScore(paperSummary.subjective.score) }}</b> / {{ formatScore(paperSummary.subjective.max_score) }}</span>
            </template>
          </div>
        </div>
        <p v-if="paperSummary.hasSubjective" class="paper-result-subjective-note">
          主观题为 AI 参考分，不等于官方阅卷。已出分 {{ paperSummary.subjective.graded }} 题<template v-if="paperSummary.subjective.pending"> · 评分中 {{ paperSummary.subjective.pending }} 题</template><template v-if="paperSummary.subjective.failed"> · 失败 {{ paperSummary.subjective.failed }} 题</template>。
        </p>
        <template v-if="subjectiveItems.length">
          <h3 class="result-list-title">主观题 · AI 参考评分 <small>点击查看评分报告与 AI 复盘</small></h3>
          <div class="unit-result-list" aria-label="主观题成绩">
            <button
              v-for="item in subjectiveItems"
              :key="'subjective-' + item.question.id"
              type="button"
              class="unit-result-row subjective-result-row"
              @click="emit('openSubjectiveReview', item.question.id)"
            >
              <span class="unit-result-title">
                <small>主观题 · {{ item.question.kind_label }}</small>
                <strong>{{ item.question.title }}</strong>
              </span>
              <span class="unit-result-numbers">
                <template v-if="item.attempt?.status === 'graded'">
                  <strong>{{ formatScore(item.attempt.score) }} / {{ formatScore(item.attempt.max_score) }}</strong>
                  <small>{{ subjectiveStatusText(item.attempt) }}</small>
                </template>
                <template v-else-if="item.attempt?.status === 'grading'">
                  <strong class="is-pending">AI 评分中…</strong>
                  <small>完成后自动更新</small>
                </template>
                <template v-else-if="item.attempt?.status === 'failed'">
                  <strong class="is-failed">评分失败</strong>
                  <small>点进复盘重新评分</small>
                </template>
                <template v-else>
                  <strong class="is-pending">{{ subjectiveStatusText(item.attempt) }}</strong>
                  <small>{{ formatScore(item.question.max_score) }} 分</small>
                </template>
              </span>
              <ChevronRight :size="17" />
            </button>
          </div>
        </template>
        <template v-if="session.units?.length">
          <h3 v-if="paperSummary.hasSubjective" class="result-list-title">客观题各篇成绩</h3>
          <div class="unit-result-list" aria-label="各篇成绩">
            <button
              v-for="unit in session.units"
              :key="unit.id"
              type="button"
              class="unit-result-row"
              @click="emit('openUnit', unit.id)"
            >
              <span class="unit-result-title">
                <small>第 {{ unit.sequence }} 篇</small>
                <strong>{{ unit.title }}</strong>
              </span>
              <span class="unit-result-numbers">
                <strong>{{ formatScore(unit.submission.score) }} / {{ formatScore(unit.submission.max_score) }}</strong>
                <small>错 {{ unit.submission.wrong_count ?? 0 }} 题</small>
              </span>
              <ChevronRight :size="17" />
            </button>
          </div>
        </template>
        <div class="result-dialog-actions">
          <button v-if="session.units?.length" class="button secondary" type="button" @click="emit('wrongBook')">
            查看错题本
          </button>
          <button class="button" type="button" @click="emit('close')">
            返回试卷
          </button>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.paper-result-subjective-note {
  margin: -4px 0 0;
  color: var(--muted);
  font-size: .8rem;
  line-height: 1.65;
}
.unit-result-numbers .is-pending { color: var(--gold); }
.unit-result-numbers .is-failed { color: var(--danger); }
.subjective-result-row { border-left: 3px solid color-mix(in srgb, var(--primary) 35%, transparent); }
.result-list-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin: 4px 0 0;
  color: var(--ink);
  font-family: var(--font-display);
  font-size: .95rem;
  font-weight: 600;
  line-height: 1.5;
}
.result-list-title small { color: var(--muted); font-family: var(--font-ui); font-size: .74rem; font-weight: 400; }
</style>