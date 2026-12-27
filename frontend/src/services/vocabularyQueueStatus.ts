import { t } from './uiLanguage'

type QueueProgress = { queued?: number; translating?: number; scheduler?: { reason?: string; active?: boolean; task?: string; waitingConfiguration?: boolean; localFailure?: boolean } }
// Only controlled local categories are shown, never provider errors or payloads.
const stops: Record<string, [string, string]> = {
  budget: ['This run reached its limit of 4 requests or 10 minutes. Remaining translations stopped; click “Retry translation” to continue all failed and pending words.', '已达到本段 4 次请求或 10 分钟上限，剩余翻译已停止；点击“重试翻译”可继续处理全部失败和待翻译词。'],
  user: ['Translation was paused; the remaining words have not been sent.', '翻译已暂停，剩余单词暂未发送。'],
  unknown: ['The last request result is unknown and translation stopped. Retrying may charge you again; review the requests before using word retry.', '上次请求结果未知，已停止；重试可能重复产生费用，请先核查再使用词条重试按钮。'],
  configuration: ['The model configuration changed and translation stopped. Check the configuration, then click “Retry translation”.', '模型配置变化，翻译已停止；请检查配置后点击“重试翻译”。'],
  content_changed: ['The entry or context changed and translation stopped. Review it, then click “Retry translation”.', '词条或语境变化，翻译已停止；请核对后点击“重试翻译”。'],
  validation: ['Model output validation failed and translation stopped. Check the model configuration or retry failed entries.', '模型结果校验失败，翻译已停止；请检查模型配置或重试失败词条。'],
  parse: ['The model response could not be parsed and translation stopped. Check the model configuration or retry failed entries.', '模型响应解析失败，翻译已停止；请检查模型配置或重试失败词条。'],
  truncated: ['The model response was cut off. Translation stopped without resending automatically; retry failed entries.', '模型响应被截断，翻译已停止，未自动重发；可重试失败词条。'],
  save: ['Saving the response failed. Translation stopped without resending automatically; restart the app and review before continuing.', '响应保存失败，翻译已停止，未自动重发；请重启应用核查后再操作。'],
  http: ['The provider request failed and translation stopped. Check the model configuration or retry failed entries.', '供应商请求失败，翻译已停止；请检查模型配置或重试失败词条。'],
}

export function translationQueueNotice(progress: QueueProgress): string {
  const state = progress.scheduler
  if (!state || Number(progress.translating) > 0) return ''
  if (state.localFailure) return t('Saving task records failed and translation stopped. Restart the app and review before continuing.', '任务记录保存失败，翻译已停止；请重启应用核查后继续。')
  if (state.active) return state.task === 'enrichment'
    ? t('Processing the current entry-backfill batch; translation is paused for now.', '正在处理本段词条补缺，翻译暂未发送。')
    : t('Preparing this batch of translation requests.', '正在准备本段翻译请求。')
  const stop = stops[state.reason || '']
  if (stop) return t(stop[0], stop[1])
  if (state.waitingConfiguration) return t('Waiting for a default model to be configured and enabled; remaining translations have not been sent.', '等待配置并启用默认模型，剩余翻译暂未发送。')
  return Number(progress.queued) > 0
    ? t('The remaining words have not been sent. Click “Retry translation” to process all failed and pending words.', '剩余单词暂未发送，点击“重试翻译”可继续处理全部失败和待翻译词。')
    : ''
}
