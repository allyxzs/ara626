import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from migracao import core
from migracao.cli import main
from migracao.server import fazer_handler

RAIZ = os.path.join(os.path.dirname(__file__), "..")


class TestParsers(unittest.TestCase):
    def test_vcf(self):
        itens = core.parse_vcf(core.DEMO_VCF)
        self.assertEqual(len(itens), 5)
        self.assertEqual(itens[0]["titulo"], "Maria Silva")
        self.assertEqual(itens[0]["detalhe"], "maria@exemplo.org")

    def test_ics_data_formatada(self):
        itens = core.parse_ics(core.DEMO_ICS)
        self.assertEqual([i["detalhe"] for i in itens],
                         ["20/12/2026 14:00", "24/12/2026 19:00",
                          "05/01/2027 09:00"])

    def test_csv_contatos_e_senhas(self):
        c = core.parse_csv("nome,email\nAna,ana@exemplo.org\n")
        self.assertEqual(c[0]["categoria"], "contatos")
        s = core.parse_csv("servico,usuario,senha\nbanco,maria,segredo-7777\n")
        self.assertEqual(s[0]["categoria"], "senhas")
        self.assertEqual(s[0]["campos"]["senha"], "••••7777")
        self.assertNotIn("segredo", json.dumps(s))

    def test_json_notas_e_cofre_mascarado(self):
        self.assertEqual(len(core.parse_json(core.DEMO_NOTAS)), 3)
        cofre = core.parse_json(core.DEMO_SENHAS)
        self.assertTrue(all(i["categoria"] == "senhas" for i in cofre))
        texto = json.dumps(cofre, ensure_ascii=False)
        self.assertNotIn("trocar-isto", texto)
        self.assertIn("••••9876", texto)

    def test_favoritos_e_mbox(self):
        fav = core.parse_favoritos(core.DEMO_FAVORITOS)
        self.assertEqual(len(fav), 4)
        self.assertEqual(fav[0]["detalhe"], "https://exemplo.org/receitas")
        with open(os.path.join(RAIZ, "exemplo", "emails.mbox"),
                  encoding="utf-8") as f:
            emails = core.parse_mbox(f.read())
        self.assertEqual([e["titulo"] for e in emails],
                         ["Mudança de conta", "Fotos da família"])

    def test_erros(self):
        with self.assertRaises(core.ErroMigracao):
            core.analisar("x.txt", "nada aqui")
        with self.assertRaises(core.ErroMigracao):
            core.parse_json("{quebrado")
        with self.assertRaises(core.ErroMigracao):
            core.parse_vcf("sem cartao")
        with self.assertRaises(core.ErroMigracao):
            core.analisar("grande.json", " " * (core.LIMITE_BYTES + 1))

    def test_mascarar(self):
        self.assertEqual(core.mascarar("minha-senha-1234"), "••••1234")
        self.assertEqual(core.mascarar("abc"), "••••")


class TestInventarioEPlano(unittest.TestCase):
    def test_demo_valores(self):
        d = core.demo()
        self.assertEqual((d["total"], d["unicos"], d["duplicados"],
                          d["conflitos"], d["bytes"]), (17, 16, 1, 2, 1055))
        self.assertEqual(d["por_categoria"],
                         {"agenda": 3, "contatos": 4, "favoritos": 4,
                          "notas": 3, "senhas": 2})
        self.assertEqual(d["contagem"],
                         {"direto": 7, "manual": 2, "sem-suporte": 7})
        self.assertEqual(d["segundos_estimados"], 3.2)
        self.assertEqual(d["senhas_mascaradas"], ["••••9876", "••••5432"])

    def test_plano_converter(self):
        # Contatos em CSV: Proton só aceita vcf -> converter.
        itens = core.parse_csv("nome,email\nAna,ana@exemplo.org\n")
        p = core.plano(itens, "google", "proton")
        self.assertEqual(p["malas"][0]["status"], "converter")
        self.assertIn("vcf", p["malas"][0]["nota"])

    def test_plano_erros(self):
        with self.assertRaises(core.ErroMigracao):
            core.plano(core.demo_itens(), "google", "google")
        with self.assertRaises(core.ErroMigracao):
            core.plano(core.demo_itens(), "google", "planeta-x")

    def test_pacote_sem_segredo_e_deterministico(self):
        a = json.dumps(core.pacote(core.demo_itens(), "google", "proton"),
                       ensure_ascii=False, sort_keys=True)
        b = json.dumps(core.pacote(core.demo_itens(), "google", "proton"),
                       ensure_ascii=False, sort_keys=True)
        self.assertEqual(a, b)
        self.assertNotIn("trocar-isto", a)

    def test_grafico_deterministico(self):
        self.assertEqual(core.grafico_svg(), core.grafico_svg())
        with open(os.path.join(RAIZ, "assets", "grafico.svg"),
                  encoding="utf-8") as f:
            self.assertEqual(f.read(), core.grafico_svg())

    def test_exemplos_batem_com_demo(self):
        itens = []
        for nome in ("contatos.vcf", "agenda.ics", "favoritos.html",
                     "notas.json"):
            with open(os.path.join(RAIZ, "exemplo", nome),
                      encoding="utf-8") as f:
                itens.extend(core.analisar(nome, f.read()))
        inv = core.inventario(itens)
        self.assertEqual((inv["total"], inv["unicos"]), (15, 14))


class TestCLI(unittest.TestCase):
    def test_demo_e_versao(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["--version"]), 0)
        self.assertEqual(main(["--help"]), 0)
        self.assertEqual(main(["servicos"]), 0)

    def test_comando_desconhecido(self):
        self.assertEqual(main(["voar"]), 2)
        self.assertEqual(main(["inventario"]), 2)


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), fazer_handler())
        cls.porta = cls.servidor.server_address[1]
        cls.fio = threading.Thread(target=cls.servidor.serve_forever,
                                    daemon=True)
        cls.fio.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _get(self, caminho):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.porta}{caminho}", timeout=5) as r:
            return r.status, r.read().decode("utf-8")

    def _post(self, caminho, obj):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}{caminho}",
            data=json.dumps(obj).encode(), method="POST",
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_health_e_pagina(self):
        status, corpo = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(corpo)["porta"], 6260)
        status, pagina = self._get("/")
        self.assertIn("ESTAÇÃO DE EMBARQUE", pagina)

    def test_demo_api(self):
        _, corpo = self._get("/api/demo")
        d = json.loads(corpo)
        self.assertEqual(d["unicos"], 16)
        self.assertNotIn("trocar-isto", corpo)

    def test_plano_post(self):
        status, p = self._post("/api/plano",
                               {"de": "google", "para": "nextcloud"})
        self.assertEqual(status, 200)
        self.assertEqual(p["para"], "Nextcloud (auto-hospedado)")
        status, erro = self._post("/api/plano",
                                  {"de": "google", "para": "google"})
        self.assertEqual(status, 400)
        self.assertIn("erro", erro)

    def test_inventario_post_e_404(self):
        status, inv = self._post("/api/inventario", {"arquivos": [
            {"nome": "c.vcf", "conteudo": core.DEMO_VCF}]})
        self.assertEqual((status, inv["unicos"]), (200, 4))
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/nada")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
