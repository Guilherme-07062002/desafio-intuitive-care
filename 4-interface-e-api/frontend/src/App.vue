<template>
  <div class="app">
    <header class="header">
      <h1>Operadoras de Saúde</h1>
      <nav>
        <RouterLink to="/">Operadoras</RouterLink>
      </nav>
    </header>

    <main class="content">
      <StatsChart />
      <RouterView />
    </main>
  </div>
</template>

<script setup>
import { RouterView, RouterLink } from "vue-router";
import StatsChart from "./components/StatsChart.vue";
</script>
