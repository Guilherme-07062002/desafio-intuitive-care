import { createRouter, createWebHistory } from "vue-router";
import OperadorasTable from "./components/OperadorasTable.vue";
import OperadoraDetalhe from "./components/OperadoraDetalhe.vue";

const routes = [
  { path: "/", component: OperadorasTable },
  { path: "/operadoras/:cnpj", component: OperadoraDetalhe, props: true }
];

export default createRouter({
  history: createWebHistory(),
  routes
});
