CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_completo TEXT NOT NULL,
    username TEXT UNIQUE NOT NULL,
    email TEXT,
    senha_hash TEXT NOT NULL,
    telefone TEXT,
    endereco TEXT,
    is_visitante INTEGER NOT NULL DEFAULT 0,
    role TEXT NOT NULL DEFAULT 'usuario'
        CHECK (role IN ('usuario', 'pastor', 'admin')),
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pedidos_oracao_visitas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('oracao', 'visita')),
    nome_visitante TEXT,
    telefone_visitante TEXT,
    endereco_visitante TEXT,
    mensagem TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente',
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agenda_escalas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo TEXT NOT NULL,
    categoria TEXT NOT NULL CHECK (categoria IN ('culto', 'evento', 'escala')),
    ministerio_departamento TEXT,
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
    concluido INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS conteudos_mural (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL
        CHECK (tipo IN ('recado', 'noticia', 'publicacao', 'devocional', 'audio_video', 'evento_ao_vivo')),
    titulo TEXT NOT NULL,
    descricao TEXT,
    url_midia TEXT,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS conteudos_secoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    secao TEXT NOT NULL
        CHECK (secao IN ('igreja', 'plano_leitura', 'ministerios', 'biblia', 'doacao')),
    titulo TEXT NOT NULL,
    descricao TEXT,
    referencia TEXT,
    detalhes TEXT,
    data_referencia TEXT,
    url TEXT,
    criado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agenda_participantes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agenda_id INTEGER NOT NULL REFERENCES agenda_escalas(id) ON DELETE CASCADE,
    funcao TEXT NOT NULL,
    nome TEXT NOT NULL,
    tonalidade_vocal TEXT
        CHECK (tonalidade_vocal IS NULL OR tonalidade_vocal IN ('soprano', 'contralto', 'tenor', 'baritono', 'baixo'))
);
