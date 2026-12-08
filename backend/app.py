import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Iterator, Literal, Optional

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr

load_dotenv()

DATABASE_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path(__file__).resolve().with_name("ieq.db")),
    )
).expanduser()
JWT_SECRET = os.getenv("JWT_SECRET", "troque-essa-chave-secreta-em-producao")
JWT_ALGORITHM = "HS256"
BOOLEAN_COLUMNS = {"is_visitante", "ativo", "concluido"}


def sqlite_dict_row(
    cursor: sqlite3.Cursor,
    row: tuple[Any, ...],
) -> dict[str, Any]:
    result = {}
    for index, column in enumerate(cursor.description):
        name = column[0]
        value = row[index]
        result[name] = bool(value) if name in BOOLEAN_COLUMNS and value is not None else value
    return result


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH, timeout=5)
    conn.row_factory = sqlite_dict_row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def get_cursor(conn: sqlite3.Connection) -> Iterator[sqlite3.Cursor]:
    cur = conn.cursor()
    try:
        yield cur
    finally:
        cur.close()


def initialize_database() -> None:
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with get_conn() as conn:
        conn.executescript(schema)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    initialize_database()
    yield


app = FastAPI(
    title="API Igreja do Evangelho Quadrangular - Cobilândia",
    lifespan=lifespan,
)

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500,"
        "http://127.0.0.1:5173,http://localhost:5173,"
        "http://127.0.0.1:3000,http://localhost:3000,"
        "http://127.0.0.1:5502,http://localhost:5502",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(sqlite3.OperationalError)
def database_connection_error(
    _request: Request,
    _exc: sqlite3.OperationalError,
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "detail": "Não foi possível acessar o banco SQLite. Confira DATABASE_PATH e as permissões do arquivo."
        },
    )


security = HTTPBearer()


def gerar_hash_senha(senha: str) -> str:
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_senha(senha: str, senha_hash: str) -> bool:
    return bcrypt.checkpw(senha.encode("utf-8"), senha_hash.encode("utf-8"))


def criar_token(usuario: dict) -> str:
    payload = {
        "sub": str(usuario["id"]),
        "email": usuario["email"],
        "role": usuario["role"],
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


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
        with get_cursor(conn) as cur:
            cur.execute(
                """
                SELECT id, nome_completo, email, telefone, endereco, is_visitante, role
                FROM usuarios
                WHERE id = ?
                """,
                (user_id,),
            )
            usuario = cur.fetchone()
            if not usuario:
                raise HTTPException(status_code=401, detail="Usuário não encontrado.")
            return usuario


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
CategoriaAgenda = Literal["culto", "evento", "escala"]
TipoPedido = Literal["oracao", "visita"]


class CadastroRequest(BaseModel):
    nome_completo: str
    email: EmailStr
    senha: str
    telefone: Optional[str] = None
    endereco: Optional[str] = None
    is_visitante: bool = False
    pedido_oracao: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    senha: str


class PerfilUpdateRequest(BaseModel):
    nome_completo: str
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


class AgendaCreateRequest(BaseModel):
    titulo: str
    categoria: CategoriaAgenda
    ministerio_departamento: Optional[str] = None
    descricao: Optional[str] = None
    data_evento: datetime


class DiscipuladoCreateRequest(BaseModel):
    discipulador_id: int
    discipulo_id: int
    data_encontro: datetime
    observacoes: Optional[str] = None
    concluido: bool = False


@app.get("/")
def healthcheck():
    return {"status": "ok", "igreja": "Evangelho Quadrangular de Cobilândia"}


@app.post("/api/cadastro", status_code=status.HTTP_201_CREATED)
def cadastrar_usuario(payload: CadastroRequest):
    if not payload.nome_completo.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O nome completo é obrigatório.",
        )
    if not payload.senha:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A senha é obrigatória.",
        )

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

    senha_hash = gerar_hash_senha(payload.senha)

    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute("SELECT id FROM usuarios WHERE email = ?", (payload.email.lower(),))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="E-mail já cadastrado.")

            cur.execute(
                """
                INSERT INTO usuarios (
                    nome_completo, email, senha_hash, telefone, endereco, is_visitante, role
                )
                VALUES (?, ?, ?, ?, ?, ?, 'usuario')
                RETURNING id, nome_completo, email, telefone, endereco, is_visitante, role
                """,
                (
                    payload.nome_completo.strip(),
                    payload.email.lower(),
                    senha_hash,
                    payload.telefone.strip() if payload.telefone else None,
                    payload.endereco.strip() if payload.endereco else None,
                    payload.is_visitante,
                ),
            )
            usuario = cur.fetchone()

            if payload.is_visitante and payload.pedido_oracao and payload.pedido_oracao.strip():
                cur.execute(
                    """
                    INSERT INTO pedidos_oracao_visitas (
                        usuario_id, tipo, nome_visitante, telefone_visitante, endereco_visitante, mensagem
                    )
                    VALUES (?, 'oracao', ?, ?, ?, ?)
                    """,
                    (
                        usuario["id"],
                        payload.nome_completo.strip(),
                        payload.telefone.strip(),
                        payload.endereco.strip(),
                        payload.pedido_oracao.strip(),
                    ),
                )

            conn.commit()
            token = criar_token(usuario)
            return {"token": token, "usuario": usuario}


@app.post("/api/login")
def login(payload: LoginRequest):
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute(
                """
                SELECT id, nome_completo, email, senha_hash, telefone, endereco, is_visitante, role
                FROM usuarios
                WHERE email = ?
                """,
                (payload.email.lower(),),
            )
            row = cur.fetchone()
            if not row or not verificar_senha(payload.senha, row["senha_hash"]):
                raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")

            usuario = {k: v for k, v in row.items() if k != "senha_hash"}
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
    if not payload.nome_completo.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O nome completo é obrigatório.",
        )
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute(
                """
                UPDATE usuarios
                SET nome_completo = ?, telefone = ?, endereco = ?
                WHERE id = ?
                RETURNING id, nome_completo, email, telefone, endereco, is_visitante, role
                """,
                (
                    payload.nome_completo.strip(),
                    payload.telefone.strip() if payload.telefone else None,
                    payload.endereco.strip() if payload.endereco else None,
                    usuario["id"],
                ),
            )
            atualizado = cur.fetchone()
            conn.commit()
            return atualizado


@app.post("/api/pedidos", status_code=status.HTTP_201_CREATED)
def criar_pedido(
    payload: PedidoCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    if not payload.mensagem.strip():
        raise HTTPException(status_code=400, detail="A mensagem é obrigatória.")

    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute(
                """
                INSERT INTO pedidos_oracao_visitas (
                    usuario_id, tipo, nome_visitante, telefone_visitante, endereco_visitante, mensagem
                )
                VALUES (?, ?, ?, ?, ?, ?)
                RETURNING *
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
            pedido = cur.fetchone()
            conn.commit()
            return pedido


@app.get("/api/pedidos")
def listar_pedidos(usuario: dict = Depends(obter_usuario_atual)):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute("SELECT * FROM pedidos_oracao_visitas ORDER BY criado_em DESC")
            return cur.fetchall()


@app.get("/api/conteudos")
def listar_conteudos(tipo: Optional[TipoConteudo] = None):
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            if tipo:
                cur.execute(
                    """
                    SELECT * FROM conteudos_mural
                    WHERE ativo = TRUE AND tipo = ?
                    ORDER BY criado_em DESC
                    """,
                    (tipo,),
                )
            else:
                cur.execute(
                    """
                    SELECT * FROM conteudos_mural
                    WHERE ativo = TRUE
                    ORDER BY criado_em DESC
                    """
                )
            return cur.fetchall()


@app.post("/api/conteudos", status_code=status.HTTP_201_CREATED)
def criar_conteudo(
    payload: ConteudoCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("admin",))
    if not payload.titulo.strip():
        raise HTTPException(status_code=400, detail="O título é obrigatório.")
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute(
                """
                INSERT INTO conteudos_mural (tipo, titulo, descricao, url_midia, ativo, criado_por)
                VALUES (?, ?, ?, ?, ?, ?)
                RETURNING *
                """,
                (
                    payload.tipo,
                    payload.titulo.strip(),
                    payload.descricao,
                    payload.url_midia,
                    payload.ativo,
                    usuario["id"],
                ),
            )
            item = cur.fetchone()
            conn.commit()
            return item


@app.get("/api/agenda")
def listar_agenda(categoria: Optional[CategoriaAgenda] = None):
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            if categoria:
                cur.execute(
                    """
                    SELECT * FROM agenda_escalas
                    WHERE categoria = ?
                    ORDER BY data_evento ASC
                    """,
                    (categoria,),
                )
            else:
                cur.execute("SELECT * FROM agenda_escalas ORDER BY data_evento ASC")
            return cur.fetchall()


@app.post("/api/agenda", status_code=status.HTTP_201_CREATED)
def criar_agenda(
    payload: AgendaCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("admin",))
    if not payload.titulo.strip():
        raise HTTPException(status_code=400, detail="O título é obrigatório.")
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute(
                """
                INSERT INTO agenda_escalas (
                    titulo, categoria, ministerio_departamento, descricao, data_evento, criado_por
                )
                VALUES (?, ?, ?, ?, ?, ?)
                RETURNING *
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
            item = cur.fetchone()
            conn.commit()
            return item


@app.get("/api/discipulados")
def listar_discipulados(usuario: dict = Depends(obter_usuario_atual)):
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            if usuario["role"] in ("pastor", "admin"):
                cur.execute("SELECT * FROM discipulados ORDER BY data_encontro ASC")
            else:
                cur.execute(
                    """
                    SELECT * FROM discipulados
                    WHERE discipulador_id = ? OR discipulo_id = ?
                    ORDER BY data_encontro ASC
                    """,
                    (usuario["id"], usuario["id"]),
                )
            return cur.fetchall()


@app.post("/api/discipulados", status_code=status.HTTP_201_CREATED)
def criar_discipulado(
    payload: DiscipuladoCreateRequest,
    usuario: dict = Depends(obter_usuario_atual),
):
    exigir_role(usuario, ("pastor", "admin"))
    with get_conn() as conn:
        with get_cursor(conn) as cur:
            cur.execute(
                """
                INSERT INTO discipulados (
                    discipulador_id, discipulo_id, data_encontro, observacoes, concluido
                )
                VALUES (?, ?, ?, ?, ?)
                RETURNING *
                """,
                (
                    payload.discipulador_id,
                    payload.discipulo_id,
                    payload.data_encontro.isoformat(),
                    payload.observacoes,
                    payload.concluido,
                ),
            )
            item = cur.fetchone()
            conn.commit()
            return item