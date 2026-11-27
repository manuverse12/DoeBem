/* =========================================================
   DoeBem - Estoque (saldo disponível por item)
   ========================================================= */

const LIMITE_ESTOQUE_BAIXO = 5;

async function carregarEstoque() {
  const tbody = document.getElementById("tabelaEstoque");
  try {
    const estoque = await apiRequest("/api/estoque");
    if (!estoque || estoque.length === 0) {
      tbody.innerHTML = '<tr><td colspan="5" class="empty-state">Nenhum item em estoque.</td></tr>';
      return;
    }
    tbody.innerHTML = estoque
      .map((e) => {
        let situacao = '<span class="badge badge-aprovado">Normal</span>';
        if (e.quantidade_disponivel === 0) {
          situacao = '<span class="badge badge-reprovado">Esgotado</span>';
        } else if (e.quantidade_disponivel <= LIMITE_ESTOQUE_BAIXO) {
          situacao = '<span class="badge badge-pendente">Estoque baixo</span>';
        }
        return `
          <tr>
            <td>${escapeHtml(e.categoria)}</td>
            <td>${escapeHtml(e.descricao)}</td>
            <td>${escapeHtml(e.estado)}</td>
            <td><strong>${e.quantidade_disponivel}</strong></td>
            <td>${situacao}</td>
          </tr>`;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty-state">${escapeHtml(err.message)}</td></tr>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  carregarEstoque();
  filtrarTabela("buscaEstoque", "tabelaEstoque");
});