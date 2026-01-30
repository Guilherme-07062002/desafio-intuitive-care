<template>
  <section class="card">
    <h2>Distribuição de despesas por UF</h2>
    <div v-if="loading" class="state">Carregando...</div>
    <div v-else-if="error" class="state error">{{ error }}</div>
    <canvas v-show="!loading && !error" ref="canvas" height="120"></canvas>
  </section>
</template>

<script setup>
import { ref, onMounted, nextTick } from "vue";
import { Chart } from "chart.js/auto";
import { fetchEstatisticas } from "../api";

const canvas = ref(null);
const loading = ref(false);
const error = ref("");
let chartInstance = null;

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const stats = await fetchEstatisticas();
    const data = stats.despesas_por_uf || [];
    const semCadastro = data.filter((d) => (d.uf || "SEM_UF") === "SEM_CADASTRO");
    const demais = data.filter((d) => (d.uf || "SEM_UF") !== "SEM_CADASTRO");
    const ordered = [...demais, ...semCadastro];

    const labels = ordered.map((d) => d.uf || "SEM_UF");
    const values = ordered.map((d) => Number(d.total_despesas || 0));

    await nextTick();

    if (chartInstance) {
      chartInstance.destroy();
    }

    chartInstance = new Chart(canvas.value, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Total de despesas",
            data: values,
            backgroundColor: "#4f46e5"
          }
        ]
      },
      options: {
        responsive: true,
        plugins: {
          legend: { display: false }
        }
      }
    });
  } catch (e) {
    error.value = "Falha ao carregar gráfico.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>
