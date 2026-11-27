/* =========================================================
   DoeBem - Doações Recebidas (com itens dinâmicos e triagem)
   ========================================================= */

let contadorLinhaItem = 0;

function estadosDisponiveis() {
  return ["NOVO", "BOM", "REGULAR", "INADEQUADO"];
}

function criarLinhaItem() {
  contadorLinhaItem++;
  const id = contadorLinhaItem;
  const div = document.createElement("div");
  div.className = "item-line";
  div.id = `linhaItem${id}`;

  const optionsTipos = TIPOS_DOACAO.map((t) => `<option value="${t}">${t.replaceAll("_", " ")}</option>`).join("");
  const optionsEstado = estadosDisponiveis().map((e) => `<option value="${e}">${e}</option>`).join("");

  div.innerHTML = `
    <select class="item-categoria">${optionsTipos}</select>
    <input type="text" class="item-descricao" placeholder="Descrição (ex: Camiseta infantil)" required>
    <input type="number" class="item-quantidade" min="1" value="1" required>
    <select class="item-estado">${optionsEstado}</select>
    <button type="button" class="btn-remove-line" onclick="removerLinhaItem(${id})">✕</button>
  `;
  return div;
}

function adicionarLinhaItem() {
  const container = document.getElementById("listaItensDoacao");
  container.appendChild(criarLinhaItem());
}

function removerLinhaItem(id) {
  const linha = document.getElementById(`linhaItem${id}`);
  if (linha) linha.remove();
}

async function carregarDoadoresSelect() {
  const select = document.getElementById("doacaoDoador");
  try {
    const doadores = await apiRequest("/api/doadores");
    select.innerHTML = doadores.length
      ? doadores.map((d) => `<option value="${d.id_doador}">${escapeHtml(d.nome)}</option>`).join("")
      : '<option value="">Nenhum doador cadastrado</option>';
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function carregarDoacoes() {
  const tbody = document.getElementById("tabelaDoacoes");
  try {
    const doacoes = await apiRequest("/api/doacoes");
    if (!doacoes || doacoes.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty-state">Nenhuma doação registrada.</td></tr>';
      return;
    }
    tbody.innerHTML = doacoes
      .map(
        (d) => `
        <tr>
          <td>#${d.id_doacao}</td>
          <td>${escapeHtml(d.doador)}</td>
          <td>${formatarData(d.data_doacao)}</td>
          <td>${d.itens.length} item(ns)</td>
          <td>${escapeHtml(d.observacao || "-")}</td>
          <td class="actions-cell">
            <button class="icon-btn" onclick='verDetalhesDoacao(${JSON.stringify(d)})'>👁️</button>
            <button class="icon-btn danger" onclick="excluirDoacao(${d.id_doacao})">🗑️</button>
          </td>
        </tr>`
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-state">${escapeHtml(err.message)}</td></tr>`;
  }
}

function verDetalhesDoacao(d) {
  const body = document.getElementById("detalhesDoacaoBody");
  body.innerHTML = `
    <p><strong>Doador:</strong> ${escapeHtml(d.doador)}</p>
    <p><strong>Data:</strong> ${formatarData(d.data_doacao)}</p>
    <p><strong>Observação:</strong> ${escapeHtml(d.observacao || "-")}</p>
    <hr style="border:none;border-top:1px solid var(--borda); margin:14px 0;">
    <p style="font-weight:700; color:var(--azul-escuro); font-size:13px;">Itens e resultado da triagem:</p>
    <ul class="list-simple">
      ${d.itens
        .map(
          (it) => `<li>
            <span>${escapeHtml(it.descricao)} <small style="color:#a3adc2">(${escapeHtml(it.categoria)}, qtd ${it.quantidade}, estado ${escapeHtml(it.estado)})</small></span>
            ${it.status === "APROVADO" ? '<span class="badge badge-aprovado">Aprovado</span>' : '<span class="badge badge-reprovado">Recusado</span>'}
          </li>`
        )
        .join("")}
    </ul>
  `;
  openModal("modalDetalhesDoacao");
}

async function excluirDoacao(id) {
  if (!confirm("Deseja realmente excluir esta doação e seus itens do estoque?")) return;
  try {
    await apiRequest(`/api/doacoes/${id}`, "DELETE");
    showToast("Doação excluída com sucesso.");
    carregarDoacoes();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function abrirNovaDoacao() {
  document.getElementById("formDoacao").reset();
  document.getElementById("doacaoData").value = new Date().toISOString().split("T")[0];
  const container = document.getElementById("listaItensDoacao");
  container.innerHTML = "";
  container.appendChild(criarLinhaItem());
  carregarDoadoresSelect();
  openModal("modalDoacao");
}

document.addEventListener("DOMContentLoaded", () => {
  carregarDoacoes();
  filtrarTabela("buscaDoacao", "tabelaDoacoes");

  document.getElementById("formDoacao").addEventListener("submit", async (e) => {
    e.preventDefault();

    const linhas = document.querySelectorAll("#listaItensDoacao .item-line");
    const itens = Array.from(linhas).map((linha) => ({
      categoria: linha.querySelector(".item-categoria").value,
      descricao: linha.querySelector(".item-descricao").value.trim(),
      quantidade: parseInt(linha.querySelector(".item-quantidade").value),
      estado: linha.querySelector(".item-estado").value,
    }));

    if (itens.length === 0) {
      showToast("Adicione ao menos um item.", "error");
      return;
    }

    const payload = {
      id_doador: parseInt(document.getElementById("doacaoDoador").value),
      data_doacao: document.getElementById("doacaoData").value,
      observacao: document.getElementById("doacaoObservacao").value.trim(),
      itens,
    };

    try {
      await apiRequest("/api/doacoes", "POST", payload);
      showToast("Doação registrada com sucesso!");
      closeModal("modalDoacao");
      carregarDoacoes();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});