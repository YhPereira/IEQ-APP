CREATE TABLE usuarios (
    id SERIAL PRIMARY KEY,
    nome_completo VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    senha_hash TEXT NOT NULL,
    telefone VARCHAR(30),
    endereco TEXT,
    is_visitante BOOLEAN NOT NULL DEFAULT FALSE,
    role VARCHAR(20) NOT NULL DEFAULT 'usuario'
        CHECK (role IN ('usuario', 'pastor', 'admin')),
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE pedidos_oracao_visitas (
    id SERIAL PRIMARY KEY,
    usuario_id INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('oracao', 'visita')),
    nome_visitante VARCHAR(150),
    telefone_visitante VARCHAR(30),
    endereco_visitante TEXT,
    mensagem TEXT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pendente',
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE agenda_escalas (
    id SERIAL PRIMARY KEY,
    titulo VARCHAR(150) NOT NULL,
    categoria VARCHAR(30) NOT NULL CHECK (categoria IN ('culto', 'evento', 'escala')),
    ministerio_departamento VARCHAR(100),
    descricao TEXT,
    data_evento TIMESTAMP NOT NULL,
    criado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL
);

CREATE TABLE discipulados (
    id SERIAL PRIMARY KEY,
    discipulador_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    discipulo_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    data_encontro TIMESTAMP NOT NULL,
    observacoes TEXT,
    concluido BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE conteudos_mural (
    id SERIAL PRIMARY KEY,
    tipo VARCHAR(30) NOT NULL
        CHECK (tipo IN ('recado', 'noticia', 'publicacao', 'devocional', 'audio_video', 'evento_ao_vivo')),
    titulo VARCHAR(150) NOT NULL,
    descricao TEXT,
    url_midia TEXT,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);