<template>
  <div>
    <div class="page-head">
      <div>
        <h1>对读脊</h1>
        <p>投影文案与水位读实测同屏对读。</p>
      </div>
      <button class="secondary" @click="load">刷新</button>
    </div>
    <div class="panel" v-if="data" :class="{ red: data.red }">
      <p v-if="data.red" class="tag bad">错账：积压/补传窗不一致，或离线本笔在缓</p>
      <p><strong>投影</strong></p>
      <p class="mono">{{ data.projection?.projection }}</p>
      <p style="margin-top: 1rem"><strong>水位实测</strong></p>
      <p class="mono">
        深度={{ data.watermark.depth }} / 上限={{ data.watermark.buffer_cap }} · 软={{
          data.watermark.soft_water
        }}
        · 硬={{ data.watermark.hard_water }} · 背压={{ data.watermark.backpressure }}
      </p>
      <p class="mono">
        在缓={{ data.watermark.buffered }} · 待补={{ data.watermark.pending }} · 断线积压={{
          data.pending_counter
        }}
        · 补传条数={{ data.window_rows }} · 离线在缓={{ data.offline_in_buffer }}
      </p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { api } from "../api";
const data = ref(null);
async function load() {
  data.value = await api.get("/对读脊");
}
onMounted(load);
</script>
