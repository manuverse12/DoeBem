/* =========================================================
   DoeBem - Tela de Login
   ========================================================= */

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("loginForm");
  const errorBox = document.getElementById("loginError");

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    errorBox.style.display = "none";

    const email = document.getElementById("email").value.trim();
    const senha = document.getElementById("senha").value.trim();

    const submitBtn = form.querySelector("button[type=submit]");
    submitBtn.disabled = true;
    submitBtn.textContent = "Entrando...";

    try {
      const response = await fetch("/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, senha }),
      });
      const data = await response.json();

      if (response.ok && data.sucesso) {
        window.location.href = data.redirect || "/menu";
      } else {
        errorBox.textContent = data.mensagem || "E-mail ou senha inválidos.";
        errorBox.style.display = "block";
      }
    } catch (err) {
      errorBox.textContent = "Erro de conexão com o servidor.";
      errorBox.style.display = "block";
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Entrar";
    }
  });
});