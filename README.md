App — Igreja do Evangelho Quadrangular de Cobilândia (IEQ Cobilândia)

Aplicação web mobile-first desenvolvida para a Igreja do Evangelho Quadrangular de Cobilândia, reunindo comunicação, agenda, escalas de ministérios, discipulado, conteúdos de áudio/vídeo, transmissões ao vivo e acolhimento de visitantes.

Tecnologias Utilizadas

Banco de Dados: SQLite (sqlite3 nativo do Python, armazenado em backend/quadrangular_cobilandia.db)

Back-end: Python + FastAPI (PyJWT, bcrypt, pydantic)

Front-end: HTML5, CSS3 e JavaScript puro (Vanilla JS)

Funcionalidades Principais

Autenticação e Cadastro com Fluxo de Visitante:

Cadastro padrão para membros.

Opção "Sou visitante na igreja": ao marcar, exibe um miniformulário condicional com Nome completo, Telefone, Endereço e Pedido de oração (opcional). Caso não seja visitante, o formulário não é exibido.

Meu Perfil: Visualização e atualização dos dados cadastrais na igreja.

Grade de Acesso Rápido:

Igreja, Plano de Leitura, Ministérios, Bíblia, Eventos, Doação, Evento ao Vivo, Mensagens, Devocionais, Mural de Orações, Notícias, Publicações, Agenda & Escalas, Discipulado e Meu Perfil.

Atalhos externos para Instagram, Facebook, Grupo Telegram e Spotify.

Agenda & Escalas: Calendário de cultos, eventos e escalas em ministérios/departamentos.

Discipulado: Visualização de encontros agendados e concluídos.

Mural de Orações e Visitas: Envio de pedidos de oração e solicitações de visita pastoral.

Níveis de Acesso (Permissões)

O sistema utiliza três papéis (role) na tabela usuarios:

usuario (Padrão — Membro / Visitante): Acesso às telas informativas, agenda/escalas, conteúdos, envio de pedidos de oração/visitas, discipulado e edição do próprio perfil.

pastor (Pastor / Pastora): Acesso especial à Área Pastoral para visualizar os pedidos de oração, solicitações de visita e acompanhamentos de discipulado.

admin (Publicador): Acesso ao Painel Admin para publicar conteúdos, eventos, escalas, devocionais, notícias, recados e links de Evento ao Vivo.

Nota: Líderes de ministérios utilizam o perfil padrão (usuario), sem painel administrativo próprio.

Estrutura de Pastas

quadrangular-cobilandia-app/
├── backend/
│   ├── app.py                        # API REST em FastAPI, autenticação JWT e regras de acesso
│   ├── requirements.txt              # Dependências Python
│   ├── schema.sql                    # Script SQLite executado automaticamente ao iniciar a API
│   └── quadrangular_cobilandia.db    # Banco SQLite gerado automaticamente (ignorar no Git)
├── frontend/
│   ├── index.html                    # Estrutura das telas e grade mobile-first
│   ├── css/
│   │   └── styles.css                # Estilização responsiva
│   └── js/
│       └── app.js                    # Lógica de navegação, sessão e chamadas à API
├── .gitignore
└── README.md


Como Executar Localmente

1. Back-end e Banco de Dados (Python / FastAPI + SQLite)

Não é necessário instalar servidor de banco de dados separado: o arquivo SQLite (backend/quadrangular_cobilandia.db) e todas as tabelas de backend/schema.sql são criados automaticamente na primeira execução da API.

Na raiz do projeto, crie e ative um ambiente virtual:

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate


Instale as dependências:

pip install -r backend/requirements.txt


(Opcional) Crie um arquivo .env na raiz do projeto caso queira personalizar o caminho do banco ou a chave JWT:

SQLITE_PATH=backend/quadrangular_cobilandia.db
JWT_SECRET=sua-chave-secreta-segura


Inicie o servidor:

uvicorn backend.app:app --reload


A API estará disponível em http://127.0.0.1:8000 (documentação interativa em http://127.0.0.1:8000/docs).

2. Front-end (HTML / CSS / JS)

Sirva a pasta frontend/ usando o Live Server (VS Code) ou o servidor embutido do Python:

cd frontend
python -m http.server 5500


Acesse http://127.0.0.1:5500 no navegador.

Dica para testar no celular na mesma rede Wi-Fi: altere API_BASE em frontend/js/app.js de http://127.0.0.1:8000 para o IP local da máquina (ex.: http://192.168.1.10:8000).

Configurando Contas de Pastor, Pastora e Admin

Por segurança, todo novo cadastro pelo app recebe role = 'usuario'. Para conceder acesso especial após o cadastro, execute via terminal (ou pela extensão SQLite Viewer no VS Code):

sqlite3 backend/quadrangular_cobilandia.db "UPDATE usuarios SET role = 'pastor' WHERE email IN ('pastor@ieqcobilandia.com', 'pastora@ieqcobilandia.com');"

sqlite3 backend/quadrangular_cobilandia.db "UPDATE usuarios SET role = 'admin' WHERE email = 'admin@ieqcobilandia.com';"


(Após rodar o comando, o usuário deve sair e entrar novamente no app para atualizar o token de acesso.)

Guia Rápido de Manutenção para a Equipe

Alterar visual, cores ou layout: editar frontend/index.html e frontend/css/styles.css.

Alterar comportamento de telas ou links de redes sociais: editar frontend/js/app.js.

Adicionar novas rotas ou regras de negócio: editar backend/app.py e, se houver alteração de colunas/tabelas, registrar também em backend/schema.sql.

Controle de versão (Git): adicione *.db e .venv/ ao .gitignore para não subir bancos de teste locais ao repositório e trabalhem em branches por tarefa (feature/... ou fix/...).