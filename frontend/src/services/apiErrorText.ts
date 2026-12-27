import { t } from './uiLanguage'

/** Stable backend error codes mapped to both display languages. */
const ERROR_TEXT: Record<string, [string, string]> = {
  // Backup & restore
  backup_database_missing: ['The local study database could not be found.', '未找到本地学习数据库。'],
  backup_archive_missing: ['Choose a backup zip file first.', '请先选择备份 zip 文件。'],
  backup_archive_too_large: ['The backup file exceeds the size limit.', '备份文件超过大小限制。'],
  backup_archive_invalid: ['This file is not a valid backup archive.', '该文件不是有效的备份压缩包。'],
  backup_manifest_missing: ['The backup is missing its manifest.', '备份中缺少清单文件。'],
  backup_format_unsupported: ['This backup format version is not supported.', '当前程序不支持该备份格式版本。'],
  backup_file_missing: ['The backup is incomplete.', '备份不完整。'],
  backup_hash_mismatch: ['The backup checksum does not match. The file may be damaged.', '备份校验和不匹配，文件可能已损坏。'],
  backup_integrity_failed: ['The backup database did not pass its integrity check.', '备份数据库未通过完整性检查。'],
  backup_database_invalid: ['The backup database is invalid.', '备份数据库无效。'],
  backup_keys_mismatch: ['The backup key information is inconsistent.', '备份的密钥信息不一致。'],
  backup_snapshot_name_invalid: ['Invalid snapshot name.', '快照名称无效。'],
  backup_snapshot_not_found: ['The local snapshot does not exist.', '本地快照不存在。'],
  backup_safety_snapshot_failed: ['Could not create a safety snapshot before restoring.', '恢复前无法创建安全快照。'],
  backup_restore_failed: ['Restoring the backup failed. Your previous data was kept.', '恢复备份失败，已尽量保留原数据。'],
  backup_upload_empty: ['Choose a backup zip file first.', '请先选择备份 zip 文件。'],
  // Reading feeds
  reading_feed_invalid_url: ['Enter a valid http(s) feed URL.', '请输入有效的 http(s) RSS 地址。'],
  reading_feed_exists: ['You already follow this feed.', '已经订阅过这个 RSS 地址。'],
  reading_feed_not_found: ['This feed no longer exists.', '该订阅源不存在。'],
  reading_feed_unreachable: ['The feed could not be reached. Check the URL or your network connection.', '无法连接该订阅源，请检查地址或网络连接。'],
  reading_feed_invalid: ['This URL does not return a valid RSS or Atom feed.', '该地址没有返回有效的 RSS 或 Atom 订阅内容。'],
  reading_article_not_found: ['This article no longer exists.', '这篇文章已不存在。'],
  reading_opml_invalid: ['This file is not a valid OPML subscription list.', '该文件不是有效的 OPML 订阅列表。'],
  // Activity check-in
  activity_day_invalid: ['The check-in date is invalid.', '登录日期格式无效。'],
  // Vocabulary & offline dictionary
  vocabulary_study_invalid_book: ['Choose a wordbook from the list.', '请选择列表中的词书。'],
  vocabulary_study_invalid_result: ['This word could not be recorded. Try again.', '无法记录这个单词，请重试。'],
  vocabulary_invalid_term: ['Choose an English word or a phrase of up to 5 words.', '请选择一个英文单词或不超过 5 个词的英文短语。'],
  dictionary_word_not_found: ['This word is not in the offline dictionary yet.', '离线词典暂未收录该词。'],
  dictionary_unavailable: ['The offline dictionary file is missing from this installation.', '当前安装缺少离线词典文件。'],
  // AI whole-paper recognition
  extraction_not_found: ['The AI recognition job does not exist or has expired. Upload the files again.', 'AI 识别任务不存在或已过期，请重新上传。'],
  extraction_not_retryable: ['This recognition job already has a result.', '该识别任务已有结果，无需重试。'],
  extraction_files_missing: ['Choose a paper PDF or page images to recognise.', '请选择需要识别的试卷 PDF 或页面图片。'],
  extraction_too_many_files: ['Too many files were uploaded at once.', '一次上传的文件数量过多。'],
  extraction_unsupported_file: ['Unsupported file type for AI recognition.', 'AI 识别不支持该文件类型。'],
  extraction_file_empty: ['One of the uploaded files is empty.', '上传的文件中有空文件。'],
  extraction_too_large: ['The uploaded files exceed the size limit.', '上传文件超过大小限制。'],
  extraction_answer_unsupported: ['Unsupported answer attachment type.', '答案附件类型不受支持。'],
  extraction_answer_too_large: ['The answer attachments exceed the size limit.', '答案附件超过大小限制。'],
  extraction_model_unavailable: ['No model is available for AI recognition. Check Models & API.', '没有可用于 AI 识别的模型，请检查模型与 API 配置。'],
  extraction_inputs_missing: ['The uploaded files for this recognition job are no longer available. Upload them again.', '该识别任务的上传文件已不存在，请重新上传。'],
  extraction_schedule_failed: ['Could not start the AI recognition worker.', '无法启动 AI 识别任务。'],
  extraction_timeout: ['The vision model timed out. Try again later, or reduce the page count or file size.', '模型识图超时，请稍后重试，或减少页数/文件大小后再试。'],
  extraction_failed: ['AI recognition failed.', 'AI 识别失败。'],
  extraction_page_limit: ['Too many pages were uploaded at once.', '一次上传的页数过多。'],
  extraction_no_pages: ['The uploaded files contain no recognisable pages.', '上传文件中没有可识别的页面。'],
  extraction_renderer_missing: ['The PDF page renderer is missing, so PDFs cannot be recognised.', '缺少 PDF 页面渲染组件，无法识别 PDF。'],
  extraction_pdf_unreadable: ['The PDF could not be read. Check that it is a valid file.', '无法读取 PDF，请检查文件是否有效。'],
  extraction_image_unreadable: ['The image could not be read. Check that it is a valid file.', '无法读取图片，请检查文件是否有效。'],
  extraction_answer_unreadable: ['The answer attachment could not be read.', '无法读取答案附件。'],
  extraction_image_too_large: ['The uploaded files exceed the size limit.', '上传文件超过大小限制。'],
  extraction_answer_too_many_files: ['Too many answer attachments were uploaded.', '上传的答案附件数量过多。'],
  // Paper packages
  paper_package_external_key_conflict: ['This paper key is already used by another paper.', '该试卷标识已被其他试卷使用。'],
  paper_package_target_missing: ['The paper to update no longer exists or was moved to Trash.', '要更新的试卷不存在或已移入回收站。'],
  paper_package_safety_snapshot_failed: ['Could not create a safety snapshot before updating. No changes were made.', '更新前无法创建安全快照，未做任何修改。'],
  paper_package_import_failed: ['The whole-paper package could not be imported.', '整卷格式包导入失败。'],
}

export function apiErrorText(error: unknown, fallback?: string): string {
  if (error && typeof error === 'object') {
    const source = error as { code?: unknown; detail?: unknown; message?: unknown }
    const detail = source.detail && typeof source.detail === 'object' ? source.detail as Record<string, unknown> : undefined
    const code = typeof source.code === 'string' ? source.code : typeof detail?.code === 'string' ? detail.code : ''
    const mapped = code ? ERROR_TEXT[code] : undefined
    if (mapped) return t(mapped[0], mapped[1])
    const message = typeof source.message === 'string' ? source.message : fallback
    if (message) return message
  }
  if (typeof error === 'string' && error) return error
  return fallback || t('Something went wrong. Please try again.', '操作失败，请重试。')
}
