<template>
  <section class="card">
    <button class="link" @click="goBack">← Voltar</button>
    <h2>Detalhes da operadora</h2>

    <div v-if="loading" class="state">Carregando...</div>
    <div v-else-if="error" class="state error">{{ error }}</div>

    <div v-else>
      <div class="grid">
        <div><strong>CNPJ:</strong> {{ operadora.cnpj }}</div>
        <div><strong>Razão Social:</strong> {{ operadora.razao_social }}</div>
        <div><strong>Registro ANS:</strong> {{ operadora.registro_ans || '-' }}</div>
        <div><strong>Modalidade:</strong> {{ operadora.modalidade || '-' }}</div>
        <div><strong>UF:</strong> {{ operadora.uf || '-' }}</div>
        <div><strong>Total:</strong> {{ formatCurrency(operadora.total_despesas) }}</div>
      </div>

      <h3>Histórico de despesas</h3>
      <table class="table">
        <thead>
          <tr>
            <th>Ano</th>
            <th>Trimestre</th>
            <th>Total</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in despesas" :key="`${item.ano}-${item.trimestre}`">
            <td>{{ item.ano }}</td>
            <td>{{ item.trimestre }}</td>
            <td>{{ formatCurrency(item.total_despesas) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { fetchOperadora, fetchDespesas } from "../api";

const route = useRoute();
const router = useRouter();
const operadora = ref({});
const despesas = ref([]);
const loading = ref(false);
const error = ref("");

function formatCurrency(value) {
  const num = Number(value || 0);
  return num.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const cnpj = route.params.cnpj;
    operadora.value = await fetchOperadora(cnpj);
    const res = await fetchDespesas(cnpj);
    despesas.value = res.data || [];
  } catch (e) {
    error.value = "Falha ao carregar detalhes.";
  } finally {
    loading.value = false;
  }
}

function goBack() {
  router.back();
}

onMounted(load);
</script>
