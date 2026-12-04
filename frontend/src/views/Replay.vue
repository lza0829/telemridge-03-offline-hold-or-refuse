<template>
  <div>
    <div class="page-head">
      <div>
        <h1>补传窗</h1>
        <p>断线积压的待补行；按端或载荷检索，推送后落回执。</p>
      </div>
      <button class="secondary" @click="load">刷新</button>
    </div>
    <div class="panel" v-if="data">
      <p class="msg">
        补传窗秒：{{ data.replay_window_sec }} · 待补 {{ data.pending.length }} 条 · 断线处置：{{
          data.offline_mode
        }}
        <span class="tag" :class="data.consistent ? 'ok' : 'bad'">
          {{ data.consistent ? "积压一致" : "积压与补传窗不一致" }}
        </span>
      </p>
      <div class="row">
        <label>端编号<input v-model.number="deviceId" type="number" min="1" /></label>
        <label>端筛选<input v-model="filterDevice" placeholder="留空看全部" /></label>
        <label>载荷检索<input v-model="q" placeholder="留空看全部" /></label>
        <button class="secondary" @click="load">检索</button>
        <button @click="push">推送补传</button>
      </div>
      <p class="msg" :class="{ err }">{{ msg }}</p>
      <table>
        <thead>
          <tr>
            <th>端</th>
            <th>序</th>
            <th>载荷</th>
            <th>态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in data.pending" :key="r.id">
            <td>{{ r.device_name }}</td>
            <td>{{ r.seq }}</td>
            <td>{{ r.payload }}</td>
            <td><span class="tag warn">{{ r.status }}</span></td>
          </tr>
          <tr v-if="!data.pending.length">
            <td colspan="4" class="msg">补传窗无待补行</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { api } from "../api";

const data = ref(null);
const deviceId = ref(1);
const filterDevice = ref("");
const q = ref("");
const msg = ref("");
const err = ref(false);

async function load() {
  err.value = false;
  const params = new URLSearchParams();
  if (filterDevice.value) params.set("device_id", filterDevice.value);
  if (q.value) params.set("q", q.value);
  data.value = await api.get(`/补传窗?${params.toString()}`);
}
async function push() {
  err.value = false;
  try {
    const r = await api.post("/补传窗/推送", { device_id: deviceId.value });
    msg.value = `已推送 ${r.sent} 条，剩余积压 ${r.pending}`;
    await load();
  } catch (e) {
    err.value = true;
    msg.value = String(e.message || e);
  }
}
onMounted(load);
</script>
