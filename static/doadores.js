/* =========================================================
   DoeBem - CRUD de Doadores
   ========================================================= */

async function carregarDoadores() {
  const tbody = document.getElementById("tabelaDoadores");
  try {
    const doadores = await apiRequest("/api/doadores");
    if (!doadores || doadores.length === 0) {
      tbody.innerHTML = '<tr><td colspan="5" class="empty-state">Nenhum doador cadastrado.</td></tr>';
      return;
    }
    tbody.innerHTML = doadores
      .map(
        (d) => `
        <tr>
          <td>${escapeHtml(d.nome)}</td>
          <td>${escapeHtml(d.telefone || "-")}</td>
          <td>${escapeHtml(d.email || "-")}</td>
          <td>${formatarData((d.data_cadastro || "").split(" ")[0])}</td>
          <td class="actions-cell">
            <button class="icon-btn" onclick='editarDoador(${JSON.stringify(d)})'>✏️</button>
            <button class="icon-btn danger" onclick="excluirDoador(${d.id_doador})">🗑️</button>
          </td>
        </tr>`
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty-state">${escapeHtml(err.message)}</td></tr>`;
  }
}

function abrirNovoDoador() {
  document.getElementById("formDoador").reset();
  document.getElementById("doadorId").value = "";
  document.getElementById("modalDoadorTitulo").textContent = "Novo Doador";
  openModal("modalDoador");
}

function editarDoador(d) {
  document.getElementById("doadorId").value = d.id_doador;
  document.getElementById("doadorNome").value = d.nome;
  document.getElementById("doadorTelefone").value = d.telefone || "";
  document.getElementById("doadorEmail").value = d.email || "";
  document.getElementById("modalDoadorTitulo").textContent = "Editar Doador";
  openModal("modalDoador");
}

async function excluirDoador(id) {
  if (!confirm("Deseja realmente excluir este doador?")) return;
  try {
    await apiRequest(`/api/doadores/${id}`, "DELETE");
    showToast("Doador excluído com sucesso.");
    carregarDoadores();
  } catch (err) {
    showToast(err.message, "error");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  carregarDoadores();
  filtrarTabela("buscaDoador", "tabelaDoadores");

  document.getElementById("formDoador").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("doadorId").value;
    const payload = {
      nome: document.getElementById("doadorNome").value.trim(),
      telefone: document.getElementById("doadorTelefone").value.trim(),
      email: document.getElementById("doadorEmail").value.trim(),
    };

    try {
      if (id) {
        await apiRequest(`/api/doadores/${id}`, "PUT", payload);
        showToast("Doador atualizado com sucesso.");
      } else {
        await apiRequest("/api/doadores", "POST", payload);
        showToast("Doador cadastrado com sucesso.");
      }
      closeModal("modalDoador");
      carregarDoadores();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});