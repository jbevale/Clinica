"""
Testes automáticos do Sistema da Clínica de Estética
=====================================================

Como rodar (na pasta do projeto):

    python testes.py

O que acontece:
  - um servidor de TESTE é ligado numa porta livre, com um banco de dados
    TEMPORÁRIO (o clinica.db de verdade não é tocado);
  - cada teste faz chamadas à API como se fosse a tela do navegador;
  - no final aparece quantos testes passaram. "OK" = tudo funcionando.

Usa só o módulo unittest, que já vem com o Python.
"""

import http.cookiejar
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer

import servidor

URL = None
PASTA_TEMP = None
SENHA_ADMIN = "admin123"


# ---------------------------------------------------------------------------
# Preparação: servidor de teste com banco temporário
# ---------------------------------------------------------------------------
def setUpModule():
    global URL, PASTA_TEMP, _http
    PASTA_TEMP = tempfile.mkdtemp(prefix="teste_clinica_")
    servidor.BANCO = os.path.join(PASTA_TEMP, "teste.db")
    servidor.criar_tabelas()
    with servidor.conectar() as con:
        servidor.gravar_usuario(con, "Administrador", "admin", SENHA_ADMIN, admin=True)
    _http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manipulador)  # porta 0 = qualquer livre
    _http.RequestHandlerClass.log_message = lambda *a: None               # sem log na tela
    threading.Thread(target=_http.serve_forever, daemon=True).start()
    URL = f"http://127.0.0.1:{_http.server_address[1]}"


def tearDownModule():
    _http.shutdown()
    shutil.rmtree(PASTA_TEMP, ignore_errors=True)


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Cliente:
    """Simula um navegador: guarda o cookie da sessão entre as chamadas."""

    def __init__(self):
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), SemRedirecionar)

    def chamar(self, metodo, caminho, dados=None):
        corpo = json.dumps(dados if dados is not None else {}).encode() if metodo == "POST" else None
        req = urllib.request.Request(URL + caminho, data=corpo, method=metodo,
                                     headers={"Content-Type": "application/json"})
        try:
            resp = self.op.open(req)
        except urllib.error.HTTPError as e:
            resp = e
        texto = resp.read()
        try:
            conteudo = json.loads(texto) if texto else None
        except ValueError:
            conteudo = None
        return resp.status if hasattr(resp, "status") else resp.code, conteudo, resp.headers

    def get(self, caminho):
        st, c, _ = self.chamar("GET", caminho)
        return st, c

    def post(self, caminho, dados=None):
        st, c, _ = self.chamar("POST", caminho, dados)
        return st, c

    def entrar(self, login, senha):
        return self.post("/api/login", {"login": login, "senha": senha})


def admin():
    c = Cliente()
    c.entrar("admin", SENHA_ADMIN)
    return c


def gerar_cpf(n):
    """Gera um CPF VÁLIDO diferente para cada número n (só para os testes)."""
    base = [int(x) for x in f"{100000000 + n * 7919:09d}"[-9:]]
    for tamanho in (9, 10):
        soma = sum(base[i] * (tamanho + 1 - i) for i in range(tamanho))
        base.append((soma * 10 % 11) % 10)
    return "".join(map(str, base))


_contador = [0]


def novo_cpf():
    _contador[0] += 1
    return gerar_cpf(_contador[0])


def daqui(**tempo):
    """Data/hora no formato do sistema, a partir de agora. Ex.: daqui(hours=3)"""
    return (datetime.now() + timedelta(**tempo)).strftime("%Y-%m-%dT%H:%M")


def criar_cenario(c, estoque_toxina=10):
    """Cria médico, produtos, procedimento (que gasta produtos) e paciente."""
    med = c.post("/api/medicos", {"nome": "Dra. Teste", "especialidade": "Derm"})[1]["id"]
    tox = c.post("/api/produtos", {"nome": "Toxina", "unidade": "frasco",
                                   "quantidade": estoque_toxina, "estoque_minimo": 1})[1]["id"]
    luva = c.post("/api/produtos", {"nome": "Luvas", "unidade": "par", "quantidade": 50})[1]["id"]
    proc = c.post("/api/procedimentos", {"nome": "Botox", "duracao_min": 60, "valor": "1200.00", "produtos": [
        {"produto_id": tox, "quantidade": 1}, {"produto_id": luva, "quantidade": 2}]})[1]["id"]
    pac = c.post("/api/pacientes", {"nome": "Paciente Teste", "cpf": novo_cpf(),
                                    "telefone": "11999998888", "endereco": "Rua A, 1"})[1]["id"]
    return {"medico": med, "toxina": tox, "luva": luva, "proc": proc, "paciente": pac}


def quantidade(c, produto_id):
    return next(p["quantidade"] for p in c.get("/api/produtos")[1] if p["id"] == produto_id)


# ---------------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------------
class TesteCPF(unittest.TestCase):

    def test_cpf_valido_com_e_sem_pontuacao(self):
        """CPF válido é aceito com ou sem pontos e traço"""
        self.assertEqual(servidor.validar_cpf("529.982.247-25"), "52998224725")
        self.assertEqual(servidor.validar_cpf("52998224725"), "52998224725")

    def test_cpf_invalido(self):
        """CPF com dígito verificador errado, curto ou repetido é recusado"""
        for cpf in ["529.982.247-26", "123", "111.111.111-11", "", "abc"]:
            with self.assertRaises(servidor.ErroValidacao, msg=cpf):
                servidor.validar_cpf(cpf)


class TesteLoginESeguranca(unittest.TestCase):

    def test_sem_login_nao_acessa(self):
        """Sem login: a API responde 401 e as páginas mandam para o login"""
        c = Cliente()
        self.assertEqual(c.get("/api/pacientes")[0], 401)
        st, _, cab = c.chamar("GET", "/")
        self.assertEqual(st, 302)
        self.assertEqual(cab["Location"], "/login.html")

    def test_senha_errada(self):
        """Senha errada não entra e a mensagem não diz se o usuário existe"""
        st, r = Cliente().entrar("admin", "senha-errada")
        self.assertEqual(st, 400)
        self.assertEqual(r["erro"], "Usuário ou senha incorretos.")

    def test_bloqueio_apos_5_erros(self):
        """Depois de 5 senhas erradas, o login fica bloqueado"""
        admin().post("/api/usuarios", {"nome": "Bloq", "login": "bloq", "senha": "certa123"})
        c = Cliente()
        for _ in range(5):
            c.entrar("bloq", "errada")
        st, r = c.entrar("bloq", "certa123")
        self.assertEqual(st, 400)
        self.assertIn("Muitas tentativas", r["erro"])

    def test_senha_nao_fica_no_banco(self):
        """O banco guarda só o hash da senha, nunca a senha"""
        with servidor.conectar() as con:
            u = con.execute("SELECT * FROM usuarios WHERE login = 'admin'").fetchone()
        self.assertNotIn(SENHA_ADMIN, u["senha_hash"])
        self.assertEqual(len(u["senha_hash"]), 64)

    def test_recepcionista_nao_acessa_area_admin(self):
        """Recepcionista não vê usuários, histórico nem backups"""
        admin().post("/api/usuarios", {"nome": "Recep", "login": "recep1", "senha": "abc123"})
        r = Cliente()
        r.entrar("recep1", "abc123")
        for rota in ["/api/usuarios", "/api/auditoria", "/api/backups"]:
            self.assertEqual(r.get(rota)[0], 403, rota)

    def test_trocar_propria_senha(self):
        """Usuário troca a própria senha (exige a senha atual)"""
        admin().post("/api/usuarios", {"nome": "Troca", "login": "troca", "senha": "antiga1"})
        c = Cliente()
        c.entrar("troca", "antiga1")
        self.assertEqual(c.post("/api/minha-senha", {"senha_atual": "errada", "senha_nova": "nova123"})[0], 400)
        self.assertEqual(c.post("/api/minha-senha", {"senha_atual": "antiga1", "senha_nova": "nova123"})[0], 200)
        self.assertEqual(Cliente().entrar("troca", "nova123")[0], 200)

    def test_desativar_derruba_na_hora(self):
        """Usuário desativado perde o acesso imediatamente"""
        a = admin()
        uid = a.post("/api/usuarios", {"nome": "Sai", "login": "sai", "senha": "abc123"})[1]["id"]
        c = Cliente()
        c.entrar("sai", "abc123")
        self.assertEqual(c.get("/api/eu")[0], 200)
        a.post(f"/api/usuarios/{uid}/ativo", {"ativo": 0})
        self.assertEqual(c.get("/api/eu")[0], 401)

    def test_admin_nao_desativa_a_si_mesmo(self):
        """O administrador não consegue desativar o próprio usuário"""
        a = admin()
        meu_id = a.get("/api/eu")[1]["id"]
        self.assertEqual(a.post(f"/api/usuarios/{meu_id}/ativo", {"ativo": 0})[0], 400)


class TestePacientes(unittest.TestCase):

    def test_cadastrar_editar_excluir(self):
        """Paciente pode ser cadastrado, editado e excluído"""
        c = admin()
        st, r = c.post("/api/pacientes", {"nome": "Ana", "cpf": novo_cpf(), "endereco": "Rua B"})
        self.assertEqual(st, 200)
        pid = r["id"]
        cpf = novo_cpf()
        self.assertEqual(c.post(f"/api/pacientes/{pid}/editar",
                                {"nome": "Ana Lima", "cpf": cpf, "telefone": "11", "endereco": "Rua C"})[0], 200)
        p = next(x for x in c.get("/api/pacientes")[1] if x["id"] == pid)
        self.assertEqual((p["nome"], p["cpf"], p["endereco"]), ("Ana Lima", cpf, "Rua C"))
        self.assertEqual(c.post(f"/api/pacientes/{pid}/excluir")[0], 200)

    def test_cpf_repetido(self):
        """Não deixa dois pacientes com o mesmo CPF"""
        c = admin()
        cpf = novo_cpf()
        c.post("/api/pacientes", {"nome": "Um", "cpf": cpf, "endereco": "Rua"})
        st, r = c.post("/api/pacientes", {"nome": "Dois", "cpf": cpf, "endereco": "Rua"})
        self.assertEqual(st, 400)
        self.assertIn("Já existe", r["erro"])

    def test_campos_obrigatorios(self):
        """Nome, CPF e endereço são obrigatórios"""
        c = admin()
        self.assertEqual(c.post("/api/pacientes", {"nome": "Sem endereço", "cpf": novo_cpf()})[0], 400)
        self.assertEqual(c.post("/api/pacientes", {"nome": "Sem CPF", "endereco": "Rua"})[0], 400)

    def test_nao_exclui_paciente_com_consulta(self):
        """Paciente com consulta registrada não pode ser excluído"""
        c = admin()
        s = criar_cenario(c)
        c.post("/api/consultas", {"paciente_id": s["paciente"], "medico_id": s["medico"],
                                  "procedimento_id": s["proc"], "data_hora": daqui(days=3)})
        self.assertEqual(c.post(f"/api/pacientes/{s['paciente']}/excluir")[0], 400)


class TesteAgenda(unittest.TestCase):

    def setUp(self):
        self.c = admin()
        self.s = criar_cenario(self.c)

    def agendar(self, quando, medico=None):
        return self.c.post("/api/consultas", {"paciente_id": self.s["paciente"],
                                              "medico_id": medico or self.s["medico"],
                                              "procedimento_id": self.s["proc"], "data_hora": quando})

    def test_agendar(self):
        """Agendar consulta grava paciente, médico, procedimento e data"""
        quando = daqui(days=5)
        st, r = self.agendar(quando)
        self.assertEqual(st, 200)
        c = next(x for x in self.c.get("/api/consultas")[1] if x["id"] == r["id"])
        self.assertEqual((c["data_hora"], c["status"], c["endereco"]), (quando, "agendada", "Rua A, 1"))

    def test_nao_agenda_no_passado(self):
        """Não é possível agendar no passado"""
        self.assertEqual(self.agendar(daqui(hours=-2))[0], 400)

    def test_conflito_de_horario(self):
        """Mesmo médico não pode ter dois atendimentos sobrepostos"""
        self.agendar(daqui(days=6))
        st, r = self.agendar(daqui(days=6, minutes=30))   # o procedimento dura 60 min
        self.assertEqual(st, 400)
        self.assertIn("já tem atendimento", r["erro"])

    def test_outro_medico_mesmo_horario(self):
        """Médicos diferentes podem atender no mesmo horário"""
        outro = self.c.post("/api/medicos", {"nome": "Dr. Outro"})[1]["id"]
        quando = daqui(days=7)
        self.assertEqual(self.agendar(quando)[0], 200)
        self.assertEqual(self.agendar(quando, medico=outro)[0], 200)

    def test_cancelar_libera_horario(self):
        """Consulta cancelada libera o horário"""
        quando = daqui(days=8)
        cid = self.agendar(quando)[1]["id"]
        self.c.post(f"/api/consultas/{cid}/status", {"status": "cancelada"})
        self.assertEqual(self.agendar(quando)[0], 200)

    def test_filtro_por_periodo(self):
        """A agenda semanal busca só as consultas do período pedido"""
        dentro = self.agendar(daqui(days=20))[1]["id"]
        fora = self.agendar(daqui(days=40))[1]["id"]
        de = (datetime.now() + timedelta(days=19)).strftime("%Y-%m-%dT00:00")
        ate = (datetime.now() + timedelta(days=22)).strftime("%Y-%m-%dT00:00")
        ids = [x["id"] for x in self.c.get(f"/api/consultas?de={de}&ate={ate}")[1]]
        self.assertIn(dentro, ids)
        self.assertNotIn(fora, ids)


class TesteLembrete24h(unittest.TestCase):

    def setUp(self):
        self.c = admin()
        self.s = criar_cenario(self.c)

    def agendar(self, quando):
        return self.c.post("/api/consultas", {"paciente_id": self.s["paciente"], "medico_id": self.s["medico"],
                                              "procedimento_id": self.s["proc"], "data_hora": quando})[1]["id"]

    def alertas(self):
        return [a["id"] for a in self.c.get("/api/alertas")[1]]

    def test_alerta_nas_proximas_24h(self):
        """Consulta nas próximas 24h aparece no alerta; daqui a 3 dias, não"""
        perto = self.agendar(daqui(hours=5))
        longe = self.agendar(daqui(days=3))
        self.assertIn(perto, self.alertas())
        self.assertNotIn(longe, self.alertas())

    def test_contatado_sai_do_alerta(self):
        """Depois de 'Já contatei', a consulta sai do alerta"""
        cid = self.agendar(daqui(hours=10))
        self.c.post(f"/api/consultas/{cid}/contatado")
        self.assertNotIn(cid, self.alertas())

    def test_remarcar_volta_alerta(self):
        """Se a consulta for remarcada, o lembrete volta a ficar pendente"""
        cid = self.agendar(daqui(hours=12))
        self.c.post(f"/api/consultas/{cid}/contatado")
        self.c.post(f"/api/consultas/{cid}/editar", {"paciente_id": self.s["paciente"], "medico_id": self.s["medico"],
                                                     "procedimento_id": self.s["proc"], "data_hora": daqui(hours=14)})
        self.assertIn(cid, self.alertas())


class TesteEstoque(unittest.TestCase):

    def test_entrada_e_saida(self):
        """Entrada soma, saída subtrai e o estoque nunca fica negativo"""
        c = admin()
        pid = c.post("/api/produtos", {"nome": "Gaze", "quantidade": 10})[1]["id"]
        c.post(f"/api/produtos/{pid}/movimentar", {"tipo": "entrada", "quantidade": 5})
        c.post(f"/api/produtos/{pid}/movimentar", {"tipo": "saida", "quantidade": 3})
        self.assertEqual(quantidade(c, pid), 12)
        self.assertEqual(c.post(f"/api/produtos/{pid}/movimentar", {"tipo": "saida", "quantidade": 99})[0], 400)
        self.assertEqual(quantidade(c, pid), 12)

    def test_aviso_estoque_minimo(self):
        """Produto no mínimo ou abaixo fica marcado para repor"""
        c = admin()
        pid = c.post("/api/produtos", {"nome": "Algodão", "quantidade": 2, "estoque_minimo": 5})[1]["id"]
        p = next(x for x in c.get("/api/produtos")[1] if x["id"] == pid)
        self.assertTrue(p["abaixo_minimo"])

    def test_baixa_automatica(self):
        """Consulta realizada tira do estoque os produtos do procedimento"""
        c = admin()
        s = criar_cenario(c, estoque_toxina=3)
        cid = c.post("/api/consultas", {"paciente_id": s["paciente"], "medico_id": s["medico"],
                                        "procedimento_id": s["proc"], "data_hora": daqui(days=1)})[1]["id"]
        st, r = c.post(f"/api/consultas/{cid}/status", {"status": "realizada"})
        self.assertEqual(st, 200)
        self.assertEqual(quantidade(c, s["toxina"]), 2)
        self.assertEqual(quantidade(c, s["luva"]), 48)

    def test_sem_estoque_nao_conclui(self):
        """Se faltar produto, a consulta não é concluída e nada é baixado"""
        c = admin()
        s = criar_cenario(c, estoque_toxina=0)
        cid = c.post("/api/consultas", {"paciente_id": s["paciente"], "medico_id": s["medico"],
                                        "procedimento_id": s["proc"], "data_hora": daqui(days=2)})[1]["id"]
        st, r = c.post(f"/api/consultas/{cid}/status", {"status": "realizada"})
        self.assertEqual(st, 400)
        self.assertIn("Estoque insuficiente", r["erro"])
        self.assertEqual(quantidade(c, s["luva"]), 50)       # luvas não foram baixadas
        status = next(x for x in c.get("/api/consultas")[1] if x["id"] == cid)["status"]
        self.assertEqual(status, "agendada")

    def test_nao_exclui_produto_em_uso(self):
        """Produto usado por um procedimento não pode ser excluído"""
        c = admin()
        s = criar_cenario(c)
        self.assertEqual(c.post(f"/api/produtos/{s['toxina']}/excluir")[0], 400)


class TesteRelatorioEHistorico(unittest.TestCase):

    def test_relatorio_do_mes(self):
        """Relatório conta consultas realizadas e canceladas do mês"""
        c = admin()
        s = criar_cenario(c)
        mes = f"{datetime.now().year + 1}-03"            # março do ano que vem
        antes = c.get(f"/api/relatorios?mes={mes}")[1]["resumo"]
        ids = [c.post("/api/consultas", {"paciente_id": s["paciente"], "medico_id": s["medico"],
                                         "procedimento_id": s["proc"], "data_hora": f"{mes}-10T{h}:00"})[1]["id"]
               for h in (10, 12, 14)]
        c.post(f"/api/consultas/{ids[0]}/status", {"status": "realizada"})
        c.post(f"/api/consultas/{ids[1]}/status", {"status": "cancelada"})
        depois = c.get(f"/api/relatorios?mes={mes}")[1]["resumo"]
        self.assertEqual(depois["total"] - antes["total"], 3)
        self.assertEqual(depois["realizadas"] - antes["realizadas"], 1)
        self.assertEqual(depois["canceladas"] - antes["canceladas"], 1)

    def test_historico_registra_quem_fez(self):
        """O histórico registra quem agendou a consulta"""
        a = admin()
        a.post("/api/usuarios", {"nome": "Rita Hist", "login": "ritahist", "senha": "abc123"})
        r = Cliente()
        r.entrar("ritahist", "abc123")
        s = criar_cenario(r)
        r.post("/api/consultas", {"paciente_id": s["paciente"], "medico_id": s["medico"],
                                  "procedimento_id": s["proc"], "data_hora": daqui(days=9)})
        acoes = a.get("/api/auditoria?busca=Rita%20Hist")[1]
        self.assertTrue(any(x["acao"] == "Agendou consulta" and x["usuario_nome"] == "Rita Hist" for x in acoes))


class TestePagamentos(unittest.TestCase):

    def setUp(self):
        self.c = admin()
        self.s = criar_cenario(self.c)          # Botox custa R$ 1.200,00

    def agendar(self, **extra):
        dados = {"paciente_id": self.s["paciente"], "medico_id": self.s["medico"],
                 "procedimento_id": self.s["proc"], "data_hora": daqui(days=10 + len(extra), hours=_contador[0])}
        dados.update(extra)
        _contador[0] += 1
        return self.c.post("/api/consultas", dados)[1]["id"]

    def consulta(self, cid):
        return self.c.get(f"/api/consultas/{cid}")[1]

    def test_valor_vem_do_procedimento(self):
        """O valor da consulta é o preço do procedimento, se não for informado"""
        self.assertEqual(self.consulta(self.agendar())["valor"], 1200.0)

    def test_valor_com_desconto(self):
        """Dá para agendar com outro valor (ex.: desconto), aceitando vírgula"""
        self.assertEqual(self.consulta(self.agendar(valor="1.080,50".replace(".", "")))["valor"], 1080.5)

    def test_centavos_sem_erro_de_arredondamento(self):
        """Valores com centavos somam certinho (guardados em centavos)"""
        cid = self.agendar(valor="0.30")
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "valor": "0.10"})
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "valor": "0.20"})
        c = self.consulta(cid)
        self.assertEqual((c["pago"], c["saldo"], c["situacao_pagamento"]), (0.3, 0.0, "pago"))

    def test_pagamento_dividido(self):
        """Pagamento em duas formas: parcial e depois quitado"""
        cid = self.agendar()
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "valor": "500"})
        c = self.consulta(cid)
        self.assertEqual((c["pago"], c["saldo"], c["situacao_pagamento"]), (500.0, 700.0, "parcial"))
        st, r = self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Cartão de crédito", "parcelas": 3})
        self.assertEqual(st, 200)                      # sem valor = paga o que falta
        self.assertEqual(r["descricao"], "R$ 700,00 em Cartão de crédito (3x)")
        self.assertEqual(self.consulta(cid)["situacao_pagamento"], "pago")

    def test_nao_paga_mais_que_o_saldo(self):
        """Não aceita receber mais do que falta pagar"""
        cid = self.agendar()
        st, r = self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Dinheiro", "valor": "1500"})
        self.assertEqual(st, 400)
        self.assertIn("maior do que falta pagar", r["erro"])

    def test_forma_e_parcelas_validas(self):
        """Forma de pagamento precisa existir e parcelas vão até 12 (só no crédito)"""
        cid = self.agendar()
        self.assertEqual(self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Cheque"})[0], 400)
        self.assertEqual(self.c.post(f"/api/consultas/{cid}/pagamento",
                                     {"forma": "Cartão de crédito", "parcelas": 13})[0], 400)
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "parcelas": 5, "valor": "100"})
        self.assertEqual(self.consulta(cid)["pagamentos"][0]["parcelas"], 1)   # Pix não parcela

    def test_concluir_com_pagamento(self):
        """Ao concluir, o pagamento é registrado junto"""
        cid = self.agendar()
        st, r = self.c.post(f"/api/consultas/{cid}/status", {"status": "realizada",
                                                             "pagamento": {"forma": "Cartão de débito"}})
        self.assertEqual(st, 200)
        c = self.consulta(cid)
        self.assertEqual((c["status"], c["situacao_pagamento"]), ("realizada", "pago"))

    def test_pagamento_invalido_nao_conclui(self):
        """Se o pagamento tiver erro, a consulta não é concluída e o estoque não baixa"""
        cid = self.agendar()
        luvas_antes = quantidade(self.c, self.s["luva"])
        st, _ = self.c.post(f"/api/consultas/{cid}/status", {"status": "realizada",
                                                            "pagamento": {"forma": "Pix", "valor": "9999"}})
        self.assertEqual(st, 400)
        self.assertEqual(self.consulta(cid)["status"], "agendada")
        self.assertEqual(quantidade(self.c, self.s["luva"]), luvas_antes)

    def test_concluir_e_pagar_depois(self):
        """Concluir sem pagamento deixa o valor a receber"""
        cid = self.agendar()
        self.c.post(f"/api/consultas/{cid}/status", {"status": "realizada"})
        fin = self.c.get("/api/financeiro")[1]
        self.assertIn(cid, [c["id"] for c in fin["a_receber"]])

    def test_nao_cancela_consulta_paga(self):
        """Consulta com pagamento não pode ser cancelada sem estorno"""
        cid = self.agendar()
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "valor": "100"})
        self.assertEqual(self.c.post(f"/api/consultas/{cid}/status", {"status": "cancelada"})[0], 400)

    def test_estorno(self):
        """Estorno (só administrador) devolve o valor para 'a receber' e fica no histórico"""
        cid = self.agendar()
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "valor": "300"})
        pid = self.consulta(cid)["pagamentos"][0]["id"]
        self.c.post("/api/usuarios", {"nome": "Recep Est", "login": "recepest", "senha": "abc123"})
        r = Cliente()
        r.entrar("recepest", "abc123")
        self.assertEqual(r.post(f"/api/pagamentos/{pid}/estornar")[0], 403)
        self.assertEqual(self.c.post(f"/api/pagamentos/{pid}/estornar", {"motivo": "teste"})[0], 200)
        c = self.consulta(cid)
        self.assertEqual((c["pago"], c["pagamentos"][0]["estornado"]), (0.0, 1))
        self.assertEqual(self.c.post(f"/api/consultas/{cid}/status", {"status": "cancelada"})[0], 200)

    def test_nao_baixa_valor_abaixo_do_pago(self):
        """Editar a consulta não deixa o valor ficar menor que o já pago"""
        cid = self.agendar()
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "valor": "800"})
        c = self.consulta(cid)
        st, _ = self.c.post(f"/api/consultas/{cid}/editar", {"paciente_id": c["paciente_id"], "medico_id": c["medico_id"],
                                                            "procedimento_id": c["procedimento_id"],
                                                            "data_hora": c["data_hora"], "valor": "500"})
        self.assertEqual(st, 400)

    def test_relatorio_financeiro(self):
        """O financeiro soma o recebido no mês e separa por forma de pagamento"""
        antes = self.c.get("/api/financeiro")[1]
        cid = self.agendar()
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Pix", "valor": "200"})
        self.c.post(f"/api/consultas/{cid}/pagamento", {"forma": "Dinheiro", "valor": "50.50"})
        depois = self.c.get("/api/financeiro")[1]
        self.assertAlmostEqual(depois["resumo"]["recebido_hoje"] - antes["resumo"]["recebido_hoje"], 250.5)
        formas = {x["forma"]: x["total"] for x in depois["por_forma"]}
        self.assertIn("Pix", formas)
        self.assertIn("Dinheiro", formas)


class TesteBackup(unittest.TestCase):

    def test_backup_cria_copia(self):
        """O backup cria uma cópia do banco na pasta backups"""
        nome = servidor.fazer_backup()
        self.assertTrue(os.path.isfile(os.path.join(servidor.pasta_backups(), nome)))

    def test_backup_guarda_so_as_ultimas(self):
        """O backup apaga as cópias mais antigas além do limite"""
        pasta = servidor.pasta_backups()
        os.makedirs(pasta, exist_ok=True)
        for dia in range(1, 6):                          # 5 cópias antigas de mentira
            open(os.path.join(pasta, f"clinica-2020-01-0{dia}_0800.db"), "w").close()
        limite_original = servidor.BACKUPS_GUARDADOS
        servidor.BACKUPS_GUARDADOS = 3
        try:
            servidor.fazer_backup()
        finally:
            servidor.BACKUPS_GUARDADOS = limite_original
        nomes = [b["nome"] for b in servidor.listar_arquivos_backup()]
        self.assertEqual(len(nomes), 3)
        self.assertNotIn("clinica-2020-01-01_0800.db", nomes)   # a mais antiga foi apagada


if __name__ == "__main__":
    print("Rodando os testes do sistema (com um banco de dados temporário)...\n")
    unittest.main(verbosity=2)
