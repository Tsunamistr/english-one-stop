import JSZip from 'jszip'
import { t } from './uiLanguage'

export type PreviewSection = {
  kind: 'objective' | 'subjective' | 'unknown'
  type: string
  label: string
  title: string
  raw: Record<string, any>
  questionCount?: number
  hasImage?: boolean
  imageDataUrl?: string
  hasReference?: boolean
  hasRubric?: boolean
  maxScore?: number | null
}

export type PaperPackageDraft = {
  paper_id?: number | null
  paper?: Record<string, any> | null
  sections: Record<string, any>[]
}

const OBJECTIVE_TYPES = ['cloze', 'reading', 'part_b', 'listening', 'word_bank', 'paragraph_matching', '完形填空', '阅读理解', '听力', '选词填空', '长篇匹配', '段落匹配']
const SUBJECTIVE_TYPES = ['writing', 'translation', '作文', '翻译', 'essay', 'translate']
const TYPE_LABELS: Record<string, string> = {
  cloze: 'Cloze', '完形填空': 'Cloze',
  reading: 'Reading', '阅读理解': 'Reading',
  part_b: 'Part B',
  listening: 'Listening', '听力': 'Listening',
  word_bank: 'Word bank', '选词填空': 'Word bank',
  paragraph_matching: 'Paragraph matching', '长篇匹配': 'Paragraph matching', '段落匹配': 'Paragraph matching',
  writing: 'Writing', '作文': 'Writing', essay: 'Writing',
  translation: 'Translation', '翻译': 'Translation', translate: 'Translation',
}

export function mimeFromPath(path: string) {
  const ext = path.split('.').pop()?.toLowerCase()
  if (ext === 'jpg' || ext === 'jpeg') return 'image/jpeg'
  if (ext === 'webp') return 'image/webp'
  if (ext === 'gif') return 'image/gif'
  return 'image/png'
}

export function inferKind(raw: Record<string, any>) {
  const kind = String(raw.kind || '').trim().toLowerCase()
  if (kind === 'objective' || kind === '客观题') return 'objective'
  if (kind === 'subjective' || kind === '主观题') return 'subjective'
  const type = String(raw.type || raw.unit_type || '').trim().toLowerCase()
  if (OBJECTIVE_TYPES.includes(type)) return 'objective'
  if (SUBJECTIVE_TYPES.includes(type)) return 'subjective'
  return 'unknown'
}

export function normalizeObjectiveRaw(raw: Record<string, any>) {
  const questions = Array.isArray(raw.questions) ? raw.questions.map((q: any) => ({
    number: q?.number,
    stem: q?.stem ?? q?.text ?? '',
    options: Array.isArray(q?.options) ? q.options : (Array.isArray(q?.choices) ? q.choices : undefined),
    answer: q?.answer ?? '',
    score: q?.score ?? null,
    metadata: q && typeof q.metadata === 'object' && q.metadata ? q.metadata : undefined,
  })) : []
  const sharedOptions = raw.options ?? raw.shared_options ?? raw.candidates
  return {
    kind: 'objective',
    type: raw.type ?? raw.unit_type ?? '',
    subtype: raw.subtype ?? '',
    title: raw.title ?? '',
    sequence: raw.sequence ?? null,
    passage: raw.passage ?? '',
    directions: raw.directions ?? '',
    shared_data: raw.shared_data && typeof raw.shared_data === 'object' ? raw.shared_data : undefined,
    options: Array.isArray(sharedOptions) ? sharedOptions : undefined,
    questions,
  }
}

export async function normalizeManifest(manifest: any, zip?: JSZip) {
  if (!manifest || typeof manifest !== 'object') throw new Error('manifest must be a JSON object')
  if (!Array.isArray(manifest.sections) || !manifest.sections.length) throw new Error('manifest needs a non-empty sections array')
  const warnings: string[] = []
  const sections: Record<string, any>[] = []
  const previews: PreviewSection[] = []
  const zipEntries = zip ? Object.values(zip.files).filter((entry: any) => !entry.dir) : []
  async function resolveImage(raw: Record<string, any>, title: string): Promise<string | null> {
    if (typeof raw.image_data_url === 'string' && raw.image_data_url.startsWith('data:image/')) return raw.image_data_url
    if (typeof raw.image === 'string' && raw.image.startsWith('data:image/')) return raw.image
    const pathRaw = raw.image ?? raw.image_path ?? raw.image_file
    if (!pathRaw) return null
    const path = String(pathRaw).replace(/^\.?\//, '').replace(/^\/+/, '')
    if (!zip) {
      warnings.push(t(`${title || 'Untitled question'}: image paths are only readable from a zip package`, `${title || '未命名题目'}：图片路径只能从 zip 整卷包读取`))
      return null
    }
    const entry = zip.file(path) || zip.file(path.replace(/^images\//, '')) || zipEntries.find((item: any) => item.name.toLowerCase() === path.toLowerCase() || item.name.split('/').pop() === path.split('/').pop())
    if (!entry) {
      warnings.push(t(`${title || 'Untitled question'}: image not found in the package: ${path}`, `${title || '未命名题目'}：整卷包中未找到图片：${path}`))
      return null
    }
    return `data:${mimeFromPath(path)};base64,${await entry.async('base64')}`
  }

  for (let index = 0; index < manifest.sections.length; index++) {
    const raw = manifest.sections[index]
    if (!raw || typeof raw !== 'object') continue
    const kind = inferKind(raw)
    const rawType = String(raw.type || raw.unit_type || '').trim().toLowerCase()
    const titleBase = String(raw.title || '').trim()
    if (kind === 'objective') {
      const normalized = normalizeObjectiveRaw(raw)
      sections.push(normalized)
      previews.push({
        kind: 'objective', type: rawType, label: TYPE_LABELS[rawType] || rawType || 'Objective',
        title: titleBase || TYPE_LABELS[rawType] || 'Objective', raw: normalized,
        questionCount: normalized.questions.length,
      })
    } else if (kind === 'subjective') {
      const imageDataUrl = await resolveImage(raw, titleBase || 'Subjective')
      const item: Record<string, any> = {
        kind: 'subjective',
        type: raw.type || '',
        subtype: raw.subtype || '',
        title: raw.title || '',
        prompt: raw.prompt || '',
        requirements: raw.requirements || '',
        reference_answer: raw.reference_answer || '',
        rubric: raw.rubric || '',
        max_score: raw.max_score ?? null,
        min_words: raw.min_words ?? null,
        max_words: raw.max_words ?? null,
        sequence: raw.sequence ?? null,
        external_id: raw.external_id || '',
        image_note: raw.image_note || '',
      }
      if (imageDataUrl) item.image_data_url = imageDataUrl
      sections.push(item)
      previews.push({
        kind: 'subjective', type: rawType, label: TYPE_LABELS[rawType] || (rawType || 'Subjective'),
        title: titleBase || TYPE_LABELS[rawType] || 'Subjective', raw: item,
        hasImage: Boolean(imageDataUrl || raw.image_note), imageDataUrl: imageDataUrl || undefined,
        hasReference: Boolean(String(raw.reference_answer || '').trim()),
        hasRubric: Boolean(String(raw.rubric || '').trim()),
        maxScore: raw.max_score ?? null,
      })
    } else {
      warnings.push(`Section ${index + 1}: could not tell objective from subjective. Set kind or a valid type.`)
      sections.push({ ...raw })
      previews.push({ kind: 'unknown', type: rawType, label: rawType || 'Unknown type', title: titleBase || 'Untitled section', raw })
    }
  }
  return {
    draft: {
      paper_id: manifest.paper_id || manifest.paper?.paper_id || null,
      paper: manifest.paper && typeof manifest.paper === 'object' ? { ...manifest.paper } : null,
      sections,
    } as PaperPackageDraft,
    previews,
    warnings,
  }
}

const EXAMPLE_PAPER_PACKAGE = {
  schema_version: 1,
  paper: { year: 2025, subject: 'English I', title: '2025 Postgraduate English I (example)' },
  sections: [
    {
      kind: 'objective', type: 'cloze', subtype: '', title: 'Cloze', sequence: 1,
      directions: 'Read the following text. Choose the best word(s) for each numbered blank.',
      passage: 'Advances in technology are changing our lives. __(1)__ people communicate has changed. __(2)__ the way we learn is different.',
      questions: [
        { number: 1, stem: '', score: 0.5, answer: 'A', options: [{ key: 'A', content: 'How' }, { key: 'B', content: 'What' }, { key: 'C', content: 'When' }, { key: 'D', content: 'Where' }] },
        { number: 2, stem: '', score: 0.5, answer: 'B', options: [{ key: 'A', content: 'Instead' }, { key: 'B', content: 'Likewise' }, { key: 'C', content: 'However' }, { key: 'D', content: 'Otherwise' }] },
      ],
    },
    {
      kind: 'subjective', type: 'translation', subtype: '', title: 'Translation', sequence: 1,
      prompt: 'Translate the following passage into Chinese.', requirements: 'Translate the passage into Chinese. 10 points.',
      max_score: 10, reference_answer: 'Reference translation (replace with the real key).', rubric: 'Award marks for accuracy, completeness and fluency.',
    },
    {
      kind: 'subjective', type: 'writing', subtype: 'part_b', title: 'Writing B', sequence: 2,
      prompt: 'Write an essay of 160-200 words based on the picture.', requirements: '160–200 words. 20 points.',
      max_score: 20, min_words: 160, max_words: 200,
      reference_answer: 'Sample essay (replace with a real reference).', rubric: 'Band marks by content, structure, language and format.',
      image: 'images/writing.png', image_note: 'Image description (optional)',
    },
  ],
}

export function downloadExamplePaperPackage() {
  const blob = new Blob([JSON.stringify(EXAMPLE_PAPER_PACKAGE, null, 2)], { type: 'application/json;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'whole-paper-package-example.json'
  link.click()
  URL.revokeObjectURL(url)
}
