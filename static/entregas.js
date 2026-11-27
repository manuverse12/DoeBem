/* =========================================================
   DoeBem - Doações Distribuídas (entregas às instituições)
   ========================================================= */

let contadorLinhaEntrega = 0;
let itensDisponiveisCache = [];

// Andamento da entrega (o DoeJá executa e devolve o status)
const STATUS_ENTREGA = {
  AGUARDANDO: ["Aguardando DoeJá", "tag-aviso"],
  AGENDADA: ["Agendada", "tag-info"],
  ENTREGUE: ["Entregue", "tag-ok"],
  CANCELADA: ["Cancelada", "tag-baixo"],
};

function celulaStatusEntrega(e) {
  const [rotulo, classe] = STATUS_ENTREGA[e.status_entrega] || [e.status_entrega || "-", "tag-info"];
  let extra = "";
  if (e.status_envio === "FALHA" || e.status_envio === "PENDENTE") {
    extra = `<span class="sync-info erro" title="${escapeHtml(e.erro_envio || "")}">Não enviada ao DoeJá</span>`;
  } else if (e.status_envio === "ENVIADA" && e.status_entrega === "AGUARDANDO") {
    extra = '<span class="sync-info">Enviada ao DoeJá</span>';
  }
  return `<span class="tag ${classe}">${rotulo}</span>${extra}`;
}

async function reenviarEntrega(id) {
  try {
    await apiRequest(`/api/entregas/${id}/reenviar`, "POST");
    showToast("Entrega enviada ao DoeJá.");
  } catch (err) {
    showToast(err.message, "error");
  }
  carregarEntregas();
}

function optionsItensDisponiveis() {
  if (itensDisponiveisCache.length === 0) {
    return '<option value="">Nenhum item disponível em estoque</option>';
  }
  return itensDisponiveisCache
    .map(
      (i) =>
        `<option value="${i.id_item}" data-max="${i.quantidade_disponivel}">${i.categoria} - ${i.descricao} (saldo: ${i.quantidade_disponivel})</option>`
    )
    .join("");
}

function criarLinhaEntrega() {
  contadorLinhaEntrega++;
  const id = contadorLinhaEntrega;
  const div = document.createElement("div");
  div.className = "item-line entrega-line";
  div.id = `linhaEntrega${id}`;

  div.innerHTML = `
    <select class="entrega-item">${optionsItensDisponiveis()}</select>
    <input type="number" class="entrega-quantidade" min="1" value="1" required>
    <button type="button" class="btn-remove-line" onclick="removerLinhaEntrega(${id})">✕</button>
  `;
  return div;
}

function adicionarLinhaEntrega() {
  document.getElementById("listaItensEntrega").appendChild(criarLinhaEntrega());
}

function removerLinhaEntrega(id) {
  const linha = document.getElementById(`linhaEntrega${id}`);
  if (linha) linha.remove();
}

async function carregarInstituicoesSelect() {
  const select = document.getElementById("entregaInstituicao");
  try {
    const instituicoes = await apiRequest("/api/instituicoes");
    select.innerHTML = instituicoes.length
      ? instituicoes.map((i) => `<option value="${i.id_instituicao}">${escapeHtml(i.nome)}</option>`).join("")
      : '<option value="">Nenhuma instituição cadastrada</option>';
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function carregarItensDisponiveis() {
  try {
    itensDisponiveisCache = await apiRequest("/api/itens-disponiveis");
  } catch (err) {
    itensDisponiveisCache = [];
    showToast(err.message, "error");
  }
}

async function carregarEntregas() {
  const tbody = document.getElementById("tabelaEntregas");
  try {
    const entregas = await apiRequest("/api/entregas");
    if (!entregas || entregas.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty-state">Nenhuma entrega registrada.</td></tr>';
      return;
    }
    tbody.innerHTML = entregas
      .map(
        (e) => `
        <tr>
          <td>#${e.id_entrega}</td>
          <td>${escapeHtml(e.instituicao)}</td>
          <td>${formatarData(e.data_entrega)}</td>
          <td>${e.quantidade_beneficiados}</td>
          <td>${e.itens.length} item(ns)</td>
          <td>${celulaStatusEntrega(e)}</td>
          <td class="actions-cell">
            <button class="icon-btn" onclick='verDetalhesEntrega(${JSON.stringify(e)})'>👁️</button>
            ${
              e.status_envio === "FALHA" || e.status_envio === "PENDENTE"
                ? `<button class="icon-btn" title="Reenviar ao DoeJá" onclick="reenviarEntrega(${e.id_entrega})">↻</button>`
                : ""
            }
          </td>
        </tr>`
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-state">${escapeHtml(err.message)}</td></tr>`;
  }
}

function verDetalhesEntrega(e) {
  const body = document.getElementById("detalhesEntregaBody");
  body.innerHTML = `
    <p><strong>Instituição:</strong> ${escapeHtml(e.instituicao)}</p>
    <p><strong>Data:</strong> ${formatarData(e.data_entrega)}</p>
    <p><strong>Pessoas beneficiadas:</strong> ${e.quantidade_beneficiados}</p>
    <p><strong>Status:</strong> ${celulaStatusEntrega(e)}</p>
    ${e.responsavel_doeja ? `<p><strong>Responsável no DoeJá:</strong> ${escapeHtml(e.responsavel_doeja)}</p>` : ""}
    ${e.status_envio === "FALHA" && e.erro_envio ? `<p><strong>Erro no envio:</strong> ${escapeHtml(e.erro_envio)}</p>` : ""}
    <p><strong>Observação:</strong> ${escapeHtml(e.observacao || "-")}</p>
    <hr style="border:none;border-top:1px solid var(--borda); margin:14px 0;">
    <p style="font-weight:700; color:var(--azul-escuro); font-size:13px;">Itens entregues:</p>
    <ul class="list-simple">
      ${e.itens
        .map(
          (it) =>
            `<li><span>${escapeHtml(it.descricao)} <small style="color:#a3adc2">(${escapeHtml(it.categoria)})</small></span><span class="tag tag-ok">${it.quantidade} un.</span></li>`
        )
        .join("")}
    </ul>
  `;
  openModal("modalDetalhesEntrega");
}

async function abrirNovaEntrega() {
  document.getElementById("formEntrega").reset();
  document.getElementById("entregaData").value = new Date().toISOString().split("T")[0];

  await Promise.all([carregarInstituicoesSelect(), carregarItensDisponiveis()]);

  const container = document.getElementById("listaItensEntrega");
  container.innerHTML = "";

  if (itensDisponiveisCache.length === 0) {
    container.innerHTML = '<p class="empty-state">Não há itens disponíveis em estoque para distribuição.</p>';
  } else {
    container.appendChild(criarLinhaEntrega());
  }
  openModal("modalEntrega");
}

document.addEventListener("DOMContentLoaded", () => {
  carregarEntregas();
  filtrarTabela("buscaEntrega", "tabelaEntregas");

  document.getElementById("formEntrega").addEventListener("submit", async (e) => {
    e.preventDefault();

    const linhas = document.querySelectorAll("#listaItensEntrega .entrega-line");
    const itens = [];
    for (const linha of linhas) {
      const select = linha.querySelector(".entrega-item");
      const qtdInput = linha.querySelector(".entrega-quantidade");
      const idItem = parseInt(select.value);
      const quantidade = parseInt(qtdInput.value);
      const max = parseInt(select.selectedOptions[0]?.dataset.max || 0);

      if (!idItem) continue;
      if (quantidade > max) {
        showToast(`Quantidade maior que o saldo disponível (${max}).`, "error");
        return;
      }
      itens.push({ id_item: idItem, quantidade });
    }

    if (itens.length === 0) {
      showToast("Selecione ao menos um item para distribuir.", "error");
      return;
    }

    const payload = {
      id_instituicao: parseInt(document.getElementById("entregaInstituicao").value),
      data_entrega: document.getElementById("entregaData").value,
      quantidade_beneficiados: parseInt(document.getElementById("entregaBeneficiados").value),
      observacao: document.getElementById("entregaObservacao").value.trim(),
      itens,
    };

    try {
      const resp = await apiRequest("/api/entregas", "POST", payload);
      if (resp && resp.enviada_doeja === false) {
        showToast(resp.aviso, "error");
      } else {
        showToast("Entrega registrada e enviada ao DoeJá!");
      }
      closeModal("modalEntrega");
      carregarEntregas();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});