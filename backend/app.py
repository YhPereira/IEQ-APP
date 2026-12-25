import logging
import os
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, AsyncGenerator, Generator, Literal, Mapping, Optional
from urllib.parse import urlsplit

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
SQLITE_PATH = os.getenv("SQLITE_PATH", str(BASE_DIR / "quadrangular_cobilandia.db"))
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://") :]
CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_SECRET_FILE = BASE_DIR / ".jwt_secret"
JWT_ALGORITHM = "HS256"
LOGGER = logging.getLogger(__name__)
LEGACY_PASTOR_USERNAMES = ("pastor.cobilandia", "pastora.cobilandia")

PASTOR_NOME = os.getenv("PASTOR_NOME", "Pastor IEQ Cobilândia")
PASTOR_USERNAME = os.getenv("PASTOR_USERNAME", "pastor.cobilandia")
PASTOR_SENHA = os.getenv("PASTOR_SENHA", "")

PASTORA_NOME = os.getenv("PASTORA_NOME", "Pastora IEQ Cobilândia")
PASTORA_USERNAME = os.getenv("PASTORA_USERNAME", "pastora.cobilandia")
PASTORA_SENHA = os.getenv("PASTORA_SENHA", "")

TEST_ADMIN_USERNAME = os.getenv("TEST_ADMIN_USERNAME", "").strip()
TEST_ADMIN_PASSWORD = os.getenv("TEST_ADMIN_PASSWORD", "")

security = HTTPBearer()


class PostgresConnection:
    def __init__(self, connection: Any):
        self.connection = connection

    def execute(self, query: str, parameters: tuple = ()):
        return self.connection.execute(query.replace("?", "%s"), parameters)

    def executemany(self, query: str, parameters: list[tuple]):
        return self.connection.executemany(query.replace("?", "%s"), parameters)

    def commit(self) -> None:
        self.connection.commit()


@contextmanager
def get_conn() -> Generator[Any, None, None]:
    if DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            yield PostgresConnection(conn)
        return

    conn = sqlite3.connect(SQLITE_PATH)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    schema_file = BASE_DIR / (
        "schema_postgres.sql" if DATABASE_URL else "schema.sql"
    )
    if schema_file.exists():
        with get_conn() as conn:
            for statement in schema_file.read_text(encoding="utf-8").split(";"):
                if statement.strip():
                    conn.execute(statement)
            conn.commit()


def insert_and_get_id(conn: Any, query: str, parameters: tuple) -> int:
    if DATABASE_URL:
        row = conn.execute(
            f"{query.rstrip().rstrip(';')} RETURNING id",
            parameters,
        ).fetchone()
        return row["id"]
    return conn.execute(query, parameters).lastrowid


def gerar_hash_senha(senha: str) -> str:
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_senha(senha: str, senha_hash: str) -> bool:
    return bcrypt.checkpw(senha.encode("utf-8"), senha_hash.encode("utf-8"))


def normalizar_username(username: str) -> str:
    limpo = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", limpo):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de usuário deve ter de 3 a 30 caracteres (letras minúsculas, números, '.', '_' ou '-').",
        )
    return limpo


def validar_chave_jwt(chave: str) -> None:
    if len(chave.encode("utf-8")) < 64:
        raise RuntimeError("Configure JWT_SECRET com pelo menos 64 bytes aleatórios.")


def configurar_chave_jwt() -> None:
    global JWT_SECRET

    chave = os.getenv("JWT_SECRET", "").strip() or JWT_SECRET
    ambiente = os.getenv("APP_ENV", "development").strip().lower()
    if not chave:
        if ambiente in ("prod", "production"):
            raise RuntimeError("Configure JWT_SECRET no ambiente de produção.")
        if JWT_SECRET_FILE.exists():
            chave = JWT_SECRET_FILE.read_text(encoding="utf-8").strip()
        else:
            chave = secrets.token_urlsafe(48)
            try:
                with JWT_SECRET_FILE.open("x", encoding="utf-8") as arquivo:
                    arquivo.write(chave)
            except FileExistsError:
                chave = JWT_SECRET_FILE.read_text(encoding="utf-8").strip()

    validar_chave_jwt(chave)
    JWT_SECRET = chave


def validar_configuracao_seguranca() -> None:
    validar_chave_jwt(JWT_SECRET)

    senhas = (PASTOR_SENHA, PASTORA_SENHA)
    if any(
        not senha.strip() or not 16 <= len(senha.encode("utf-8")) <= 72
        for senha in senhas
    ):
        raise RuntimeError(
            "Configure PASTOR_SENHA e PASTORA_SENHA com 16 a 72 bytes cada."
        )
    if PASTOR_SENHA == PASTORA_SENHA:
        raise RuntimeError("Use senhas diferentes para as contas pastorais.")

    usernames = {
        normalizar_username(PASTOR_USERNAME),
        normalizar_username(PASTORA_USERNAME),
    }
    if len(usernames) != 2:
        raise RuntimeError("PASTOR_USERNAME e PASTORA_USERNAME devem ser diferentes.")


def criar_lideranca_inicial():
    contas = [
        (PASTOR_NOME, PASTOR_USERNAME, PASTOR_SENHA),
        (PASTORA_NOME, PASTORA_USERNAME, PASTORA_SENHA),
    ]
    with get_conn() as conn:
        for nome, user, senha in contas:
            user_limpo = normalizar_username(user)
            existe = conn.execute(
                "SELECT id, role FROM usuarios WHERE username = ?",
                (user_limpo,),
            ).fetchone()
            senha_hash = gerar_hash_senha(senha)
            if existe:
                if existe["role"] != "pastor":
                    raise RuntimeError(
                        f"A conta inicial '{user_limpo}' já existe com outro perfil."
                    )
                conn.execute(
                    """
                    UPDATE usuarios
                    SET nome_completo = ?, senha_hash = ?
                    WHERE id = ?
                    """,
                    (nome.strip(), senha_hash, existe["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO usuarios (
                        nome_completo, username, senha_hash, is_visitante, role
                    )
                    VALUES (?, ?, ?, 0, 'pastor')
                    """,
                    (nome.strip(), user_limpo, senha_hash),
                )

        usernames_configurados = {
            normalizar_username(PASTOR_USERNAME),
            normalizar_username(PASTORA_USERNAME),
        }
        for username_legado in LEGACY_PASTOR_USERNAMES:
            if username_legado in usernames_configurados:
                continue
            conta_legada = conn.execute(
                "SELECT id, role FROM usuarios WHERE username = ?",
                (username_legado,),
            ).fetchone()
            if conta_legada and conta_legada["role"] == "pastor":
                conn.execute(
                    """
                    UPDATE usuarios
                    SET senha_hash = ?, role = 'usuario'
                    WHERE id = ?
                    """,
                    (
                        gerar_hash_senha(secrets.token_urlsafe(48)),
                        conta_legada["id"],
                    ),
                )
                LOGGER.warning(
                    "Conta pastoral inicial legada '%s' foi bloqueada; "
                    "configure esse usuário novamente para restaurar o acesso.",
                    username_legado,
                )
        conn.commit()


def bloquear_contas_pastorais_sem_configuracao() -> None:
    with get_conn() as conn:
        contas = conn.execute(
            "SELECT id, username FROM usuarios WHERE role = 'pastor'"
        ).fetchall()
        for conta in contas:
            conn.execute(
                "UPDATE usuarios SET senha_hash = ? WHERE id = ?",
                (gerar_hash_senha(secrets.token_urlsafe(48)), conta["id"]),
            )
        if contas:
            LOGGER.warning(
                "Senhas pastorais foram invalidadas até PASTOR_SENHA e "
                "PASTORA_SENHA serem configuradas."
            )


def validar_configuracao_admin_teste() -> bool:
    configurado = bool(TEST_ADMIN_USERNAME or TEST_ADMIN_PASSWORD)
    if not configurado:
        return False

    ambiente = os.getenv("APP_ENV", "development").strip().lower()
    if ambiente in ("prod", "production"):
        raise RuntimeError("A conta de teste só pode ser configurada em desenvolvimento.")
    if not TEST_ADMIN_USERNAME or not TEST_ADMIN_PASSWORD:
        raise RuntimeError(
            "Configure TEST_ADMIN_USERNAME e TEST_ADMIN_PASSWORD juntos."
        )
    normalizar_username(TEST_ADMIN_USERNAME)
    tamanho_senha = len(TEST_ADMIN_PASSWORD.encode("utf-8"))
    if not 16 <= tamanho_senha <= 72:
        raise RuntimeError(
            "TEST_ADMIN_PASSWORD deve ter entre 16 e 72 bytes."
        )
    return True


def validar_configuracao_producao() -> None:
    ambiente = os.getenv("APP_ENV", "development").strip().lower()
    if ambiente not in ("prod", "production"):
        return

    if not DATABASE_URL:
        raise RuntimeError("Configure DATABASE_URL com o PostgreSQL de produção.")
    if not CORS_ORIGINS or "*" in CORS_ORIGINS:
        raise RuntimeError(
            "Configure CORS_ORIGINS com o domínio publicado do frontend."
        )
    for origin in CORS_ORIGINS:
        parsed = urlsplit(origin)
        if parsed.scheme != "https" or not parsed.netloc or parsed.path:
            raise RuntimeError(
                "CORS_ORIGINS deve conter apenas origens HTTPS, sem caminhos."
            )


def criar_admin_teste() -> None:
    username = normalizar_username(TEST_ADMIN_USERNAME)
    with get_conn() as conn:
        existente = conn.execute(
            "SELECT id, role FROM usuarios WHERE username = ?",
            (username,),
        ).fetchone()
        senha_hash = gerar_hash_senha(TEST_ADMIN_PASSWORD)
        if existente:
            if existente["role"] != "admin":
                raise RuntimeError(
                    f"A conta de teste '{username}' já existe com outro perfil."
                )
            conn.execute(
                """
                UPDATE usuarios
                SET nome_completo = ?, senha_hash = ?
                WHERE id = ?
                """,
                ("Administrador de Teste", senha_hash, existente["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO usuarios (
                    nome_completo, username, senha_hash, is_visitante, role
                )
                VALUES (?, ?, ?, 0, 'admin')
                """,
                ("Administrador de Teste", username, senha_hash),
            )
        conn.commit()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    configurar_chave_jwt()
    validar_configuracao_producao()
    tem_senha_pastor = bool(PASTOR_SENHA.strip())
    tem_senha_pastora = bool(PASTORA_SENHA.strip())
    ambiente = os.getenv("APP_ENV", "development").strip().lower()
    if tem_senha_pastor != tem_senha_pastora:
        raise RuntimeError("Configure as senhas de pastor e pastora juntas.")
    if ambiente in ("prod", "production") and not tem_senha_pastor:
        raise RuntimeError(
            "Configure PASTOR_SENHA e PASTORA_SENHA no ambiente de produção."
        )
    if tem_senha_pastor:
        validar_configuracao_seguranca()
    tem_admin_teste = validar_configuracao_admin_teste()

    init_db()
    if tem_senha_pastor:
        criar_lideranca_inicial()
    else:
        bloquear_contas_pastorais_sem_configuracao()
    if tem_admin_teste:
        criar_admin_teste()
    yield


def criar_token(usuario: dict) -> str:
    payload = {
        "sub": str(usuario["id"]),
        "username": usuario["username"],
        "role": usuario["role"],
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def serializar_usuario(row: Mapping[str, Any]) -> dict:
    return {
        "id": row["id"],
        "nome_completo": row["nome_completo"],
        "username": row["username"],
        "email": row["email"],
        "telefone": row["telefone"],
        "endereco": row["endereco"],
        "is_visitante": bool(row["is_visitante"]),
        "role": row["role"],
    }


def obter_usuario_atual(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload["sub"])
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
        )

    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, nome_completo, username, email, telefone, endereco, is_visitante, role
            FROM usuarios
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Usuário não encontrado.")
        return serializar_usuario(row)


def exigir_role(usuario: dict, permitidos: tuple[str, ...]):
    if usuario["role"] not in permitidos:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito para este perfil.",
        )


TipoConteudo = Literal[
    "recado",
    "noticia",
    "publicacao",
    "devocional",
    "audio_video",
    "evento_ao_vivo",
]
TipoSecao = Literal["igreja", "plano_leitura", "ministerios", "biblia", "doacao"]
CategoriaAgenda = Literal["culto", "evento", "escala"]
TipoPedido = Literal["oracao", "visita"]
TipoVocal = Literal["soprano", "contralto", "tenor", "baritono", "baixo"]


class CadastroRequest(BaseModel):
    nome_completo: str
    username: str
    email: Optional[str] = None
    senha: str
    telefone: Optional[str] = None
    endereco: Optional[str] = None
    is_visitante: bool = False
    pedido_oracao: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    senha: str


class PerfilUpdateRequest(BaseModel):
    nome_completo: str
    email: Optional[str] = None
    telefone: Optional[str] = None
    endereco: Optional[str] = None


class PedidoCreateRequest(BaseModel):
    tipo: TipoPedido
    nome_visitante: Optional[str] = None
    telefone_visitante: Optional[str] = None
    endereco_visitante: Optional[str] = None
    mensagem: str


class ConteudoCreateRequest(BaseModel):
    tipo: TipoConteudo
    titulo: str
    descricao: Optional[str] = None
    url_midia: Optional[str] = None
    ativo: bool = True


class ConteudoSecaoCreateRequest(BaseModel):
    secao: TipoSecao
    titulo: str = Field(min_length=1, max_length=160)
    descricao: Optional[str] = Field(default=None, max_length=5000)
    referencia: Optional[str] = Field(default=None, max_length=300)
    detalhes: Optional[str] = Field(default=None, max_length=3000)
    data_referencia: Optional[date] = None
    url: Optional[str] = Field(default=None, max_length=2048)


class AgendaParticipanteRequest(BaseModel):
    funcao: str = Field(min_length=1, max_length=80)
    nome: str = Field(min_length=1, max_length=120)
    tonalidade_vocal: Optional[TipoVocal] = None


class AgendaCreateRequest(BaseModel):
    titulo: str
    categoria: CategoriaAgenda
    ministerio_departamento: Optional[str] = None
    descricao: Optional[str] = None
    data_evento: datetime
    participantes: list[AgendaParticipanteRequest] = Field(default_factory=list)


class DiscipuladoCreateRequest(BaseModel):
    discipulador_id: int
    discipulo_id: int
    data_encontro: datetime
    observacoes: Optional[str] = None
    concluido: bool = False


app = FastAPI(
    title="API Igreja do Evangelho Quadrangular - Cobilândia",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def healthcheck():
    return {
        "status": "ok",
        "banco": "postgresql" if DATABASE_URL else "sqlite",
        "igreja": "Evangelho Quadrangular de Cobilândia",
    }


@app.post("/api/cadastro", status_code=status.HTTP_201_CREATED)
def cadastrar_usuario(payload: CadastroRequest):
    if payload.is_visitante:
        if (
            not payload.nome_completo.strip()
            or not (payload.telefone and payload.telefone.strip())
            or not (payload.endereco and payload.endereco.strip())
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Para visitante, preencha Nome completo, Telefone e Endereço.",
            )

    username_limpo = normalizar_username(payload.username)
    nome_limpo = payload.nome_completo.strip()
    email_limpo = payload.email.strip().lower() if payload.email and payload.email.strip() else None
    tel_limpo = payload.telefone.strip() if payload.telefone else None
    end_limpo = payload.endereco.strip() if payload.endereco else None
    senha_hash = gerar_hash_senha(payload.senha)

    with get_conn() as conn:
        existe = conn.execute(
            "SELECT id FROM usuarios WHERE username = ?",
            (username_limpo,),
        ).fetchone()
        if existe:
            raise HTTPException(status_code=409, detail="Nome de usuário já está em uso.")

        usuario_id = insert_and_get_id(
            conn,
            """
            INSERT INTO usuarios (
                nome_completo, username, email, senha_hash, telefone, endereco, is_visitante, role
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'usuario')
            """,
            (
                nome_limpo,
                username_limpo,
                email_limpo,
                senha_hash,
                tel_limpo,
                end_limpo,
                1 if payload.is_visitante else 0,
            ),
        )

        if payload.is_visitante and payload.pedido_oracao and payload.pedido_oracao.strip():
            conn.execute(
                """
                INSERT INTO pedidos_oracao_visitas (
                    usuario_id, tipo, nome_visitante, telefone_visitante, endereco_visitante, mensagem
                )
                VALUES (?, 'oracao', ?, ?, ?, ?)
                """,
                (
                    usuario_id,
                    nome_limpo,
                    tel_limpo,
                    end_limpo,
                    payload.pedido_oracao.strip(),
                ),
            )

        row = conn.execute(
            """
            SELECT id, nome_completo, username, email, telefone, endereco, is_visitante, role
            FROM usuarios
            WHERE id = ?
            """,
            (usuario_id,),
        ).fetchone()
        conn.commit()

        usuario = serializar_usuario(row)
        token = criar_token(usuario)
        return {"token": token, "usuario": usuario}


@app.post("/api/login")
def login(payload: LoginRequest):
    user_limpo = payload.username.strip().lower()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, nome_completo, username, email, senha_hash, telefone, endereco, is_visitante, role
            FROM usuarios
            WHERE username = ?
            """,
            (user_limpo,),
        ).fetchone()
        if not row or not verificar_senha(payload.senha, row["senha_hash"]):
            raise HTTPException(status_code=401, detail="Nome de usuário ou senha inválidos.")

        usuario = serializar_usuario(row)
        token = criar_token(usuario)
        return {"token": token, "usuario": usuario}


@app.get("/api/me")
def meu_perfil(usuario: dict = Depends(obter_usuario_atual)):
    return usuario


@app.put("/api/me")
def atualizar_perfil(
    payload: PerfilUpdateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    email_limpo = payload.email.strip().lower() if payload.email and payload.email.strip() else None
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE usuarios
            SET nome_completo = ?, email = ?, telefone = ?, endereco = ?
            WHERE id = ?
            """,
            (
                payload.nome_completo.strip(),
                email_limpo,
                payload.telefone.strip() if payload.telefone else None,
                payload.endereco.strip() if payload.endereco else None,
                usuario["id"],
            ),
        )
        row = conn.execute(
            """
            SELECT id, nome_completo, username, email, telefone, endereco, is_visitante, role
            FROM usuarios
            WHERE id = ?
            """,
            (usuario["id"],),
        ).fetchone()
        conn.commit()
        return serializar_usuario(row)


@app.post("/api/pedidos", status_code=status.HTTP_201_CREATED)
def criar_pedido(
    payload: PedidoCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    if not payload.mensagem.strip():
        raise HTTPException(status_code=400, detail="A mensagem é obrigatória.")

    with get_conn() as conn:
        pedido_id = insert_and_get_id(
            conn,
            """
            INSERT INTO pedidos_oracao_visitas (
                usuario_id, tipo, nome_visitante, telefone_visitante, endereco_visitante, mensagem
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                usuario["id"],
                payload.tipo,
                payload.nome_visitante or usuario["nome_completo"],
                payload.telefone_visitante or usuario["telefone"],
                payload.endereco_visitante or usuario["endereco"],
                payload.mensagem.strip(),
            ),
        )
        pedido = conn.execute(
            "SELECT * FROM pedidos_oracao_visitas WHERE id = ?",
            (pedido_id,),
        ).fetchone()
        conn.commit()
        return dict(pedido)


@app.get("/api/pedidos")
def listar_pedidos(usuario: dict = Depends(obter_usuario_atual)):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM pedidos_oracao_visitas ORDER BY criado_em DESC"
        ).fetchall()
        return [dict(r) for r in rows]


@app.get("/api/conteudos")
def listar_conteudos(tipo: Optional[TipoConteudo] = None):
    with get_conn() as conn:
        if tipo:
            rows = conn.execute(
                """
                SELECT * FROM conteudos_mural
                WHERE ativo = 1 AND tipo = ?
                ORDER BY criado_em DESC
                """,
                (tipo,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM conteudos_mural
                WHERE ativo = 1
                ORDER BY criado_em DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/conteudos", status_code=status.HTTP_201_CREATED)
def criar_conteudo(
    payload: ConteudoCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        conteudo_id = insert_and_get_id(
            conn,
            """
            INSERT INTO conteudos_mural (tipo, titulo, descricao, url_midia, ativo, criado_por)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.tipo,
                payload.titulo.strip(),
                payload.descricao,
                payload.url_midia,
                1 if payload.ativo else 0,
                usuario["id"],
            ),
        )
        item = conn.execute(
            "SELECT * FROM conteudos_mural WHERE id = ?",
            (conteudo_id,),
        ).fetchone()
        conn.commit()
        return dict(item)


@app.delete("/api/conteudos/{conteudo_id}")
def remover_conteudo(
    conteudo_id: int,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM conteudos_mural WHERE id = ?", (conteudo_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Conteúdo não encontrado.")
        conn.commit()
        return {"ok": True}


@app.get("/api/secoes")
def listar_conteudos_secoes(secao: Optional[TipoSecao] = None):
    with get_conn() as conn:
        if secao:
            rows = conn.execute(
                """
                SELECT * FROM conteudos_secoes
                WHERE secao = ?
                ORDER BY data_referencia DESC, criado_em DESC
                """,
                (secao,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM conteudos_secoes
                ORDER BY secao ASC, data_referencia DESC, criado_em DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]


def validar_url_publica(url: Optional[str]) -> Optional[str]:
    link = url.strip() if url else ""
    if not link:
        return None
    parsed = urlsplit(link)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O link deve usar HTTP ou HTTPS e não pode conter credenciais.",
        )
    return link


@app.post("/api/secoes", status_code=status.HTTP_201_CREATED)
def criar_conteudo_secao(
    payload: ConteudoSecaoCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    titulo = payload.titulo.strip()
    if not titulo:
        raise HTTPException(status_code=400, detail="O título é obrigatório.")
    url = validar_url_publica(payload.url)
    with get_conn() as conn:
        conteudo_id = insert_and_get_id(
            conn,
            """
            INSERT INTO conteudos_secoes (
                secao, titulo, descricao, referencia, detalhes,
                data_referencia, url, criado_por
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.secao,
                titulo,
                payload.descricao.strip() if payload.descricao else None,
                payload.referencia.strip() if payload.referencia else None,
                payload.detalhes.strip() if payload.detalhes else None,
                payload.data_referencia.isoformat() if payload.data_referencia else None,
                url,
                usuario["id"],
            ),
        )
        item = conn.execute(
            "SELECT * FROM conteudos_secoes WHERE id = ?",
            (conteudo_id,),
        ).fetchone()
        conn.commit()
        return dict(item)


@app.delete("/api/secoes/{conteudo_id}")
def remover_conteudo_secao(
    conteudo_id: int,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM conteudos_secoes WHERE id = ?",
            (conteudo_id,),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Conteúdo da seção não encontrado.")
        conn.commit()
        return {"ok": True}


def listar_agenda_serializada(
    conn: Any,
    categoria: Optional[CategoriaAgenda] = None,
    agenda_id: Optional[int] = None,
) -> list[dict]:
    if agenda_id is not None:
        filtro = "WHERE a.id = ?"
        parametros = (agenda_id,)
    elif categoria is not None:
        filtro = "WHERE a.categoria = ?"
        parametros = (categoria,)
    else:
        filtro = ""
        parametros = ()

    rows = conn.execute(
        f"""
        SELECT
            a.*,
            p.id AS participante_id,
            p.funcao AS participante_funcao,
            p.nome AS participante_nome,
            p.tonalidade_vocal AS participante_tonalidade
        FROM agenda_escalas a
        LEFT JOIN agenda_participantes p ON p.agenda_id = a.id
        {filtro}
        ORDER BY a.data_evento ASC, p.id ASC
        """,
        parametros,
    ).fetchall()

    dias_semana = (
        "segunda-feira",
        "terça-feira",
        "quarta-feira",
        "quinta-feira",
        "sexta-feira",
        "sábado",
        "domingo",
    )
    itens: dict[int, dict] = {}
    for row in rows:
        agenda_item = itens.get(row["id"])
        if agenda_item is None:
            data_evento = datetime.fromisoformat(row["data_evento"])
            agenda_item = {
                key: row[key]
                for key in (
                    "id",
                    "titulo",
                    "categoria",
                    "ministerio_departamento",
                    "descricao",
                    "data_evento",
                    "criado_por",
                )
            }
            agenda_item["dia_semana"] = dias_semana[data_evento.weekday()]
            agenda_item["participantes"] = []
            itens[row["id"]] = agenda_item
        if row["participante_id"] is not None:
            agenda_item["participantes"].append(
                {
                    "id": row["participante_id"],
                    "funcao": row["participante_funcao"],
                    "nome": row["participante_nome"],
                    "tonalidade_vocal": row["participante_tonalidade"],
                }
            )
    return list(itens.values())


@app.get("/api/agenda")
def listar_agenda(categoria: Optional[CategoriaAgenda] = None):
    with get_conn() as conn:
        return listar_agenda_serializada(conn, categoria=categoria)


@app.post("/api/agenda", status_code=status.HTTP_201_CREATED)
def criar_agenda(
    payload: AgendaCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    if not payload.titulo.strip():
        raise HTTPException(status_code=400, detail="O título é obrigatório.")
    if len(payload.participantes) > 40:
        raise HTTPException(
            status_code=400,
            detail="Cada item de agenda pode ter no máximo 40 participantes.",
        )
    participantes = []
    for participante in payload.participantes:
        funcao = participante.funcao.strip()
        nome = participante.nome.strip()
        if not funcao or not nome:
            raise HTTPException(
                status_code=400,
                detail="Informe a função e o nome de cada participante.",
            )
        if funcao.casefold() in ("vocal", "vocalista", "vocais") and not participante.tonalidade_vocal:
            raise HTTPException(
                status_code=400,
                detail="Informe a tonalidade vocal de cada participante do vocal.",
            )
        participantes.append(
            (funcao, nome, participante.tonalidade_vocal)
        )

    with get_conn() as conn:
        agenda_id = insert_and_get_id(
            conn,
            """
            INSERT INTO agenda_escalas (
                titulo, categoria, ministerio_departamento, descricao, data_evento, criado_por
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.titulo.strip(),
                payload.categoria,
                payload.ministerio_departamento,
                payload.descricao,
                payload.data_evento.isoformat(),
                usuario["id"],
            ),
        )
        conn.executemany(
            """
            INSERT INTO agenda_participantes (
                agenda_id, funcao, nome, tonalidade_vocal
            )
            VALUES (?, ?, ?, ?)
            """,
            [(agenda_id, funcao, nome, vocal) for funcao, nome, vocal in participantes],
        )
        item = listar_agenda_serializada(conn, agenda_id=agenda_id)[0]
        conn.commit()
        return item


@app.delete("/api/agenda/{agenda_id}")
def remover_agenda(
    agenda_id: int,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM agenda_escalas WHERE id = ?", (agenda_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Item de agenda não encontrado.")
        conn.commit()
        return {"ok": True}


@app.get("/api/discipulados")
def listar_discipulados(usuario: dict = Depends(obter_usuario_atual)):
    with get_conn() as conn:
        if usuario["role"] in ("pastor", "admin"):
            rows = conn.execute(
                """
                SELECT d.*, lider.nome_completo AS discipulador_nome,
                    membro.nome_completo AS discipulo_nome
                FROM discipulados d
                JOIN usuarios lider ON lider.id = d.discipulador_id
                JOIN usuarios membro ON membro.id = d.discipulo_id
                ORDER BY d.data_encontro ASC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT d.*, lider.nome_completo AS discipulador_nome,
                    membro.nome_completo AS discipulo_nome
                FROM discipulados d
                JOIN usuarios lider ON lider.id = d.discipulador_id
                JOIN usuarios membro ON membro.id = d.discipulo_id
                WHERE d.discipulador_id = ? OR d.discipulo_id = ?
                ORDER BY d.data_encontro ASC
                """,
                (usuario["id"], usuario["id"]),
            ).fetchall()
        return [dict(r) for r in rows]


@app.get("/api/usuarios")
def listar_usuarios_discipulado(usuario: dict = Depends(obter_usuario_atual)):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, nome_completo, username
            FROM usuarios
            ORDER BY LOWER(nome_completo) ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]


@app.post("/api/discipulados", status_code=status.HTTP_201_CREATED)
def criar_discipulado(
    payload: DiscipuladoCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    if payload.discipulador_id == payload.discipulo_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Discipulador e discípulo devem ser pessoas diferentes.",
        )

    with get_conn() as conn:
        quantidade_participantes = conn.execute(
            "SELECT COUNT(*) AS total FROM usuarios WHERE id IN (?, ?)",
            (payload.discipulador_id, payload.discipulo_id),
        ).fetchone()["total"]
        if quantidade_participantes != 2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Discipulador ou discípulo não encontrado.",
            )

        discipulado_id = insert_and_get_id(
            conn,
            """
            INSERT INTO discipulados (
                discipulador_id, discipulo_id, data_encontro, observacoes, concluido
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.discipulador_id,
                payload.discipulo_id,
                payload.data_encontro.isoformat(),
                payload.observacoes,
                1 if payload.concluido else 0,
            ),
        )
        item = conn.execute(
            "SELECT * FROM discipulados WHERE id = ?",
            (discipulado_id,),
        ).fetchone()
        conn.commit()
        return dict(item)
