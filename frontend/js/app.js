const API_BASE = (window.IEQ_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "");

let authToken = localStorage.getItem("ieq_token") || "";
let currentUser = JSON.parse(localStorage.getItem("ieq_user") || "null");

const authSection = document.getElementById("authSection");
const appMain = document.getElementById("appMain");
const viewContainer = document.getElementById("viewContainer");
const authFeedback = document.getElementById("authFeedback");

const loginForm = document.getElementById("loginForm");
const cadastroForm = document.getElementById("cadastroForm");
const cadVisitante = document.getElementById("cadVisitante");
const visitanteFields = document.getElementById("visitanteFields");

function escapeHtml(value) {
  const entities = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  };
  return String(value ?? "").replace(/[&<>"']/g, (character) => entities[character]);
}

function safeExternalUrl(value) {
  try {
    const url = new URL(value);
    if (url.protocol === "http:" || url.protocol === "https:") {
      return escapeHtml(url.href);
    }
  } catch {
    return "";
  }
  return "";
}

const sectionFormConfig = {
  igreja: {
    title: "Informações da igreja",
    description: "Texto / informações",
    reference: "Endereço ou contato",
    details: "Horários e observações",
    date: false,
    url: false,
  },
  plano_leitura: {
    title: "Plano de leitura",
    description: "Leitura e orientação do dia",
    reference: "Referência bíblica",
    details: "Observações",
    date: true,
    url: true,
  },
  ministerios: {
    title: "Ministério",
    description: "Descrição do ministério",
    reference: "Liderança",
    details: "Horários e local",
    date: false,
    url: false,
  },
  biblia: {
    title: "Tema ou passagem bíblica",
    description: "Texto bíblico ou explicação",
    reference: "Livro e capítulo",
    details: "Tradução / versão",
    date: false,
    url: false,
  },
  doacao: {
    title: "Método de doação",
    description: "Instruções para contribuir",
    reference: "Chave Pix ou dados bancários",
    details: "Observações",
    date: false,
    url: true,
  },
};

function renderSectionContent(item) {
  const url = safeExternalUrl(item.url);
  return `
    <div class="list-card">
      <h3>${escapeHtml(item.titulo)}</h3>
      ${item.referencia ? `<p><strong>${escapeHtml(item.referencia)}</strong></p>` : ""}
      ${item.descricao ? `<p>${escapeHtml(item.descricao)}</p>` : ""}
      ${item.detalhes ? `<p>${escapeHtml(item.detalhes)}</p>` : ""}
      ${item.data_referencia ? `<p>${escapeHtml(new Date(`${item.data_referencia}T12:00:00`).toLocaleDateString("pt-BR"))}</p>` : ""}
      ${url ? `<p><a href="${url}" target="_blank" rel="noopener noreferrer">Abrir link</a></p>` : ""}
    </div>`;
}

function renderParticipants(participantes = []) {
  if (!participantes.length) return "";
  const tonalidades = {
    soprano: "Soprano",
    contralto: "Contralto",
    tenor: "Tenor",
    baritono: "Barítono",
    baixo: "Baixo",
  };
  return `
    <div class="list-card">
      <h4>Escala de participantes</h4>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Função</th><th>Nome</th><th>Voz</th></tr></thead>
          <tbody>
            ${participantes.map((p) => `
              <tr>
                <td>${escapeHtml(p.funcao)}</td>
                <td>${escapeHtml(p.nome)}</td>
                <td>${escapeHtml(tonalidades[p.tonalidade_vocal] || "")}</td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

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
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Erro na requisição.");
  }
  return data;
}

function salvarSessao(token, usuario) {
  authToken = token;
  currentUser = usuario;
  localStorage.setItem("ieq_token", token);
  localStorage.setItem("ieq_user", JSON.stringify(usuario));
  atualizarInterfaceSessao();
}

function encerrarSessao() {
  authToken = "";
  currentUser = null;
  localStorage.removeItem("ieq_token");
  localStorage.removeItem("ieq_user");
  atualizarInterfaceSessao();
}

function atualizarInterfaceSessao() {
  const logado = Boolean(authToken && currentUser);
  authSection.classList.toggle("hidden", logado);
  appMain.classList.toggle("hidden", !logado);
  document.getElementById("btnPerfilTop").classList.toggle("hidden", !logado);
  document.getElementById("btnSair").classList.toggle("hidden", !logado);

  if (!logado) return;

  const isLideranca = currentUser.role === "pastor" || currentUser.role === "admin";
  const roleShortcuts = document.getElementById("roleShortcuts");
  roleShortcuts.classList.toggle("hidden", !isLideranca);
  document.getElementById("btnPainelPastor").classList.toggle("hidden", !isLideranca);
  document.getElementById("btnPainelAdmin").classList.toggle("hidden", !isLideranca);

  renderView("igreja");
}

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  authFeedback.textContent = "";
  try {
    const data = await apiFetch("/api/login", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("loginUsername").value,
        senha: document.getElementById("loginSenha").value,
      }),
    });
    salvarSessao(data.token, data.usuario);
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
        username: document.getElementById("cadUsername").value,
        email: document.getElementById("cadEmail").value || null,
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
document.getElementById("btnPerfilTop").addEventListener("click", () => renderView("perfil"));

document.querySelectorAll("[data-view]").forEach((btn) => {
  btn.addEventListener("click", () => renderView(btn.dataset.view));
});

async function renderView(view) {
  if (view === "igreja") {
    const conteudos = await apiFetch("/api/secoes?secao=igreja");
    viewContainer.innerHTML = `
      <h2>Igreja do Evangelho Quadrangular - Cobilândia</h2>
      <p class="hint">Bem-vindo(a), ${escapeHtml(currentUser.nome_completo)} (@${escapeHtml(currentUser.username)})!</p>
      <div class="list-card">
        <h3>Nossa Comunidade</h3>
        <p>Acompanhe cultos, eventos, escalas de ministérios, devocionais, discipulados e transmissões ao vivo.</p>
      </div>
      ${conteudos.length ? conteudos.map(renderSectionContent).join("") : `<p class="hint">Nenhuma informação publicada nesta seção ainda.</p>`}
    `;
    return;
  }

  if (view === "perfil") {
    viewContainer.innerHTML = `
      <h2>Meu Perfil</h2>
      <form id="perfilForm" class="stack">
        <label>Nome completo <input type="text" id="perfNome" value="${escapeHtml(currentUser.nome_completo || "")}" required /></label>
        <label>E-mail (opcional) <input type="email" id="perfEmail" value="${escapeHtml(currentUser.email || "")}" /></label>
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
            email: document.getElementById("perfEmail").value || null,
            telefone: document.getElementById("perfTel").value,
            endereco: document.getElementById("perfEnd").value,
          }),
        });
        currentUser = atualizado;
        localStorage.setItem("ieq_user", JSON.stringify(atualizado));
        document.getElementById("perfilFeedback").textContent = "Dados atualizados com sucesso.";
      } catch (err) {
        document.getElementById("perfilFeedback").textContent = err.message;
      }
    });
    return;
  }

  if (view === "mural_oracoes") {
    const recados = await apiFetch("/api/conteudos?tipo=recado");
    viewContainer.innerHTML = `
      <h2>Pedidos de Oração e Visitas</h2>
      ${recados.length ? `
        <div class="list-card">
          <h3>Recados da igreja</h3>
          ${recados.map((recado) => {
            const url = safeExternalUrl(recado.url_midia);
            return `
              <div class="list-card">
                <h4>${escapeHtml(recado.titulo)}</h4>
                <p>${escapeHtml(recado.descricao || "")}</p>
                ${url ? `<p><a href="${url}" target="_blank" rel="noopener noreferrer">Abrir link</a></p>` : ""}
              </div>`;
          }).join("")}
        </div>` : ""}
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

  if (view === "plano_leitura" || view === "biblia" || view === "doacao") {
    const conteudos = await apiFetch(`/api/secoes?secao=${view}`);
    const titulos = {
      plano_leitura: "Plano de Leitura",
      biblia: "Bíblia",
      doacao: "Doação",
    };
    viewContainer.innerHTML = `
      <h2>${titulos[view]}</h2>
      ${conteudos.length ? conteudos.map(renderSectionContent).join("") : `<p class="hint">Nenhum conteúdo publicado nesta seção ainda.</p>`}
    `;
    return;
  }

  if (view === "agenda" || view === "eventos" || view === "ministerios") {
    const filtro = view === "eventos" ? "?categoria=evento" : view === "ministerios" ? "?categoria=escala" : "";
    const requisicoes = [apiFetch(`/api/agenda${filtro}`)];
    if (view === "ministerios") requisicoes.push(apiFetch("/api/secoes?secao=ministerios"));
    const resultados = await Promise.all(requisicoes);
    const itens = resultados[0];
    const ministerios = view === "ministerios" ? resultados[1] : [];
    viewContainer.innerHTML = `
      <h2>${view === "eventos" ? "Eventos" : view === "ministerios" ? "Escalas de Ministérios" : "Agenda & Escalas"}</h2>
      ${ministerios.length ? ministerios.map(renderSectionContent).join("") : ""}
      ${
        itens.length
          ? itens
              .map(
                (i) => `
          <div class="list-card">
            <h3>${escapeHtml(i.titulo)} (${escapeHtml(i.categoria)})</h3>
            <p>${escapeHtml(i.dia_semana)}, ${escapeHtml(new Date(i.data_evento).toLocaleString("pt-BR"))}${i.ministerio_departamento ? ` • ${escapeHtml(i.ministerio_departamento)}` : ""}</p>
            <p>${escapeHtml(i.descricao || "")}</p>
            ${renderParticipants(i.participantes)}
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
            <p>Discipulador: ${escapeHtml(d.discipulador_nome)} • Discípulo: ${escapeHtml(d.discipulo_nome)}</p>
            <p>${escapeHtml(new Date(d.data_encontro).toLocaleString("pt-BR"))}</p>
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
            <h3>[${escapeHtml(String(p.tipo).toUpperCase())}] ${escapeHtml(p.nome_visitante || "Membro")}</h3>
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
    const [conteudosAtuais, agendaAtual, secoesAtuais, usuarios, discipuladosAtuais] = await Promise.all([
      apiFetch("/api/conteudos"),
      apiFetch("/api/agenda"),
      apiFetch("/api/secoes"),
      apiFetch("/api/usuarios"),
      apiFetch("/api/discipulados"),
    ]);
    const opcoesUsuarios = usuarios
      .map((u) => `<option value="${escapeHtml(u.id)}">${escapeHtml(u.nome_completo)} (@${escapeHtml(u.username)})</option>`)
      .join("");

    viewContainer.innerHTML = `
      <h2>Painel de Gerenciamento</h2>

      <div class="list-card">
        <h3>Publicar Conteúdo, Mídia e Notícias</h3>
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
          <button type="submit" class="btn-primary">Publicar Conteúdo</button>
        </form>
      </div>

      <div class="list-card">
        <h3>Informações das seções</h3>
        <form id="adminSecaoForm" class="stack">
          <label>
            Seção
            <select id="secaoTipo">
              <option value="igreja">Igreja</option>
              <option value="plano_leitura">Plano de leitura</option>
              <option value="ministerios">Ministérios</option>
              <option value="biblia">Bíblia</option>
              <option value="doacao">Doação</option>
            </select>
          </label>
          <label><span id="secaoTituloLabel">Título</span><input type="text" id="secaoTitulo" maxlength="160" required /></label>
          <label><span id="secaoDescricaoLabel">Descrição</span><textarea id="secaoDescricao" rows="3" maxlength="5000"></textarea></label>
          <label><span id="secaoReferenciaLabel">Referência</span><input type="text" id="secaoReferencia" maxlength="300" /></label>
          <label><span id="secaoDetalhesLabel">Detalhes</span><textarea id="secaoDetalhes" rows="2" maxlength="3000"></textarea></label>
          <label id="secaoDataLabel">Data de referência <input type="date" id="secaoData" /></label>
          <label id="secaoUrlLabel">Link externo (opcional) <input type="url" id="secaoUrl" placeholder="https://..." /></label>
          <button type="submit" class="btn-primary">Publicar nesta seção</button>
        </form>
      </div>

      <div class="list-card">
        <h3>Agenda, Eventos e Escalas</h3>
        <form id="adminAgendaForm" class="stack">
          <label>
            Tipo
            <select id="agCategoria">
              <option value="culto">Culto</option>
              <option value="evento">Evento</option>
              <option value="escala">Escala de Ministério</option>
            </select>
          </label>
          <label>Título <input type="text" id="agTitulo" required placeholder="Ex: Culto da Família / Escala Louvor" /></label>
          <label>Ministério / Departamento (opcional) <input type="text" id="agMin" placeholder="Ex: Louvor, Recepção, Infantil" /></label>
          <label>Data e Hora <input type="datetime-local" id="agData" required /></label>
          <p id="agDiaSemana" class="hint"></p>
          <label>Descrição <textarea id="agDesc" rows="2"></textarea></label>
          <div class="stack">
            <strong>Participantes da escala</strong>
            <div id="agParticipantes" class="stack"></div>
            <button type="button" id="agAddParticipante" class="icon-btn">Adicionar participante</button>
          </div>
          <button type="submit" class="btn-primary">Adicionar na Agenda</button>
        </form>
      </div>

      <div class="list-card">
        <h3>Agendar discipulado</h3>
        <form id="adminDiscipuladoForm" class="stack">
          <label>Discipulador <select id="discDiscipulador" required><option value="" selected disabled>Selecione</option>${opcoesUsuarios}</select></label>
          <label>Discípulo <select id="discDiscipulo" required><option value="" selected disabled>Selecione</option>${opcoesUsuarios}</select></label>
          <label>Data e hora <input type="datetime-local" id="discData" required /></label>
          <label>Observações <textarea id="discObservacoes" rows="2"></textarea></label>
          <label class="checkbox-row"><input type="checkbox" id="discConcluido" /><span>Encontro já concluído</span></label>
          <button type="submit" class="btn-primary">Agendar discipulado</button>
        </form>
      </div>

      <p id="admFeedback" class="feedback"></p>

      <div class="list-card">
        <h3>Conteúdos das seções (${secoesAtuais.length})</h3>
        ${
          secoesAtuais.length
            ? secoesAtuais.map((c) => `
                <div class="list-card">
                  <strong>[${escapeHtml(sectionFormConfig[c.secao]?.title || c.secao)}] ${escapeHtml(c.titulo)}</strong>
                  <p>${escapeHtml(c.referencia || "")}</p>
                  <p>${escapeHtml(c.descricao || "")}</p>
                  <button class="icon-btn" data-del-secao="${escapeHtml(c.id)}">Excluir</button>
                </div>`).join("")
            : `<p class="hint">Nenhum conteúdo cadastrado nessas seções.</p>`
        }
      </div>

      <div class="list-card">
        <h3>Conteúdos Publicados (${conteudosAtuais.length})</h3>
        ${
          conteudosAtuais.length
            ? conteudosAtuais
                .map(
                  (c) => `
                <div class="list-card">
                    <strong>[${escapeHtml(c.tipo)}] ${escapeHtml(c.titulo)}</strong>
                    <p>${escapeHtml(c.descricao || "")}</p>
                    <button class="icon-btn" data-del-conteudo="${escapeHtml(c.id)}">Excluir</button>
                </div>`
                )
                .join("")
            : `<p class="hint">Nenhum conteúdo publicado.</p>`
        }
      </div>

      <div class="list-card">
        <h3>Itens na Agenda (${agendaAtual.length})</h3>
        ${
          agendaAtual.length
            ? agendaAtual
                .map(
                  (a) => `
                <div class="list-card">
                    <strong>[${escapeHtml(a.categoria)}] ${escapeHtml(a.titulo)}</strong>
                    <p>${escapeHtml(a.dia_semana)}, ${escapeHtml(new Date(a.data_evento).toLocaleString("pt-BR"))}</p>
                    ${renderParticipants(a.participantes)}
                    <button class="icon-btn" data-del-agenda="${escapeHtml(a.id)}">Excluir</button>
                </div>`
                )
                .join("")
            : `<p class="hint">Nenhum item na agenda.</p>`
        }
      </div>

      <div class="list-card">
        <h3>Discipulados agendados (${discipuladosAtuais.length})</h3>
        ${
            discipuladosAtuais.length
              ? discipuladosAtuais.map((d) => `
                  <div class="list-card">
                    <strong>${escapeHtml(d.discipulador_nome)} → ${escapeHtml(d.discipulo_nome)}</strong>
                    <p>${escapeHtml(new Date(d.data_encontro).toLocaleString("pt-BR"))} • ${d.concluido ? "Concluído" : "Agendado"}</p>
                    <p>${escapeHtml(d.observacoes || "")}</p>
                  </div>`).join("")
              : `<p class="hint">Nenhum discipulado cadastrado.</p>`
        }
      </div>
    `;

    const secaoTipo = document.getElementById("secaoTipo");
    const atualizarCamposSecao = () => {
      const config = sectionFormConfig[secaoTipo.value];
      document.getElementById("secaoTituloLabel").textContent = config.title;
      document.getElementById("secaoDescricaoLabel").textContent = config.description;
      document.getElementById("secaoReferenciaLabel").textContent = config.reference;
      document.getElementById("secaoDetalhesLabel").textContent = config.details;
      document.getElementById("secaoDataLabel").classList.toggle("hidden", !config.date);
      document.getElementById("secaoUrlLabel").classList.toggle("hidden", !config.url);
    };
    secaoTipo.addEventListener("change", atualizarCamposSecao);
    atualizarCamposSecao();

    const participantesContainer = document.getElementById("agParticipantes");
    document.getElementById("agAddParticipante").addEventListener("click", () => {
      const linha = document.createElement("div");
      linha.className = "list-card agenda-participante";
      linha.innerHTML = `
        <label>Função / instrumento <input class="agFuncao" type="text" maxlength="80" required placeholder="Ex.: Baterista, Baixista, Vocal" /></label>
        <label>Nome <input class="agNome" type="text" maxlength="120" required /></label>
        <label>Tonalidade vocal
            <select class="agVocal">
              <option value="">Não se aplica</option>
              <option value="soprano">Soprano</option>
              <option value="contralto">Contralto</option>
              <option value="tenor">Tenor</option>
              <option value="baritono">Barítono</option>
              <option value="baixo">Baixo</option>
            </select>
        </label>
        <button type="button" class="icon-btn agRemoverParticipante">Remover</button>`;
      linha.querySelector(".agRemoverParticipante").addEventListener("click", () => linha.remove());
      participantesContainer.appendChild(linha);
    });

    const atualizarDiaSemana = () => {
      const valor = document.getElementById("agData").value;
      document.getElementById("agDiaSemana").textContent = valor
        ? new Date(valor).toLocaleDateString("pt-BR", { weekday: "long" })
        : "";
    };
    document.getElementById("agData").addEventListener("input", atualizarDiaSemana);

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
        renderView("painel_admin");
      } catch (err) {
        document.getElementById("admFeedback").textContent = err.message;
      }
    });

    document.getElementById("adminSecaoForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("/api/secoes", {
          method: "POST",
          body: JSON.stringify({
            secao: secaoTipo.value,
            titulo: document.getElementById("secaoTitulo").value,
            descricao: document.getElementById("secaoDescricao").value || null,
            referencia: document.getElementById("secaoReferencia").value || null,
            detalhes: document.getElementById("secaoDetalhes").value || null,
            data_referencia: document.getElementById("secaoData").value || null,
            url: document.getElementById("secaoUrl").value || null,
          }),
        });
        renderView("painel_admin");
      } catch (err) {
        document.getElementById("admFeedback").textContent = err.message;
      }
    });

    document.getElementById("adminAgendaForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const participantes = Array.from(
          participantesContainer.querySelectorAll(".agenda-participante")
        ).map((linha) => ({
          funcao: linha.querySelector(".agFuncao").value,
          nome: linha.querySelector(".agNome").value,
          tonalidade_vocal: linha.querySelector(".agVocal").value || null,
        }));
        await apiFetch("/api/agenda", {
          method: "POST",
          body: JSON.stringify({
            categoria: document.getElementById("agCategoria").value,
            titulo: document.getElementById("agTitulo").value,
            ministerio_departamento: document.getElementById("agMin").value || null,
            data_evento: document.getElementById("agData").value,
            descricao: document.getElementById("agDesc").value || null,
            participantes,
          }),
        });
        renderView("painel_admin");
      } catch (err) {
        document.getElementById("admFeedback").textContent = err.message;
      }
    });

    document.getElementById("adminDiscipuladoForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("/api/discipulados", {
          method: "POST",
          body: JSON.stringify({
            discipulador_id: Number(document.getElementById("discDiscipulador").value),
            discipulo_id: Number(document.getElementById("discDiscipulo").value),
            data_encontro: document.getElementById("discData").value,
            observacoes: document.getElementById("discObservacoes").value || null,
            concluido: document.getElementById("discConcluido").checked,
          }),
        });
        renderView("painel_admin");
      } catch (err) {
        document.getElementById("admFeedback").textContent = err.message;
      }
    });

    document.querySelectorAll("[data-del-secao]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiFetch(`/api/secoes/${btn.dataset.delSecao}`, { method: "DELETE" });
        renderView("painel_admin");
      });
    });

    document.querySelectorAll("[data-del-conteudo]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiFetch(`/api/conteudos/${btn.dataset.delConteudo}`, { method: "DELETE" });
        renderView("painel_admin");
      });
    });

    document.querySelectorAll("[data-del-agenda]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiFetch(`/api/agenda/${btn.dataset.delAgenda}`, { method: "DELETE" });
        renderView("painel_admin");
      });
    });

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
  const tituloView = escapeHtml(view.replaceAll("_", " ").toUpperCase());
  viewContainer.innerHTML = `
    <h2>${tituloView}</h2>
    ${
      conteudos.length
        ? conteudos
            .map(
              (c) => {
                const urlMidia = safeExternalUrl(c.url_midia);
                return `
        <div class="list-card">
          <h3>${escapeHtml(c.titulo)}</h3>
          <p>${escapeHtml(c.descricao || "")}</p>
          ${urlMidia ? `<p><a href="${urlMidia}" target="_blank" rel="noopener noreferrer">Acessar mídia / transmissão</a></p>` : ""}
        </div>`;
              }
            )
            .join("")
        : `<p class="hint">Nenhum conteúdo publicado nesta seção ainda.</p>`
    }
  `;
}

atualizarInterfaceSessao();
