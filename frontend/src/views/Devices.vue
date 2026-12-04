<template>
  <div>
    <div class="page-head">
      <div>
        <h1>端名册</h1>
        <p>设备登记与在线态，断线后入缓会进待补。</p>
      </div>
      <button class="secondary" @click="load">刷新</button>
    </div>
    <div class="panel">
      <table>
        <thead>
          <tr>
            <th>编号</th>
            <th>端名</th>
            <th>在线</th>
            <th>断线起</th>
            <th>积压</th>
            <th>最近见到</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="d in rows" :key="d.id">
            <td>{{ d.id }}</td>
            <td>{{ d.name }}</td>
            <td>
              <span class="tag" :class="d.online === '是' ? 'ok' : 'bad'">{{ d.online }}</span>
            </td>
            <td class="mono">{{ d.disconnect_since || "—" }}</td>
            <td class="mono">{{ d.pending }}</td>
            <td class="mono">{{ d.last_seen }}</td>
            <td class="row">
              <button @click="online(d.id)">标在线</button>
              <button class="secondary" @click="offline(d.id)">标离线</button>
            </td>
          </tr>
        </tbody>
      </table>
      <p class="msg">
        断线处置：<span class="tag" :class="offlineMode === '拒收' ? 'warn' : ''">{{ offlineMode }}</span>
        · 切换在策略页
      </p>
      <p class="msg" :class="{ err }">{{ msg }}</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { api } from "../api";

const rows = ref([]);
const offlineMode = ref("待补");
const msg = ref("");
const err = ref(false);

async function load() {
  err.value = false;
  rows.value = await api.get("/端名册");
  const pol = await api.get("/策略页");
  offlineMode.value = pol.offline_mode;
  msg.value = `共 ${rows.value.length} 台`;
}
async function online(id) {
  try {
    await api.post("/端名册/在线", { device_id: id });
    await load();
  } catch (e) {
    err.value = true;
    msg.value = String(e.message || e);
  }
}
async function offline(id) {
  try {
    await api.post("/端名册/离线", { device_id: id });
    await load();
  } catch (e) {
    err.value = true;
    msg.value = String(e.message || e);
  }
}
onMounted(load);
</script>
