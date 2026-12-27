import { createRouter, createWebHistory } from 'vue-router'

// Route views are loaded on demand. This keeps the initial bundle small while
// preserving the same URLs and navigation behaviour.
const DashboardView = () => import('./views/DashboardView.vue')
const LibraryView = () => import('./views/LibraryView.vue')
const PracticeView = () => import('./views/PracticeView.vue')
const SubjectiveView = () => import('./views/SubjectiveView.vue')
const SubjectiveReviewView = () => import('./views/SubjectiveReviewView.vue')
const WrongView = () => import('./views/WrongView.vue')
const WrongAnalysisView = () => import('./views/WrongAnalysisView.vue')
const VocabularyView = () => import('./views/VocabularyView.vue')
const DailyStudyView = () => import('./views/DailyStudyView.vue')
const VocabularyStudyView = () => import('./views/VocabularyStudyView.vue')
const ImportView = () => import('./views/ImportView.vue')
const ReadingView = () => import('./views/ReadingView.vue')
const AiAssistant = () => import('./components/AiAssistant.vue')
const SettingsHubView = () => import('./views/SettingsHubView.vue')
const SettingsView = () => import('./views/SettingsView.vue')
const BackupView = () => import('./views/BackupView.vue')
const VocabularySettingsView = () => import('./views/VocabularySettingsView.vue')
const SyncSettingsView = () => import('./views/SyncSettingsView.vue')
const UpdatesSettingsView = () => import('./views/UpdatesSettingsView.vue')
const DiagnosticsSettingsView = () => import('./views/DiagnosticsSettingsView.vue')
const TrashView = () => import('./views/TrashView.vue')
const HelpView = () => import('./views/HelpView.vue')

export default createRouter({
  history: createWebHistory(),
  scrollBehavior(to, _from, savedPosition) {
    return savedPosition || (to.hash ? { el: to.hash, top: 20 } : { top: 0 })
  },
  routes: [
    { path: '/', component: DashboardView },
    { path: '/library', component: LibraryView },
    { path: '/subjective', component: SubjectiveView },
    { path: '/practice/:id(\\d+)/subjective-review/:questionId(\\d+)', component: SubjectiveReviewView },
    { path: '/practice/:id', component: PracticeView },
    { path: '/wrong', component: WrongView },
    { path: '/wrong/:unitId/analysis', component: WrongAnalysisView },
    { path: '/wrong/analysis/:unitId', component: WrongAnalysisView },
    { path: '/vocabulary', component: VocabularyView },
    { path: '/vocabulary/study', component: VocabularyStudyView },
    { path: '/vocabulary/daily-study', component: DailyStudyView },
    { path: '/imports', component: ImportView },
    { path: '/reading', component: ReadingView },
    { path: '/assistant', component: AiAssistant },
    { path: '/settings', component: SettingsHubView },
    { path: '/settings/backup', component: BackupView },
    { path: '/settings/model', component: SettingsView },
    { path: '/settings/vocabulary', component: VocabularySettingsView },
    { path: '/settings/sync', component: SyncSettingsView },
    { path: '/settings/updates', component: UpdatesSettingsView },
    { path: '/settings/diagnostics', component: DiagnosticsSettingsView },
    { path: '/trash', component: TrashView },
    { path: '/help', component: HelpView },
    { path: '/remote-question-banks', redirect: to => ({ path: '/settings/updates', query: to.query, hash: '#question-banks' }) },
    { path: '/updates', redirect: '/settings/updates' },
  ],
})
