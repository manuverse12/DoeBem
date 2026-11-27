/* =========================================================
   DoeBem - Menu (números ao vivo no banner)
   ========================================================= */

document.addEventListener("DOMContentLoaded", async () => {
  try {
    const d = await apiRequest("/api/dashboard");
    if (!d) return;
    document.getElementById("heroDoadores").textContent = d.doadores;
    document.getElementById("heroItens").textContent = d.itens_disponiveis;
    document.getElementById("heroDoacoesMes").textContent = d.doacoes_no_mes;
    document.getElementById("heroBeneficiarios").textContent = d.beneficiarios;
  } catch (err) {
    /* se falhar, os chips ficam com "-" sem quebrar o menu */
  }
});