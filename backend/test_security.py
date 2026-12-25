import asyncio
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from backend import app as api


class PostgresCompatibilityTests(unittest.TestCase):
    def test_translates_sqlite_placeholders_for_postgres(self):
        class FakeConnection:
            def __init__(self):
                self.query = None
                self.parameters = None

            def execute(self, query, parameters):
                self.query = query
                self.parameters = parameters
                return None

        connection = FakeConnection()
        wrapped = api.PostgresConnection(connection)
        wrapped.execute("SELECT id FROM usuarios WHERE username = ?", ("ana",))

        self.assertEqual(
            connection.query,
            "SELECT id FROM usuarios WHERE username = %s",
        )
        self.assertEqual(connection.parameters, ("ana",))

    def test_postgres_insert_returns_generated_id(self):
        class FakeCursor:
            def fetchone(self):
                return {"id": 23}

        class FakeConnection:
            def __init__(self):
                self.query = None

            def execute(self, query, parameters):
                self.query = query
                return FakeCursor()

        connection = FakeConnection()
        with patch.object(api, "DATABASE_URL", "postgresql://test"):
            row_id = api.insert_and_get_id(
                api.PostgresConnection(connection),
                "INSERT INTO usuarios (username) VALUES (?)",
                ("ana",),
            )

        self.assertEqual(row_id, 23)
        self.assertEqual(
            connection.query,
            "INSERT INTO usuarios (username) VALUES (%s) RETURNING id",
        )


class SecurityConfigurationTests(unittest.TestCase):
    def test_requires_a_strong_jwt_secret(self):
        with (
            patch.object(api, "JWT_SECRET", "short"),
            patch.object(api, "PASTOR_SENHA", "Pastor-Senha-Forte-2026"),
            patch.object(api, "PASTORA_SENHA", "Pastora-Senha-Forte-2026"),
        ):
            with self.assertRaisesRegex(RuntimeError, "JWT_SECRET"):
                api.validar_configuracao_seguranca()

    def test_rejects_the_previous_fixed_jwt_secret(self):
        with (
            patch.object(api, "JWT_SECRET", "troque-essa-chave-secreta-em-producao"),
            patch.object(api, "PASTOR_SENHA", "Pastor-Senha-Forte-2026"),
            patch.object(api, "PASTORA_SENHA", "Pastora-Senha-Forte-2026"),
        ):
            with self.assertRaisesRegex(RuntimeError, "JWT_SECRET"):
                api.validar_configuracao_seguranca()

    def test_requires_distinct_strong_leadership_passwords(self):
        with (
            patch.object(api, "JWT_SECRET", "j" * 64),
            patch.object(api, "PASTOR_SENHA", "Mesma-Senha-Forte-2026"),
            patch.object(api, "PASTORA_SENHA", "Mesma-Senha-Forte-2026"),
        ):
            with self.assertRaisesRegex(RuntimeError, "diferentes"):
                api.validar_configuracao_seguranca()

    def test_bootstrap_rotates_password_for_existing_pastor(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = str(Path(temp_dir) / "security-test.db")
            with (
                patch.object(api, "SQLITE_PATH", database_path),
                patch.object(api, "PASTOR_NOME", "Pastor de Teste"),
                patch.object(api, "PASTOR_USERNAME", "pastor.teste"),
                patch.object(api, "PASTOR_SENHA", "Nova-Senha-Forte-2026"),
                patch.object(api, "PASTORA_NOME", "Pastora de Teste"),
                patch.object(api, "PASTORA_USERNAME", "pastora.teste"),
                patch.object(api, "PASTORA_SENHA", "Outra-Senha-Forte-2026"),
            ):
                api.init_db()
                with api.get_conn() as conn:
                    conn.execute(
                        """
                        INSERT INTO usuarios (
                            nome_completo, username, senha_hash, is_visitante, role
                        )
                        VALUES (?, ?, ?, 0, 'pastor')
                        """,
                        (
                            "Pastor antigo",
                            "pastor.teste",
                            api.gerar_hash_senha("Senha-Anterior-de-Teste"),
                        ),
                    )
                    conn.execute(
                        """
                        INSERT INTO usuarios (
                            nome_completo, username, senha_hash, is_visitante, role
                        )
                        VALUES (?, ?, ?, 0, 'pastor')
                        """,
                        (
                            "Conta pastoral anterior",
                            "pastor.cobilandia",
                            api.gerar_hash_senha("Senha-Padrao-Anterior"),
                        ),
                    )
                api.criar_lideranca_inicial()

                with api.get_conn() as conn:
                    row = conn.execute(
                        "SELECT senha_hash FROM usuarios WHERE username = ?",
                        ("pastor.teste",),
                    ).fetchone()
                    legado = conn.execute(
                        "SELECT senha_hash, role FROM usuarios WHERE username = ?",
                        ("pastor.cobilandia",),
                    ).fetchone()

                self.assertTrue(
                    api.verificar_senha("Nova-Senha-Forte-2026", row["senha_hash"])
                )
                self.assertFalse(
                    api.verificar_senha("Senha-Anterior-de-Teste", row["senha_hash"])
                )
                self.assertEqual(legado["role"], "usuario")
                self.assertFalse(
                    api.verificar_senha("Senha-Padrao-Anterior", legado["senha_hash"])
                )

    def test_local_startup_allows_registration_without_pastor_secrets(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                patch.dict(os.environ, {"APP_ENV": "development", "JWT_SECRET": ""}),
                patch.object(api, "JWT_SECRET", ""),
                patch.object(api, "JWT_SECRET_FILE", Path(temp_dir) / ".jwt_secret"),
                patch.object(api, "SQLITE_PATH", str(Path(temp_dir) / "app.db")),
                patch.object(api, "PASTOR_SENHA", ""),
                patch.object(api, "PASTORA_SENHA", ""),
                patch.object(api, "TEST_ADMIN_USERNAME", ""),
                patch.object(api, "TEST_ADMIN_PASSWORD", ""),
            ):
                async def start_and_register():
                    async with api.lifespan(api.app):
                        return api.cadastrar_usuario(
                            api.CadastroRequest(
                                nome_completo="Usuário de Teste",
                                username="usuario.teste",
                                senha="Senha-Forte-de-Teste-2026",
                            )
                        )

                result = asyncio.run(start_and_register())
                self.assertEqual(result["usuario"]["role"], "usuario")
                self.assertEqual(
                    len(Path(temp_dir, ".jwt_secret").read_text(encoding="utf-8")),
                    64,
                )


class TestAdminStartupTests(unittest.TestCase):
    def test_development_startup_creates_configured_test_admin(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                patch.dict(
                    os.environ,
                    {"APP_ENV": "development", "JWT_SECRET": "j" * 64},
                ),
                patch.object(api, "JWT_SECRET", ""),
                patch.object(api, "JWT_SECRET_FILE", Path(temp_dir) / ".jwt_secret"),
                patch.object(api, "SQLITE_PATH", str(Path(temp_dir) / "app.db")),
                patch.object(api, "PASTOR_SENHA", ""),
                patch.object(api, "PASTORA_SENHA", ""),
                patch.object(api, "TEST_ADMIN_USERNAME", "admin.teste"),
                patch.object(api, "TEST_ADMIN_PASSWORD", "Senha-Admin-Teste-2026"),
            ):
                async def start_and_login():
                    async with api.lifespan(api.app):
                        return api.login(
                            api.LoginRequest(
                                username="admin.teste",
                                senha="Senha-Admin-Teste-2026",
                            )
                        )

                result = asyncio.run(start_and_login())

        self.assertEqual(result["usuario"]["role"], "admin")
        self.assertEqual(result["usuario"]["username"], "admin.teste")

    def test_test_admin_is_rejected_in_production(self):
        with (
            patch.dict(os.environ, {"APP_ENV": "production"}),
            patch.object(api, "TEST_ADMIN_USERNAME", "admin.teste"),
            patch.object(api, "TEST_ADMIN_PASSWORD", "Senha-Admin-Teste-2026"),
        ):
            with self.assertRaisesRegex(RuntimeError, "desenvolvimento"):
                api.validar_configuracao_admin_teste()


class AdminContentTests(unittest.TestCase):
    def test_regular_user_cannot_create_section_content(self):
        payload = api.ConteudoSecaoCreateRequest(
            secao="igreja",
            titulo="Horários",
        )

        with self.assertRaises(HTTPException) as raised:
            api.criar_conteudo_secao(payload, {"id": 1, "role": "usuario"})

        self.assertEqual(raised.exception.status_code, 403)

    def test_admin_can_publish_section_content_with_safe_link(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                api, "SQLITE_PATH", str(Path(temp_dir) / "content-test.db")
            ):
                api.init_db()
                with api.get_conn() as conn:
                    cursor = conn.execute(
                        """
                        INSERT INTO usuarios (
                            nome_completo, username, senha_hash, role
                        )
                        VALUES (?, ?, ?, 'admin')
                        """,
                        ("Admin de Teste", "admin.publicador", "hash"),
                    )
                    admin_id = cursor.lastrowid

                payload = api.ConteudoSecaoCreateRequest(
                    secao="plano_leitura",
                    titulo="Leitura de terça",
                    referencia="Salmos 23",
                    descricao="Leia e reflita.",
                    data_referencia="2026-12-15",
                    url="https://example.com/leitura",
                )
                publicado = api.criar_conteudo_secao(
                    payload,
                    {"id": admin_id, "role": "admin"},
                )
                itens = api.listar_conteudos_secoes("plano_leitura")

        self.assertEqual(publicado["secao"], "plano_leitura")
        self.assertEqual(publicado["referencia"], "Salmos 23")
        self.assertEqual(publicado["data_referencia"], "2026-12-15")
        self.assertEqual(len(itens), 1)

    def test_section_content_rejects_non_http_links(self):
        with self.assertRaises(HTTPException) as raised:
            api.validar_url_publica("javascript:alert(1)")

        self.assertEqual(raised.exception.status_code, 400)

    def test_agenda_includes_participants_voice_and_weekday(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                api, "SQLITE_PATH", str(Path(temp_dir) / "agenda-test.db")
            ):
                api.init_db()
                with api.get_conn() as conn:
                    cursor = conn.execute(
                        """
                        INSERT INTO usuarios (
                            nome_completo, username, senha_hash, role
                        )
                        VALUES (?, ?, ?, 'admin')
                        """,
                        ("Admin de Teste", "admin.escala", "hash"),
                    )
                    admin_id = cursor.lastrowid

                payload = api.AgendaCreateRequest(
                    titulo="Escala de louvor",
                    categoria="escala",
                    data_evento=datetime(2026, 12, 15, 19, 30),
                    participantes=[
                        api.AgendaParticipanteRequest(
                            funcao="Vocal",
                            nome="Pessoa de Teste",
                            tonalidade_vocal="contralto",
                        )
                    ],
                )
                criado = api.criar_agenda(
                    payload,
                    {"id": admin_id, "role": "admin"},
                )
                itens = api.listar_agenda()

        self.assertEqual(criado["dia_semana"], "terça-feira")
        self.assertEqual(criado["participantes"][0]["nome"], "Pessoa de Teste")
        self.assertEqual(criado["participantes"][0]["tonalidade_vocal"], "contralto")
        self.assertEqual(itens[0]["participantes"], criado["participantes"])

    def test_vocal_participant_requires_voice_type(self):
        payload = api.AgendaCreateRequest(
            titulo="Escala",
            categoria="escala",
            data_evento=datetime(2026, 12, 15),
            participantes=[
                api.AgendaParticipanteRequest(
                    funcao="Vocal",
                    nome="Pessoa de Teste",
                )
            ],
        )

        with self.assertRaises(HTTPException) as raised:
            api.criar_agenda(payload, {"id": 1, "role": "admin"})

        self.assertEqual(raised.exception.status_code, 400)

    def test_regular_user_cannot_list_other_users_for_discipleship(self):
        with self.assertRaises(HTTPException) as raised:
            api.listar_usuarios_discipulado({"id": 1, "role": "usuario"})

        self.assertEqual(raised.exception.status_code, 403)


class DiscipuladoAuthorizationTests(unittest.TestCase):
    def test_regular_user_cannot_create_discipulado(self):
        payload = api.DiscipuladoCreateRequest(
            discipulador_id=1,
            discipulo_id=2,
            data_encontro=datetime(2026, 12, 15),
        )

        with self.assertRaises(HTTPException) as raised:
            api.criar_discipulado(payload, {"id": 1, "role": "usuario"})

        self.assertEqual(raised.exception.status_code, 403)

    def test_leader_cannot_create_discipulado_for_missing_users(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                api, "SQLITE_PATH", str(Path(temp_dir) / "security-test.db")
            ):
                api.init_db()
                payload = api.DiscipuladoCreateRequest(
                    discipulador_id=1,
                    discipulo_id=2,
                    data_encontro=datetime(2026, 12, 15),
                )

                try:
                    api.criar_discipulado(payload, {"id": 3, "role": "pastor"})
                except HTTPException as error:
                    self.assertEqual(error.status_code, 404)
                else:
                    self.fail("Esperava rejeição para participantes inexistentes.")


if __name__ == "__main__":
    unittest.main()
