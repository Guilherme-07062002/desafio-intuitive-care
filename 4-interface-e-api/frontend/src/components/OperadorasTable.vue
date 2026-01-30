<template>
  <section class="card">
    <div class="card-header">
      <h2>Lista de operadoras</h2>
      <div class="search">
        <input v-model="query" placeholder="Buscar por CNPJ ou razão social" />
        <button @click="load">Buscar</button>
      </div>
    </div>

    <div v-if="loading" class="state">Carregando...</div>
    <div v-else-if="error" class="state error">{{ error }}</div>
    <div v-else-if="operadoras.length === 0" class="state">Nenhum resultado.</div>

    <table v-else class="table">
      <thead>
        <tr>
          <th>CNPJ</th>
          <th>Razão Social</th>
          <th>UF</th>
          <th>Total Despesas</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in operadoras" :key="item.cnpj">
          <td>{{ item.cnpj }}</td>
          <td>{{ item.razao_social }}</td>
          <td>{{ item.uf || '-' }}</td>
          <td>{{ formatCurrency(item.total_despesas) }}</td>
          <td>
            <RouterLink :to="`/operadoras/${item.cnpj}`">Detalhes</RouterLink>
          </td>
        </tr>
      </tbody>
    </table>

    <div class="pagination">
      <button :disabled="page === 1" @click="prev">Anterior</button>
      <span>Página {{ page }} de {{ pages }}</span>
      <button :disabled="page >= pages" @click="next">Próxima</button>
    </div>
  </section>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { fetchOperadoras } from "../api";
import { RouterLink } from "vue-router";

const operadoras = ref([]);
const loading = ref(false);
const error = ref("");
const page = ref(1);
const pages = ref(1);
const limit = ref(20);
const query = ref("");

function formatCurrency(value) {
  const num = Number(value || 0);
  return num.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const res = await fetchOperadoras({ page: page.value, limit: limit.value, q: query.value });
    operadoras.value = res.data;
    page.value = res.page;
    pages.value = res.pages;
  } catch (e) {
    error.value = "Falha ao carregar operadoras.";
  } finally {
    loading.value = false;
  }
}

function next() {
  if (page.value < pages.value) {
    page.value += 1;
    load();
  }
}

function prev() {
  if (page.value > 1) {
    page.value -= 1;
    load();
  }
}

onMounted(load);
</script>
