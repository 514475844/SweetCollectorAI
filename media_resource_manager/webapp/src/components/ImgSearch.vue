<script setup>
/**
 * V0.0.90/91 · 以图搜相册（两种模式，站点无关通用功能）。
 *
 * 认图模式：pHash 精确匹配"同一张图"，找包含这张图的相册；没相册结构的站
 *          直接返回命中图片的网页链接。
 * 认脸模式：人脸特征匹配"同一个人"，找这个人的专门相册（需自备人脸模型）。
 *
 * 都是通用技术，壁纸/素材/写真都能用。
 */
import { ref, onMounted, onUnmounted } from 'vue'
import Icon from './Icon.vue'

const apiRaw = (p) => window.fetch(p, { credentials: 'same-origin' })
  .then(async (r) => {
    const ct = r.headers.get('content-type') || ''
    return ct.includes('json') ? r.json() : r.text()
  })

const mode = ref('image')          // image=认图 / face=认脸
const modelState = ref(null)       // 人脸模型状态
const seedId = ref(null)
const seedUrl = ref('')
const candidates = ref([])
const url = ref('')
const adapter = ref('')
const running = ref(false)
const job = ref(null)
const err = ref('')
let pollTimer = null

const apiBase = () => mode.value === 'face' ? '/api/facematch' : '/api/imgsearch'
async function loadModelState() {
  try { modelState.value = await apiRaw('/api/facematch/model') } catch (e) { modelState.value = { ready: false, note: '无法检查人脸模型' } }
}

async function loadCandidates() {
  try {
    const d = await apiRaw('/api/view/gallery?limit=30&sort=time')
    candidates.value = (d.items || []).slice(0, 30)
  } catch (e) { candidates.value = [] }
}
function pick(item) {
  seedId.value = item.id
  seedUrl.value = item.thumb_url || item.url || ''
}
async function start() {
  if (!seedId.value) { err.value = '请先选一张参照图'; return }
  if (!/^https?:\/\//i.test(url.value.trim())) { err.value = '请填一个完整的网址（http/https 开头）'; return }
  err.value = ''
  try {
    const resp = await fetch(apiBase() + '/start', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seed_id: seedId.value, url: url.value.trim(), adapter: adapter.value }),
    })
    const data = await resp.json()
    if (!data.ok) throw new Error(data.error || '启动失败')
    running.value = true
    poll()
  } catch (e) { err.value = e.message || '启动失败' }
}
async function stop() {
  try { await fetch(apiBase() + '/stop', { method: 'POST', credentials: 'same-origin' }) } catch (e) {}
}
function poll() {
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = setInterval(async () => {
    try {
      const j = await apiRaw(apiBase() + '/job')
      job.value = j
      if (!j.running) {
        running.value = false
        clearInterval(pollTimer); pollTimer = null
        if (j.error) err.value = j.error
      }
    } catch (e) { /* 单次失败不打断轮询 */ }
  }, 1500)
}
onMounted(() => { loadCandidates(); loadModelState(); apiRaw(apiBase() + '/job').then(j => {
  job.value = j
  if (j && j.running) { running.value = true; poll() }
}).catch(() => {}) })
onUnmounted(() => { if (pollTimer) clearInterval(pollTimer) })

function openLink(u) { try { window.open(u, '_blank', 'noopener') } catch (e) {} }
</script>

<template>
  <div class="card body imgsearch">
    <div class="sec-hd">
      <Icon name="search" :size="15" />
      <h3>以图搜相册</h3>
      <span class="muted small">给一张图 + 一个网址，在站内找相关相册</span>
    </div>

    <div class="mode-tabs">
      <button :class="{ on: mode === 'image' }" :disabled="running" @click="mode='image'; job=null; err=''">
        认图 · 找包含这张图的相册
      </button>
      <button :class="{ on: mode === 'face' }" :disabled="running" @click="mode='face'; job=null; err=''; loadModelState()">
        认脸 · 找这个人的专门相册
      </button>
    </div>
    <div v-if="mode === 'face' && modelState" class="model-note" :class="modelState.ready ? 'ok' : 'warn'">
      {{ modelState.note }}
    </div>

    <div class="is-step">
      <b>1. 选一张参照图</b>
      <span class="muted tiny">从图库里挑一张，软件拿它去比对</span>
      <div class="seed-grid">
        <button v-for="c in candidates" :key="c.id" class="seed-thumb"
                :class="{ on: seedId === c.id }" @click="pick(c)" :title="'图片 #' + c.id">
          <img :src="c.thumb_url || c.url" :alt="'#' + c.id" loading="lazy" />
        </button>
        <div v-if="!candidates.length" class="muted small">图库里还没有图片</div>
      </div>
      <div v-if="seedId" class="seed-picked ok">已选图片 #{{ seedId }}</div>
    </div>

    <div class="is-step">
      <b>2. 填要搜索的网站网址</b>
      <div class="is-row">
        <input v-model="url" type="url" placeholder="https://example.com/albums/..." :disabled="running" />
        <input v-model="adapter" type="text" placeholder="适配器名（可留空自动）" :disabled="running" class="adapter-in" />
        <button class="btn primary" :disabled="running || !seedId" @click="start">
          <Icon name="search" :size="14" />{{ running ? '搜索中…' : '开始搜索' }}
        </button>
        <button v-if="running" class="btn danger" @click="stop"><Icon name="x" :size="14" />停止</button>
      </div>
      <p class="muted tiny">有相册结构的站会翻相册找图；没有相册的站直接返回命中图片的网页链接。只认"同一张图"，不认人、不聚合。</p>
    </div>

    <div v-if="job && (running || job.stage)" class="is-progress">
      <div class="muted small">{{ job.stage || '准备中…' }}</div>
      <div v-if="job.total" class="bar"><i :style="{ width: Math.round(100 * (job.progress || 0) / job.total) + '%' }"></i></div>
    </div>

    <p v-if="err" class="err-text">{{ err }}</p>

    <div v-if="job && job.result" class="result">
      <h4>搜索结果<span class="muted small">（比对 {{ job.result.checked }} 张图，命中 {{ (job.result.albums || []).length }} 个）</span></h4>
      <p class="muted small" v-if="job.result.scope">站点结构：{{ job.result.scope }}</p>
      <div v-if="(job.result.albums || []).length" class="hit-list">
        <div v-for="(h, i) in job.result.albums" :key="i" class="hit">
          <div class="hit-main">
            <b>{{ h.album_name }}</b>
            <span v-if="mode === 'face'" class="muted tiny">同一人命中 {{ h.hits }} 张 · 相似度 {{ Math.round((h.max_sim || 0) * 100) }}%</span>
            <span v-else class="muted tiny">匹配距离 {{ h.distance }}（越小越像，≤12 即同一张）</span>
          </div>
          <button class="btn sm" @click="openLink(h.album_url)"><Icon name="external-link" :size="13" />打开{{ mode === 'face' ? '相册' : (h.scope === '无相册结构' ? '图片页' : '相册') }}</button>
        </div>
      </div>
      <p v-else class="muted small">{{ mode === 'face' ? '没找到这个人的专门相册（同一人命中≥2 张才算）。可能照片里脸不够清楚，或这个站没有她的专辑。' : '没找到包含这张图的相册。可能这张图不在该站、或图被大幅裁剪/改过。' }}</p>
    </div>
  </div>
</template>

<style scoped>
.imgsearch { display: grid; gap: 14px; }
.mode-tabs { display: flex; gap: 8px; }
.mode-tabs button { flex: 1; padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px;
  background: #fff; cursor: pointer; font-size: 12.5px; color: var(--muted); }
.mode-tabs button.on { border-color: var(--primary, #6d5efc); color: var(--primary, #6d5efc); background: #f5f3ff; font-weight: 600; }
.model-note { font-size: 12px; padding: 8px 10px; border-radius: 8px; line-height: 1.5; }
.model-note.ok { background: #e6f4ea; color: #2e9e5b; }
.model-note.warn { background: #fdf0d5; color: #8a6200; }
.is-step { display: grid; gap: 7px; }
.seed-grid { display: grid; grid-template-columns: repeat(10, 1fr); gap: 5px; max-height: 120px; overflow: auto; }
.seed-thumb { padding: 0; border: 2px solid transparent; border-radius: 6px; overflow: hidden; aspect-ratio: 1; background: #eee; cursor: pointer; }
.seed-thumb.on { border-color: var(--primary, #6d5efc); }
.seed-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.seed-picked { font-size: 12px; }
.is-row { display: flex; gap: 8px; flex-wrap: wrap; }
.is-row input { flex: 1; min-width: 220px; }
.is-row .adapter-in { flex: 0 1 180px; }
.bar { height: 6px; background: #eee; border-radius: 99px; overflow: hidden; margin-top: 5px; }
.bar i { display: block; height: 100%; background: var(--primary, #6d5efc); transition: width .3s; }
.err-text { color: var(--err); font-size: 12.5px; margin: 0; }
.result { display: grid; gap: 8px; }
.hit-list { display: grid; gap: 6px; max-height: 280px; overflow: auto; }
.hit { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px; }
.hit-main { display: grid; gap: 2px; min-width: 0; }
.hit-main b { font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 760px) { .seed-grid { grid-template-columns: repeat(5, 1fr); } }
</style>
