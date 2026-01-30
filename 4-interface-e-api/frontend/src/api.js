const BASE_URL = import.meta.env.VITE_API_URL || "";

async function request(path) {
  const res = await fetch(`${BASE_URL}${path}`);
  if (!res.ok) {
    const msg = await res.text();
    throw new Error(msg || "Erro na API");
  }
  return res.json();
}

export function fetchOperadoras({ page, limit, q }) {
  const params = new URLSearchParams({ page, limit });
  if (q) params.set("q", q);
  return request(`/api/operadoras?${params.toString()}`);
}

export function fetchOperadora(cnpj) {
  return request(`/api/operadoras/${cnpj}`);
}

export function fetchDespesas(cnpj) {
  return request(`/api/operadoras/${cnpj}/despesas`);
}

export function fetchEstatisticas() {
  return request("/api/estatisticas");
}
