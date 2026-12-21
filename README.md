# IEQ Cobilândia

Aplicação web mobile-first para a Igreja do Evangelho Quadrangular de Cobilândia. Reúne informações da igreja, conteúdos, agenda e escalas, discipulado, pedidos de oração e solicitações de visita.

## Funcionalidades

- Cadastro, login e atualização de perfil de membros e visitantes.
- Conteúdos da igreja, plano de leitura, ministérios, Bíblia e doações.
- Eventos, agenda e escalas de ministérios.
- Pedidos de oração, visitas pastorais e discipulado.
- Painéis separados para publicação de conteúdo e acompanhamento pastoral.

## Tecnologias

- Back-end: Python, FastAPI e SQLite.
- Front-end: HTML, CSS e JavaScript.

## Estrutura

```text
backend/
  app.py
  requirements.txt
  schema.sql
  test_security.py
frontend/
  index.html
  logo-app.jpg
  css/styles.css
  js/app.js
.env.example
.gitignore
README.md
```

O banco de dados é criado localmente na primeira inicialização. Nenhum banco com dados de usuários acompanha este repositório.

## Executar localmente

Requer Python 3.10 ou superior.

1. Na raiz do projeto, crie e ative um ambiente virtual:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   No Linux/macOS, ative com `source .venv/bin/activate`.

2. Instale as dependências:

   ```text
   pip install -r backend/requirements.txt
   ```

3. Crie seu arquivo local de configuração (opcional para desenvolvimento):

   ```powershell
   Copy-Item .env.example .env
   ```

   Sem uma chave definida, em desenvolvimento a API gera uma chave JWT local em `backend/.jwt_secret`. As contas pastorais ficam desativadas até que senhas próprias sejam configuradas. Para habilitá-las, defina `JWT_SECRET` (64 bytes aleatórios ou mais) e duas senhas diferentes de 16 a 72 bytes em `.env`. Nunca publique esse arquivo.

   Para uma conta administrativa de teste local, defina `TEST_ADMIN_USERNAME` e `TEST_ADMIN_PASSWORD` (16 a 72 bytes). Essa conta só pode ser criada em desenvolvimento.

4. Inicie o back-end na raiz do projeto:

   ```text
   uvicorn backend.app:app --reload
   ```

   A API fica em `http://127.0.0.1:8000`; a documentação interativa, em `http://127.0.0.1:8000/docs`.

5. Em outro terminal, sirva o front-end:

   ```powershell
   Set-Location frontend
   python -m http.server 5500
   ```

   Acesse `http://127.0.0.1:5500`.

## Testes

Na raiz do projeto, com as dependências instaladas:

```text
python -m unittest backend.test_security
```

## Publicação e segurança

- Não publique `.env`, `backend/.jwt_secret`, bancos SQLite (`*.db`) ou ambientes virtuais. Eles podem conter credenciais, dados pessoais ou dados locais de teste.
- `.env.example` contém apenas nomes de configurações e valores vazios; preencha segredos somente no `.env` local ou em um gerenciador de segredos.
- Para produção, configure `APP_ENV=production`, `JWT_SECRET` e as duas senhas pastorais fortes como variáveis de ambiente. Use HTTPS e restrinja CORS aos domínios autorizados.
- Publicar o código no GitHub não configura nem protege automaticamente uma implantação pública da aplicação.
