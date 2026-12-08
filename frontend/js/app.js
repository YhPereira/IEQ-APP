const API_BASE =
  window.IEQ_API_BASE ||
  (window.location.protocol === "file:"
    ? "http://127.0.0.1:8000"
    : `${window.location.protocol}//${window.location.hostname}:8000`);

function lerSessaoArmazenada(storage, persistente) {
  const token = storage.getItem("ieq_token");
  const dadosUsuario = storage.getItem("ieq_user");
  if (!token || !dadosUsuario) return null;

  try {
    const usuario = JSON.parse(dadosUsuario);
    if (!usuario || typeof usuario !== "object" || Array.isArray(usuario)) return null;
    return { token, usuario, persistente };
  } catch {
    return null;
  }
}

function limparSessaoArmazenada(storage) {
  storage.removeItem("ieq_token");
  storage.removeItem("ieq_user");
}

const savedSession =
  lerSessaoArmazenada(localStorage, true) ||
  lerSessaoArmazenada(sessionStorage, false);
let authToken = savedSession ? savedSession.token : "";
let currentUser = savedSession ? savedSession.usuario : null;
let authStorage = savedSession
  ? (savedSession.persistente ? localStorage : sessionStorage)
  : null;

if (savedSession) {
  limparSessaoArmazenada(savedSession.persistente ? sessionStorage : localStorage);
} else {
  limparSessaoArmazenada(localStorage);
  limparSessaoArmazenada(sessionStorage);
}

const authSection = document.getElementById("authSection");
const appMain = document.getElementById("appMain");
const viewContainer = document.getElementById("viewContainer");
const authFeedback = document.getElementById("authFeedback");

const loginForm = document.getElementById("loginForm");
const cadastroForm = document.getElementById("cadastroForm");
const cadVisitante = document.getElementById("cadVisitante");
const visitanteFields = document.getElementById("visitanteFields");

document.querySelectorAll("[data-auth-tab]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("[data-auth-tab]").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const isLogin = btn.dataset.authTab === "login";
    loginForm.classList.toggle("hidden", !isLogin);
    cadastroForm.classList.toggle("hidden", isLogin);
    authFeedback.textContent = "";
  });
});

cadVisitante.addEventListener("change", () => {
  const show = cadVisitante.checked;
  visitanteFields.classList.toggle("hidden", !show);
  document.getElementById("cadTelefone").required = show;
  document.getElementById("cadEndereco").required = show;
});

async function apiFetch(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch {
    throw new Error(
      `Não foi possível conectar à API (${API_BASE}). Inicie o backend e confira a configuração CORS.`
    );
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Erro na requisição.");
  }
  return data;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function safeLink(value) {
  if (typeof value !== "string") return "";
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? url.href : "";
  } catch {
    return "";
  }
}

function salvarSessao(token, usuario, manterConectado = false) {
  authToken = token;
  currentUser = usuario;
  const storage = manterConectado ? localStorage : sessionStorage;
  const outroStorage = manterConectado ? sessionStorage : localStorage;
  authStorage = storage;
  limparSessaoArmazenada(outroStorage);
  storage.setItem("ieq_token", token);
  storage.setItem("ieq_user", JSON.stringify(usuario));
  atualizarInterfaceSessao();
}

function encerrarSessao() {
  authToken = "";
  currentUser = null;
  authStorage = null;
  limparSessaoArmazenada(localStorage);
  limparSessaoArmazenada(sessionStorage);
  atualizarInterfaceSessao();
}

function atualizarInterfaceSessao() {
  const logado = Boolean(authToken && currentUser);
  authSection.classList.toggle("hidden", logado);
  appMain.classList.toggle("hidden", !logado);
  document.getElementById("btnPerfilTop").classList.toggle("hidden", !logado);
  document.getElementById("btnSair").classList.toggle("hidden", !logado);

  if (!logado) return;

  const isPastor = currentUser.role === "pastor";
  const isAdmin = currentUser.role === "admin";
  const roleShortcuts = document.getElementById("roleShortcuts");
  roleShortcuts.classList.toggle("hidden", !(isPastor || isAdmin));
  document.getElementById("btnPainelPastor").classList.toggle("hidden", !isPastor);
  document.getElementById("btnPainelAdmin").classList.toggle("hidden", !isAdmin);

  renderViewSafely("igreja");
}

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  authFeedback.textContent = "";
  try {
    const data = await apiFetch("/api/login", {
      method: "POST",
      body: JSON.stringify({
        email: document.getElementById("loginEmail").value,
        senha: document.getElementById("loginSenha").value,
      }),
    });
    salvarSessao(
      data.token,
      data.usuario,
      document.getElementById("loginRemember").checked
    );
  } catch (err) {
    authFeedback.textContent = err.message;
  }
});

cadastroForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  authFeedback.textContent = "";
  const isVisitante = cadVisitante.checked;
  try {
    const data = await apiFetch("/api/cadastro", {
      method: "POST",
      body: JSON.stringify({
        nome_completo: document.getElementById("cadNome").value,
        email: document.getElementById("cadEmail").value,
        senha: document.getElementById("cadSenha").value,
        is_visitante: isVisitante,
        telefone: isVisitante ? document.getElementById("cadTelefone").value : null,
        endereco: isVisitante ? document.getElementById("cadEndereco").value : null,
        pedido_oracao: isVisitante ? document.getElementById("cadPedidoOracao").value : null,
      }),
    });
    salvarSessao(data.token, data.usuario);
  } catch (err) {
    authFeedback.textContent = err.message;
  }
});

document.getElementById("btnSair").addEventListener("click", encerrarSessao);
document.getElementById("btnPerfilTop").addEventListener("click", () => renderViewSafely("perfil"));

document.querySelectorAll("[data-view]").forEach((btn) => {
  btn.addEventListener("click", () => renderViewSafely(btn.dataset.view));
});

async function renderViewSafely(view) {
  try {
    await renderView(view);
  } catch (err) {
    viewContainer.innerHTML = `
      <h2>Não foi possível carregar</h2>
      <p class="hint">${escapeHtml(err.message || "Verifique sua conexão e tente novamente.")}</p>
    `;
  }
}

async function renderView(view) {
  if (view === "igreja") {
    viewContainer.innerHTML = `
      <h2>Igreja do Evangelho Quadrangular - Cobilândia</h2>
      <p class="hint">Bem-vindo(a), ${escapeHtml(currentUser.nome_completo)}!</p>
      <div class="list-card">
        <h3>Nossa Comunidade</h3>
        <p>Acompanhe cultos, eventos, escalas de ministérios, devocionais, discipulados e transmissões ao vivo.</p>
      </div>
    `;
    return;
  }

  if (view === "perfil") {
    viewContainer.innerHTML = `
      <h2>Meu Perfil</h2>
      <form id="perfilForm" class="stack">
        <label>Nome completo <input type="text" id="perfNome" value="${escapeHtml(currentUser.nome_completo || "")}" required /></label>
        <label>Telefone <input type="tel" id="perfTel" value="${escapeHtml(currentUser.telefone || "")}" /></label>
        <label>Endereço <input type="text" id="perfEnd" value="${escapeHtml(currentUser.endereco || "")}" /></label>
        <button type="submit" class="btn-primary">Salvar Alterações</button>
      </form>
      <p id="perfilFeedback" class="feedback"></p>
    `;
    document.getElementById("perfilForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const atualizado = await apiFetch("/api/me", {
          method: "PUT",
          body: JSON.stringify({
            nome_completo: document.getElementById("perfNome").value,
            telefone: document.getElementById("perfTel").value,
            endereco: document.getElementById("perfEnd").value,
          }),
        });
        currentUser = atualizado;
        authStorage.setItem("ieq_user", JSON.stringify(atualizado));
        document.getElementById("perfilFeedback").textContent = "Dados atualizados com sucesso.";
      } catch (err) {
        document.getElementById("perfilFeedback").textContent = err.message;
      }
    });
    return;
  }

  if (view === "mural_oracoes") {
    viewContainer.innerHTML = `
      <h2>Pedidos de Oração e Visitas</h2>
      <form id="pedidoForm" class="stack">
        <label>
          Tipo de solicitação
          <select id="pedidoTipo">
            <option value="oracao">Pedido de Oração</option>
            <option value="visita">Solicitação de Visita</option>
          </select>
        </label>
        <label>
          Mensagem
          <textarea id="pedidoMsg" rows="3" required placeholder="Compartilhe seu pedido"></textarea>
        </label>
        <button type="submit" class="btn-primary">Enviar Pedido</button>
      </form>
      <p id="pedidoFeedback" class="feedback"></p>
    `;
    document.getElementById("pedidoForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("/api/pedidos", {
          method: "POST",
          body: JSON.stringify({
            tipo: document.getElementById("pedidoTipo").value,
            mensagem: document.getElementById("pedidoMsg").value,
          }),
        });
        document.getElementById("pedidoMsg").value = "";
        document.getElementById("pedidoFeedback").textContent = "Pedido enviado para a liderança pastoral.";
      } catch (err) {
        document.getElementById("pedidoFeedback").textContent = err.message;
      }
    });
    return;
  }

  if (view === "agenda" || view === "eventos" || view === "ministerios") {
    const filtro = view === "eventos" ? "?categoria=evento" : view === "ministerios" ? "?categoria=escala" : "";
    const itens = await apiFetch(`/api/agenda${filtro}`);
    viewContainer.innerHTML = `
      <h2>${view === "eventos" ? "Eventos" : view === "ministerios" ? "Escalas de Ministérios" : "Agenda & Escalas"}</h2>
      ${
        itens.length
          ? itens
              .map(
                (i) => `
          <div class="list-card">
            <h3>${escapeHtml(i.titulo)} (${escapeHtml(i.categoria)})</h3>
            <p>${new Date(i.data_evento).toLocaleString("pt-BR")}${i.ministerio_departamento ? ` • ${escapeHtml(i.ministerio_departamento)}` : ""}</p>
            <p>${escapeHtml(i.descricao || "")}</p>
          </div>`
              )
              .join("")
          : `<p class="hint">Nenhum registro cadastrado no momento.</p>`
      }
    `;
    return;
  }

  if (view === "discipulado") {
    const lista = await apiFetch("/api/discipulados");
    viewContainer.innerHTML = `
      <h2>Discipulado</h2>
      ${
        lista.length
          ? lista
              .map(
                (d) => `
          <div class="list-card">
            <h3>Encontro #${escapeHtml(d.id)} - ${d.concluido ? "Concluído" : "Agendado"}</h3>
            <p>${new Date(d.data_encontro).toLocaleString("pt-BR")}</p>
            <p>${escapeHtml(d.observacoes || "Sem observações.")}</p>
          </div>`
              )
              .join("")
          : `<p class="hint">Nenhum encontro de discipulado vinculado.</p>`
      }
    `;
    return;
  }

  if (view === "painel_pastor") {
    const pedidos = await apiFetch("/api/pedidos");
    viewContainer.innerHTML = `
      <h2>Área Pastoral - Pedidos de Oração e Visitas</h2>
      ${
        pedidos.length
          ? pedidos
              .map(
                (p) => `
          <div class="list-card">
            <h3>[${escapeHtml(p.tipo.toUpperCase())}] ${escapeHtml(p.nome_visitante || "Membro")}</h3>
            <p>${escapeHtml(p.telefone_visitante || "")} ${p.endereco_visitante ? `• ${escapeHtml(p.endereco_visitante)}` : ""}</p>
            <p>${escapeHtml(p.mensagem)}</p>
          </div>`
              )
              .join("")
          : `<p class="hint">Nenhum pedido pendente.</p>`
      }
    `;
    return;
  }

  if (view === "painel_admin") {
    viewContainer.innerHTML = `
      <h2>Painel Admin - Publicar Conteúdo</h2>
      <form id="adminConteudoForm" class="stack">
        <label>
          Categoria
          <select id="admTipo">
            <option value="evento_ao_vivo">Evento ao Vivo</option>
            <option value="audio_video">Conteúdo (Áudio/Vídeo)</option>
            <option value="devocional">Devocional</option>
            <option value="noticia">Notícia</option>
            <option value="publicacao">Publicação</option>
            <option value="recado">Recado no Mural</option>
          </select>
        </label>
        <label>Título <input type="text" id="admTitulo" required /></label>
        <label>Descrição <textarea id="admDesc" rows="3"></textarea></label>
        <label>Link de Mídia / Transmissão (opcional) <input type="url" id="admUrl" placeholder="https://..." /></label>
        <button type="submit" class="btn-primary">Publicar</button>
      </form>
      <p id="admFeedback" class="feedback"></p>
    `;
    document.getElementById("adminConteudoForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("/api/conteudos", {
          method: "POST",
          body: JSON.stringify({
            tipo: document.getElementById("admTipo").value,
            titulo: document.getElementById("admTitulo").value,
            descricao: document.getElementById("admDesc").value,
            url_midia: document.getElementById("admUrl").value || null,
          }),
        });
        document.getElementById("adminConteudoForm").reset();
        document.getElementById("admFeedback").textContent = "Conteúdo publicado com sucesso.";
      } catch (err) {
        document.getElementById("admFeedback").textContent = err.message;
      }
    });
    return;
  }

  const secoesLocais = {
    plano_leitura: "Plano de Leitura",
    biblia: "Bíblia",
    doacao: "Doação",
  };
  if (secoesLocais[view]) {
    viewContainer.innerHTML = `
      <h2>${escapeHtml(secoesLocais[view])}</h2>
      <p class="hint">Esta seção ainda não possui integração configurada.</p>
    `;
    return;
  }

  const mapaTipos = {
    evento_ao_vivo: "evento_ao_vivo",
    mensagens: "audio_video",
    devocionais: "devocional",
    noticias: "noticia",
    publicacoes: "publicacao",
  };
  const tipoQuery = mapaTipos[view] ? `?tipo=${mapaTipos[view]}` : "";
  const conteudos = await apiFetch(`/api/conteudos${tipoQuery}`);
  viewContainer.innerHTML = `
    <h2>${view.replaceAll("_", " ").toUpperCase()}</h2>
    ${
      conteudos.length
        ? conteudos
            .map(
              (c) => `
        <div class="list-card">
          <h3>${escapeHtml(c.titulo)}</h3>
          <p>${escapeHtml(c.descricao || "")}</p>
          ${safeLink(c.url_midia) ? `<p><a href="${safeLink(c.url_midia)}" target="_blank" rel="noopener noreferrer">Acessar mídia / transmissão</a></p>` : ""}
        </div>`
            )
            .join("")
        : `<p class="hint">Nenhum conteúdo publicado nesta seção ainda.</p>`
    }
  `;
}

atualizarInterfaceSessao();