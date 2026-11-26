<script setup>
// 图库（2026-10-28：原来的「隔离区」页签已拆成左边独立一项，见 Quarantine.vue）。
// V0.0.26：「导入本地文件夹」迁到「导入与导出」页（用户要求进口出口放一起）。
// V0.0.62（用户）：
//   · 那行「请到导入与导出页导入」的指引句删掉 —— 侧栏本来就有入口，不重复说；
//   · AI 识别控件并入图库工具栏白框（见 ImageGrid.vue），原独立识别卡组件已删除。
import { ref } from 'vue'
import Icon from '../components/Icon.vue'
import ImageGrid from '../components/ImageGrid.vue'
import ImgSearch from '../components/ImgSearch.vue'
// V0.0.90：以图搜相册入口，默认收起，不挡正常图库浏览
const showImgSearch = ref(false)
</script>

<template>
  <div class="page">
    <button class="is-toggle" @click="showImgSearch = !showImgSearch">
      <Icon name="search" :size="14" />{{ showImgSearch ? '收起「以图搜相册」' : '以图搜相册：给一张图，找出它在哪个网站相册里' }}
    </button>
    <ImgSearch v-if="showImgSearch" />
    <ImageGrid view="gallery" renamable />
  </div>
</template>

<style scoped>
.page { display: grid; gap: 14px; }
.is-toggle { display: inline-flex; align-items: center; gap: 7px; justify-self: start;
  padding: 7px 13px; border: 1px solid var(--line); border-radius: 8px; background: #fff;
  cursor: pointer; font-size: 12.5px; color: var(--muted); }
.is-toggle:hover { border-color: var(--primary, #6d5efc); color: var(--primary, #6d5efc); }
</style>
