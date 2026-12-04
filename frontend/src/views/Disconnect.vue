<template>
  <div>
    <div class="page-head">
      <div>
        <h1>断线签</h1>
        <p>断线起止与待补积压计数；积压与补传窗条数对拍。</p>
      </div>
      <button class="secondary" @click="load">刷新</button>
    </div>
    <div class="panel" v-if="rows.length !== undefined">
      <div class="row" style="gap: 1rem">
        <span>断线处置：<span class="tag">{{ offlineMode }}</span></span>
        <span>积压计：<strong>{{ pendingCounter }}</strong></span>
        <span>补传窗行：<strong>{{ windowRows }}</strong></span>
        <span v-if="!consistent" class="tag bad">积压与补传窗不一致，先红</span>
        <span v-else class="tag ok">积压一致</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>端</th>
            <th>在线</th>
            <th>断线起</th>
            <th>积压</th>
            <th>补传窗行</th>
            <th>对拍</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.device_id">
            <td>{{ r.device_name }}</td>
            <td>
              <span class="tag" :class="r.online === '是' ? 'ok' : 'bad'">{{ r.online }}</span>
            </td>
            <td class="mono">{{ r.since || "—" }}</td>
            <td>{{ r.pending }}</td>
            <td>{{ r.window_rows }}</td>
            <td>
              <span class="tag" :class="r.consistent ? 'ok' : 'bad'">
                {{ r.consistent ? "一致" : "错账" }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { api } from "../api";
const rows = ref([]);
const offlineMode = ref("待补");
const pendingCounter = computed(() => rows.value.reduce((s, r) => s + Number(r.pending || 0), 0));
const windowRows = computed(() => rows.value.reduce((s, r) => s + Number(r.window_rows || 0), 0));
const consistent = computed(() => pendingCounter.value === windowRows.value);
async function load() {
  rows.value = await api.get("/断线签");
  const pol = await api.get("/策略页");
  offlineMode.value = pol.offline_mode;
}
onMounted(load);
</script>
