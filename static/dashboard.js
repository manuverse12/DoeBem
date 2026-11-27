/* =========================================================
   DoeBem - Dashboard (indicadores dinâmicos)
   ========================================================= */

async function carregarDashboard() {
  try {
    const data = await apiRequest("/api/dashboard");
    if (!data) return;

    document.getElementById("kpiDoadores").textContent = data.doadores;
    document.getElementById("kpiBeneficiarios").textContent = data.beneficiarios;
    document.getElementById("kpiDoacoesRecebidas").textContent = data.doacoes_recebidas;
    document.getElementById("kpiDoacoesDistribuidas").textContent = data.doacoes_distribuidas;
    document.getElementById("kpiItensDisponiveis").textContent = data.itens_disponiveis;
    document.getElementById("kpiEstoqueBaixo").textContent = data.itens_estoque_baixo;
    document.getElementById("kpiDoacoesMes").textContent = data.doacoes_no_mes;
    document.getElementById("kpiBeneficiados").textContent = data.beneficiados_total;

    renderizarGraficoCategorias(data.por_categoria);
    renderizarCriticos(data.estoque_criticos, data.limite_estoque_baixo);
    renderizarUltimasDoacoes(data.ultimas_doacoes);
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderizarGraficoCategorias(categorias) {
  const container = document.getElementById("categoriaChart");
  if (!categorias || categorias.length === 0) {
    container.innerHTML = '<p class="empty-state">Nenhum item em estoque.</p>';
    return;
  }
  const max = Math.max(...categorias.map((c) => c.total), 1);
  container.innerHTML = categorias
    .map((c) => {
      const pct = Math.round((c.total / max) * 100);
      return `
        <div class="bar-row">
          <div class="bar-label">${escapeHtml(c.categoria)}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          <div class="bar-value">${c.total}</div>
        </div>`;
    })
    .join("");
}

function renderizarCriticos(lista, limite) {
  const ul = document.getElementById("listaCriticos");
  if (!lista || lista.length === 0) {
    ul.innerHTML = '<li class="empty-state">Nenhum item em estoque crítico. 🎉</li>';
    return;
  }
  ul.innerHTML = lista
    .map((item) => {
      const tag = item.quantidade_disponivel === 0
        ? '<span class="tag tag-baixo">ESGOTADO</span>'
        : `<span class="tag tag-baixo">${item.quantidade_disponivel} un.</span>`;
      return `<li><span>${escapeHtml(item.descricao)} <small style="color:#a3adc2">(${escapeHtml(item.categoria)})</small></span> ${tag}</li>`;
    })
    .join("");
}

function renderizarUltimasDoacoes(lista) {
  const ul = document.getElementById("listaUltimasDoacoes");
  if (!lista || lista.length === 0) {
    ul.innerHTML = '<li class="empty-state">Nenhuma doação registrada ainda.</li>';
    return;
  }
  ul.innerHTML = lista
    .map(
      (d) => `<li>
        <span>#${d.id_doacao} — <strong>${escapeHtml(d.doador)}</strong> ${d.observacao ? "· " + escapeHtml(d.observacao) : ""}</span>
        <span class="tag tag-ok">${formatarData(d.data_doacao)}</span>
      </li>`
    )
    .join("");
}

document.addEventListener("DOMContentLoaded", carregarDashboard);