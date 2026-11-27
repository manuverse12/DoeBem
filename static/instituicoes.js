/* =========================================================
   DoeBem - CRUD de Instituições Beneficiárias
   ========================================================= */

async function carregarInstituicoes() {
  const tbody = document.getElementById("tabelaInstituicoes");
  try {
    const instituicoes = await apiRequest("/api/instituicoes");
    if (!instituicoes || instituicoes.length === 0) {
      tbody.innerHTML = '<tr><td colspan="5" class="empty-state">Nenhuma instituição cadastrada.</td></tr>';
      return;
    }
    tbody.innerHTML = instituicoes
      .map(
        (i) => `
        <tr>
          <td>${escapeHtml(i.nome)}</td>
          <td>${escapeHtml(i.responsavel || "-")}</td>
          <td>${escapeHtml(i.telefone || "-")}</td>
          <td>${escapeHtml(i.endereco || "-")}</td>
          <td class="actions-cell">
            <button class="icon-btn" onclick='editarInstituicao(${JSON.stringify(i)})'>✏️</button>
            <button class="icon-btn danger" onclick="excluirInstituicao(${i.id_instituicao})">🗑️</button>
          </td>
        </tr>`
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty-state">${escapeHtml(err.message)}</td></tr>`;
  }
}

function abrirNovaInstituicao() {
  document.getElementById("formInstituicao").reset();
  document.getElementById("instituicaoId").value = "";
  document.getElementById("modalInstituicaoTitulo").textContent = "Nova Instituição";
  openModal("modalInstituicao");
}

function editarInstituicao(i) {
  document.getElementById("instituicaoId").value = i.id_instituicao;
  document.getElementById("instituicaoNome").value = i.nome;
  document.getElementById("instituicaoResponsavel").value = i.responsavel || "";
  document.getElementById("instituicaoTelefone").value = i.telefone || "";
  document.getElementById("instituicaoEmail").value = i.email || "";
  document.getElementById("instituicaoEndereco").value = i.endereco || "";
  document.getElementById("modalInstituicaoTitulo").textContent = "Editar Instituição";
  openModal("modalInstituicao");
}

async function excluirInstituicao(id) {
  if (!confirm("Deseja realmente excluir esta instituição?")) return;
  try {
    await apiRequest(`/api/instituicoes/${id}`, "DELETE");
    showToast("Instituição excluída com sucesso.");
    carregarInstituicoes();
  } catch (err) {
    showToast(err.message, "error");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  carregarInstituicoes();
  filtrarTabela("buscaInstituicao", "tabelaInstituicoes");

  document.getElementById("formInstituicao").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("instituicaoId").value;
    const payload = {
      nome: document.getElementById("instituicaoNome").value.trim(),
      responsavel: document.getElementById("instituicaoResponsavel").value.trim(),
      telefone: document.getElementById("instituicaoTelefone").value.trim(),
      email: document.getElementById("instituicaoEmail").value.trim(),
      endereco: document.getElementById("instituicaoEndereco").value.trim(),
    };

    try {
      if (id) {
        await apiRequest(`/api/instituicoes/${id}`, "PUT", payload);
        showToast("Instituição atualizada com sucesso.");
      } else {
        await apiRequest("/api/instituicoes", "POST", payload);
        showToast("Instituição cadastrada com sucesso.");
      }
      closeModal("modalInstituicao");
      carregarInstituicoes();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});