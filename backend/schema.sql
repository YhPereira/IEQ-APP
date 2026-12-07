CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_completo VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    senha_hash TEXT NOT NULL,
    telefone VARCHAR(30),
    endereco TEXT,
    is_visitante BOOLEAN NOT NULL DEFAULT FALSE,
    role VARCHAR(20) NOT NULL DEFAULT 'usuario'
        CHECK (role IN ('usuario', 'pastor', 'admin')),
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pedidos_oracao_visitas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('oracao', 'visita')),
    nome_visitante VARCHAR(150),
    telefone_visitante VARCHAR(30),
    endereco_visitante TEXT,
    mensagem TEXT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pendente',
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agenda_escalas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo VARCHAR(150) NOT NULL,
    categoria VARCHAR(30) NOT NULL CHECK (categoria IN ('culto', 'evento', 'escala')),
    ministerio_departamento VARCHAR(100),
    descricao TEXT,
    data_evento TEXT NOT NULL,
    criado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS discipulados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discipulador_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    discipulo_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    data_encontro TEXT NOT NULL,
    observacoes TEXT,
    concluido BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS conteudos_mural (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo VARCHAR(30) NOT NULL
        CHECK (tipo IN ('recado', 'noticia', 'publicacao', 'devocional', 'audio_video', 'evento_ao_vivo')),
    titulo VARCHAR(150) NOT NULL,
    descricao TEXT,
    url_midia TEXT,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
