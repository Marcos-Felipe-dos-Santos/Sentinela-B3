// Avisa quando o servidor local não responde: sem isto, a tela ficaria velha em silêncio.
const avisoDeConexao = document.getElementById("sem-conexao");
document.addEventListener("htmx:sendError", () => { avisoDeConexao.hidden = false; });
document.addEventListener("htmx:afterOnLoad", () => { avisoDeConexao.hidden = true; });
