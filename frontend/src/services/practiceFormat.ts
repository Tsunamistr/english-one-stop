/** Format a score for display without trailing .0 and with at most two decimals. */
export function formatScore(value: unknown) {
  const score = Number(value)
  if (!Number.isFinite(score)) return '0'
  return score.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

/** Combine objective results from a practice session with subjective attempts. */
export function summarizePaper(session: any, subjectiveItems: any[] = []) {
  const unitSubmissions = (session?.units || [])
    .map((unit: any) => unit.submission)
    .filter((submission: any) => submission?.submitted)
  const fallbackObjective = {
    score: session?.score,
    max_score: session?.max_score,
    wrong_count: unitSubmissions.reduce((sum: number, item: any) => sum + (item.wrong_count || 0), 0),
    correct_count: unitSubmissions.reduce((sum: number, item: any) => sum + (item.correct_count || 0), 0),
    question_count: unitSubmissions.reduce((sum: number, item: any) => sum + (item.question_count || 0), 0),
  }
  const objectiveRaw = session?.result_summary || fallbackObjective
  const objective = {
    ...objectiveRaw,
    score: Number(objectiveRaw?.score || 0),
    max_score: Number(objectiveRaw?.max_score || 0),
    correct_count: Number(objectiveRaw?.correct_count || 0),
    wrong_count: Number(objectiveRaw?.wrong_count || 0),
    question_count: Number(objectiveRaw?.question_count || 0),
  }
  let subjectiveScore = 0
  let subjectiveMax = 0
  let graded = 0
  let pending = 0
  let failed = 0
  let unsubmitted = 0
  for (const item of subjectiveItems || []) {
    const attempt = item?.attempt
    const max = Number(item?.question?.max_score ?? attempt?.max_score ?? 0)
    if (Number.isFinite(max)) subjectiveMax += max
    if (!attempt || !attempt.status || attempt.status === 'draft' || attempt.status === 'submitted') {
      unsubmitted += 1
    } else if (attempt.status === 'graded') {
      graded += 1
      subjectiveScore += Number(attempt.score || 0)
    } else if (attempt.status === 'grading') {
      pending += 1
    } else if (attempt.status === 'failed') {
      failed += 1
    } else {
      unsubmitted += 1
    }
  }
  const hasSubjective = (subjectiveItems?.length || 0) > 0
  return {
    hasSubjective,
    objective,
    subjective: {
      score: subjectiveScore,
      max_score: subjectiveMax,
      graded,
      pending,
      failed,
      unsubmitted,
      total: subjectiveItems?.length || 0,
    },
    totalScore: objective.score + subjectiveScore,
    totalMax: objective.max_score + subjectiveMax,
  }
}
