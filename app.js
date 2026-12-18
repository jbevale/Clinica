/* ==========================================================================
   Clínica de Estética - lógica da tela (roda no navegador)

   Organização:
     1. Ícones e utilitários
     2. Janela (modal) e avisos
     3. Navegação entre páginas
     4. Início
     5. Agenda (consultas)
     6. Lembretes 24h
     7. Pacientes
     8. Estoque
     9. Médicos e procedimentos
    10. Relatórios
    11. Usuários, minha senha e histórico (auditoria)
    12. Inicialização e atualização automática
   ========================================================================== */

// ===========================================================================
// 1. Ícones e utilitários
// ===========================================================================
// Nome que aparece na mensagem de lembrete do WhatsApp. Troque pelo nome da clínica.
const NOME_CLINICA = "Clínica de Estética";

const ICONES = {
  dinheiro: '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 12h.01M18 12h.01"/>',
  whatsapp: '<path d="M3 21l1.65-4.65A8.5 8.5 0 1 1 7.6 19.4z"/><path d="M9 8.5c0 3.5 3 6.5 6.5 6.5l1-1.5-2-1-1 .8a5 5 0 0 1-2.8-2.8l.8-1-1-2z"/>',
  editar: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 1 1 3 3L7 19l-4 1 1-4z"/>',
  lixo: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6"/>',
  ok: '<path d="M20 6 9 17l-5-5"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  mais: '<path d="M12 5v14M5 12h14"/>',
  menos: '<path d="M5 12h14"/>',
  relogio: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  lista: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  calendario: '<rect x="3" y="4" width="18" height="17" rx="3"/><path d="M8 2v4M16 2v4M3 10h18"/>',
  sino: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10 21a2 2 0 0 0 4 0"/>',
  caixa: '<path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>',
  pessoas: '<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0M17 4a4 4 0 0 1 0 8M22 21a7 7 0 0 0-4-6.3"/>',
  telefone: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>',
  chave: '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l3 3M14 9l2 2"/>',
  cadeado: '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
  grafico: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
};
const ic = (nome) => `<svg class="ic" viewBox="0 0 24 24">${ICONES[nome] || ""}</svg>`;

async function api(metodo, url, dados) {
  const opcoes = { method: metodo, headers: { "Content-Type": "application/json" } };
  if (dados !== undefined) opcoes.body = JSON.stringify(dados);
  const resp = await fetch(url, opcoes);
  if (resp.status === 401) {              // sessão expirou ou não está logado
    window.location.href = "/login.html";
    throw new Error("Sessão expirada. Entre novamente.");
  }
  const json = await resp.json();
  if (!resp.ok) throw new Error(json.erro || "Erro desconhecido");
  return json;
}

function esc(t) {  // evita que textos digitados quebrem o HTML
  return String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function formatarCpf(c) {  // 12345678909 -> 123.456.789-09
  const d = String(c ?? "").replace(/\D/g, "").slice(0, 11);
  return d.replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2");
}

function formatarTelefone(t) {  // 11987654321 -> (11) 98765-4321
  const d = String(t ?? "").replace(/\D/g, "").slice(0, 11);
  if (d.length <= 2) return d;
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

const DIAS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

function paraData(iso) { return new Date(iso.length === 10 ? iso + "T00:00" : iso); }
function isoDia(d) { return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; }
function isoAgora() { const d = new Date(); return `${isoDia(d)}T${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; }
function hora(iso) { return iso.slice(11, 16); }
function dataCurta(iso) { const [a, m, d] = iso.slice(0, 10).split("-"); return `${d}/${m}/${a}`; }
function dataHoraBR(iso) { return `${dataCurta(iso)} ${hora(iso)}`; }
function dataExtenso(iso) { const d = paraData(iso); return `${DIAS[d.getDay()]}, ${d.getDate()} de ${MESES[d.getMonth()]}`; }
const BRL = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
function dinheiro(v) { return BRL.format(v || 0); }   // 1200.5 -> "R$ 1.200,50"

/** Etiqueta da situação do pagamento de uma consulta */
function etiquetaPagamento(c) {
  if (c.status === "cancelada" || c.situacao_pagamento === "sem_valor") return "";
  if (c.situacao_pagamento === "pago") return '<span class="etiqueta realizada">Pago</span>';
  if (c.status === "agendada") return c.pago > 0 ? `<span class="etiqueta agendada">Sinal de ${dinheiro(c.pago)}</span>` : "";
  if (c.situacao_pagamento === "parcial") return `<span class="etiqueta repor">Falta ${dinheiro(c.saldo)}</span>`;
  return '<span class="etiqueta pendente">A receber</span>';
}

function num(n) { return Number(n).toLocaleString("pt-BR", { maximumFractionDigits: 2 }); }
function iniciais(nome) { return nome.split(" ").filter(Boolean).slice(0, 2).map(p => p[0].toUpperCase()).join(""); }

function quandoFalta(iso) {  // "em 3 h", "amanhã às 14:00"
  const min = Math.round((paraData(iso) - new Date()) / 60000);
  if (min < 60) return `em ${Math.max(min, 0)} min`;
  if (isoDia(paraData(iso)) === isoDia(new Date())) return `hoje às ${hora(iso)}`;
  return `amanhã às ${hora(iso)}`;
}

function vazio(texto, icone = "lista") {
  return `<div class="vazio">${ic(icone)}<div>${texto}</div></div>`;
}

function etiqueta(status) {
  const nomes = { agendada: "Agendada", realizada: "Realizada", cancelada: "Cancelada" };
  return `<span class="etiqueta ${status}">${nomes[status] || status}</span>`;
}

function tabela(colunas, linhas, msgVazio) {
  if (!linhas.length) return vazio(msgVazio || "Nada por aqui ainda.");
  return `<table><thead><tr>${colunas.map(c => `<th class="${c.classe || ""}">${c.t ?? c}</th>`).join("")}</tr></thead>
          <tbody>${linhas.join("")}</tbody></table>`;
}

function botaoIcone(icone, titulo, acao, classe = "") {
  return `<button type="button" class="icone-btn ${classe}" title="${titulo}" onclick="${acao}">${ic(icone)}</button>`;
}

function opcoes(lista, rotulo, selecionado, primeira = "Selecione...") {
  return `<option value="">${primeira}</option>` + lista.map(x =>
    `<option value="${x.id}" ${String(x.id) === String(selecionado) ? "selected" : ""}>${esc(rotulo(x))}</option>`).join("");
}

// ===========================================================================
// 2. Janela (modal) e avisos
// ===========================================================================
function aviso(texto, erro = false) {
  const el = document.createElement("div");
  el.className = "aviso " + (erro ? "erro" : "ok");
  el.innerHTML = ic(erro ? "x" : "check") + `<span>${esc(texto)}</span>`;
  document.getElementById("avisos").appendChild(el);
  setTimeout(() => el.remove(), erro ? 6000 : 3500);
}

let modalAberto = false;

/**
 * Abre a janela com um formulário.
 *   titulo, corpo (HTML), botao (texto), classeBotao, largo,
 *   aoSalvar(dados, form): função chamada ao confirmar. Se der erro, a mensagem
 *   aparece dentro da janela e ela continua aberta.
 */
function abrirModal({ titulo, corpo, botao = "Salvar", classeBotao = "primario", largo = false, aoSalvar, soFechar = false }) {
  document.getElementById("modalTitulo").textContent = titulo;
  document.getElementById("modalCorpo").innerHTML = corpo;
  document.getElementById("modal").classList.toggle("largo", largo);
  const erro = document.getElementById("modalErro");
  erro.classList.remove("visivel");
  document.getElementById("modalRodape").innerHTML = soFechar
    ? `<button type="button" class="btn" onclick="fecharModal()">Fechar</button>`
    : `<button type="button" class="btn" onclick="fecharModal()">Cancelar</button>
       <button type="submit" class="btn ${classeBotao}" id="modalBotao">${botao}</button>`;

  const form = document.getElementById("modal");
  form.onsubmit = async ev => {
    ev.preventDefault();
    if (!aoSalvar) return fecharModal();
    const b = document.getElementById("modalBotao");
    b.disabled = true;
    erro.classList.remove("visivel");
    try {
      const dados = Object.fromEntries(new FormData(form).entries());
      await aoSalvar(dados, form);
      fecharModal();
    } catch (e) {
      erro.textContent = e.message;
      erro.classList.add("visivel");
    } finally {
      b.disabled = false;
    }
  };
  document.getElementById("fundoModal").classList.add("aberto");
  modalAberto = true;
  setTimeout(() => form.querySelector("input:not([type=hidden]), select, textarea")?.focus(), 50);
}

function fecharModal() {
  document.getElementById("fundoModal").classList.remove("aberto");
  modalAberto = false;
}

/** Pergunta "tem certeza?" com uma janela bonita em vez do confirm() do navegador. */
function confirmar(titulo, mensagem, botao, acao, classe = "perigo") {
  abrirModal({ titulo, corpo: `<p style="margin:0;line-height:1.6">${mensagem}</p>`, botao, classeBotao: classe, aoSalvar: acao });
}

document.getElementById("fundoModal").addEventListener("mousedown", ev => { if (ev.target.id === "fundoModal") fecharModal(); });
document.addEventListener("keydown", ev => { if (ev.key === "Escape" && modalAberto) fecharModal(); });

// ===========================================================================
// 3. Navegação entre páginas
// ===========================================================================
const PAGINAS = {
  inicio:     { titulo: "Início", carregar: () => carregarInicio() },
  agenda:     { titulo: "Agenda", carregar: () => carregarAgenda() },
  lembretes:  { titulo: "Lembretes 24h", carregar: () => carregarLembretes() },
  pacientes:  { titulo: "Pacientes", carregar: () => carregarPacientes() },
  estoque:    { titulo: "Estoque", carregar: () => carregarEstoque() },
  cadastros:  { titulo: "Médicos e procedimentos", carregar: () => carregarCadastros() },
  financeiro: { titulo: "Financeiro", carregar: () => carregarFinanceiro() },
  relatorios: { titulo: "Relatórios", carregar: () => carregarRelatorio() },
  usuarios:   { titulo: "Usuários", carregar: () => carregarUsuarios() },
  historico:  { titulo: "Histórico de ações", carregar: () => carregarHistorico() },
};
let paginaAtual = "inicio";

function irPara(nome) {
  paginaAtual = nome;
  document.querySelectorAll("#menu button").forEach(b => b.classList.toggle("ativo", b.dataset.pagina === nome));
  document.querySelectorAll(".pagina").forEach(s => s.classList.toggle("ativa", s.id === "pg-" + nome));
  document.getElementById("tituloPagina").textContent = PAGINAS[nome].titulo;
  document.getElementById("subPagina").textContent = "";
  PAGINAS[nome].carregar().catch(e => aviso(e.message, true));
  window.scrollTo(0, 0);
}
document.querySelectorAll("#menu button").forEach(b => b.onclick = () => irPara(b.dataset.pagina));

function subtitulo(t) { document.getElementById("subPagina").textContent = t; }

// Listas usadas em vários lugares (atualizadas pelo carregarBase)
let eu = null, medicos = [], procedimentos = [], pacientes = [], produtos = [], alertas = [];
let FORMAS = { formas: [], max_parcelas: 12 };   // formas de pagamento (vêm do servidor)

async function carregarBase() {
  [medicos, procedimentos, pacientes, produtos] = await Promise.all([
    api("GET", "/api/medicos"), api("GET", "/api/procedimentos"),
    api("GET", "/api/pacientes"), api("GET", "/api/produtos"),
  ]);
  atualizarContadorEstoque();
}

// ===========================================================================
// 4. Início
// ===========================================================================
async function carregarInicio() {
  const hoje = isoDia(new Date());
  subtitulo(dataExtenso(hoje).replace(/^./, c => c.toUpperCase()));
  const [consultas, fin] = await Promise.all([api("GET", `/api/consultas?data=${hoje}`), api("GET", "/api/financeiro"), carregarBase(), carregarAlertas()]);
  const ativas = consultas.filter(c => c.status !== "cancelada");
  const feitas = consultas.filter(c => c.status === "realizada").length;
  const repor = produtos.filter(p => p.abaixo_minimo);

  document.getElementById("numerosInicio").innerHTML = `
    <div class="numero clicavel" onclick="irPara('agenda')"><div class="icone">${ic("calendario")}</div>
      <div><small>Consultas hoje</small><b>${ativas.length}</b><span class="detalhe">${feitas} realizada(s)</span></div></div>
    <div class="numero clicavel" onclick="irPara('lembretes')"><div class="icone ${alertas.length ? "vermelho" : "verde"}">${ic("sino")}</div>
      <div><small>Lembretes pendentes</small><b>${alertas.length}</b><span class="detalhe">${alertas.length ? "pacientes para avisar" : "tudo em dia"}</span></div></div>
    <div class="numero clicavel" onclick="irPara('estoque')"><div class="icone ${repor.length ? "laranja" : "verde"}">${ic("caixa")}</div>
      <div><small>Produtos para repor</small><b>${repor.length}</b><span class="detalhe">de ${produtos.length} produto(s)</span></div></div>
    <div class="numero clicavel" onclick="irPara('financeiro')"><div class="icone verde">${ic("dinheiro")}</div>
      <div><small>Recebido hoje</small><b class="valor-grande">${dinheiro(fin.resumo.recebido_hoje)}</b><span class="detalhe">${fin.resumo.a_receber > 0 ? dinheiro(fin.resumo.a_receber) + " a receber" : "nada pendente"}</span></div></div>`;

  document.getElementById("agendaHoje").innerHTML = consultas.length
    ? `<div class="lista">${consultas.map(c => `
        <div class="item">
          <div class="hora">${hora(c.data_hora)}<small>${c.duracao_min} min</small></div>
          <div class="item-info"><b>${esc(c.paciente)}</b><span>${esc(c.procedimento)} · ${esc(c.medico)}${c.valor ? " · " + dinheiro(c.valor) : ""}</span></div>
          ${etiquetaPagamento(c)} ${etiqueta(c.status)}
          <div class="acoes">${c.status === "agendada" ? botaoIcone("ok", "Concluir atendimento", `concluirConsulta(${c.id})`, "verde") : ""}
            ${c.status !== "cancelada" && c.saldo > 0 && c.status === "realizada" ? botaoIcone("dinheiro", "Receber pagamento", `modalPagamento(${c.id})`, "verde") : ""}
            ${botaoIcone("lista", "Detalhes", `detalhesConsulta(${c.id})`)}</div>
        </div>`).join("")}</div>`
    : vazio("Nenhuma consulta marcada para hoje.", "calendario");

  document.getElementById("lembretesInicio").innerHTML = alertas.length
    ? `<div class="lista">${alertas.slice(0, 4).map(c => `
        <div class="item"><div class="item-info"><b>${esc(c.paciente)}</b>
          <span>${quandoFalta(c.data_hora)} · ${esc(c.telefone ? formatarTelefone(c.telefone) : "sem telefone")}</span></div>
          ${c.telefone ? botaoIcone("whatsapp", "Lembrete por WhatsApp", `abrirWhatsApp(${c.id})`, "zap") : ""}
          ${botaoIcone("ok", "Já contatei", `marcarContatado(${c.id})`, "verde")}</div>`).join("")}</div>`
    : vazio("Nenhum paciente para contatar agora.", "check");

  document.getElementById("estoqueInicio").innerHTML = repor.length
    ? `<div class="lista">${repor.slice(0, 5).map(p => `
        <div class="item"><div class="item-info"><b>${esc(p.nome)}</b>
          <span>tem ${num(p.quantidade)} ${esc(p.unidade)} · mínimo ${num(p.estoque_minimo)}</span></div>
          ${botaoIcone("mais", "Registrar entrada", `modalMovimento(${p.id}, 'entrada')`)}</div>`).join("")}</div>`
    : vazio("Estoque em dia.", "caixa");
}

// ===========================================================================
// 5. Agenda (consultas)
// ===========================================================================
// A agenda tem 3 modos de ver:
//   "semana"   = grade com os dias da semana e os horários (padrão)
//   "dia"      = lista de um dia
//   "proximas" = lista de tudo de agora em diante
let modoAgenda = "semana";
const filtroData = document.getElementById("filtroData");
filtroData.value = isoDia(new Date());

function mudarModo(modo) {
  modoAgenda = modo;
  carregarAgenda();
}

/** ◀ Hoje ▶ : anda um dia na lista ou uma semana na grade */
function mudarDia(delta) {
  if (modoAgenda === "proximas") modoAgenda = "dia";
  const d = delta === 0 ? new Date() : paraData(filtroData.value || isoDia(new Date()));
  if (delta) d.setDate(d.getDate() + delta * (modoAgenda === "semana" ? 7 : 1));
  filtroData.value = isoDia(d);
  carregarAgenda();
}
filtroData.onchange = () => { if (modoAgenda === "proximas") modoAgenda = "dia"; carregarAgenda(); };
document.getElementById("filtroMedico").onchange = () => carregarAgenda();
document.getElementById("filtroStatus").onchange = () => carregarAgenda();

function inicioDaSemana(iso) {  // segunda-feira da semana da data
  const d = paraData(iso);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
  return d;
}

async function carregarAgenda() {
  await carregarBase();
  const selMed = document.getElementById("filtroMedico");
  const medSel = selMed.value;
  selMed.innerHTML = opcoes(medicos, m => m.nome, medSel, "Todos os médicos");
  document.querySelectorAll("#modosAgenda button").forEach(b => b.classList.toggle("ativo", b.dataset.modo === modoAgenda));
  document.getElementById("navAgenda").style.visibility = modoAgenda === "proximas" ? "hidden" : "";

  const p = new URLSearchParams({ medico_id: medSel, status: document.getElementById("filtroStatus").value });
  if (modoAgenda === "semana") {
    const ini = inicioDaSemana(filtroData.value);
    const fim = new Date(ini); fim.setDate(fim.getDate() + 7);
    p.set("de", isoDia(ini) + "T00:00");
    p.set("ate", isoDia(fim) + "T00:00");
    let lista = await api("GET", "/api/consultas?" + p);
    // na grade, canceladas só aparecem se o filtro pedir (o horário delas está livre)
    if (!p.get("status")) lista = lista.filter(c => c.status !== "cancelada");
    return desenharSemana(ini, lista);
  }

  if (modoAgenda === "dia") p.set("data", filtroData.value);
  else p.set("a_partir", isoAgora());
  const lista = await api("GET", "/api/consultas?" + p);

  subtitulo(modoAgenda === "dia"
    ? `${dataExtenso(filtroData.value).replace(/^./, c => c.toUpperCase())} · ${lista.length} consulta(s)`
    : `Próximas consultas · ${lista.length}`);

  document.getElementById("tabelaConsultas").innerHTML = `<div class="tabela-wrap">${tabela(
    [modoAgenda === "dia" ? "Horário" : "Data e hora", "Paciente", "Procedimento", "Status", "Valor", "Lembrete 24h", { t: "", classe: "num" }],
    lista.map(c => `
      <tr class="${c.status === "cancelada" ? "apagada" : ""}">
        <td><b>${modoAgenda === "dia" ? hora(c.data_hora) : dataHoraBR(c.data_hora)}</b><br><small>${c.duracao_min} min</small></td>
        <td><span class="nome">${esc(c.paciente)}</span><br><small>${c.telefone ? esc(formatarTelefone(c.telefone)) : "sem telefone"}${c.cpf ? " · CPF " + formatarCpf(c.cpf) : ""}</small>
            ${c.observacao ? `<br><small>📝 ${esc(c.observacao)}</small>` : ""}</td>
        <td>${esc(c.procedimento)}<br><small>${esc(c.medico)}</small></td>
        <td>${etiqueta(c.status)}<br><small>por ${esc(c.criado_por_nome || "—")}</small></td>
        <td style="white-space:nowrap">${c.valor ? `<b>${dinheiro(c.valor)}</b>` : '<span class="mudo">—</span>'}<br>${etiquetaPagamento(c)}</td>
        <td>${c.status !== "agendada" ? '<span class="mudo">—</span>' : c.contatado ? '<span class="etiqueta realizada">Feito</span>' : '<span class="mudo">Pendente</span>'}</td>
        <td><div class="acoes">${c.status === "agendada" ? `
          ${c.telefone ? botaoIcone("whatsapp", "Lembrete por WhatsApp", `abrirWhatsApp(${c.id})`, "zap") : ""}
          ${botaoIcone("ok", "Concluir atendimento", `concluirConsulta(${c.id})`, "verde")}
          ${botaoIcone("editar", "Editar", `modalConsulta(${c.id})`)}
          ${botaoIcone("x", "Cancelar consulta", `cancelarConsulta(${c.id})`, "vermelho")}` : ""}
          ${c.status === "realizada" && c.saldo > 0 ? botaoIcone("dinheiro", "Receber pagamento", `modalPagamento(${c.id})`, "verde") : ""}
          ${botaoIcone("lista", "Detalhes e pagamentos", `detalhesConsulta(${c.id})`)}</div></td>
      </tr>`),
    modoAgenda === "dia" ? "Nenhuma consulta neste dia." : "Nenhuma consulta futura."
  )}</div>`;
  lista.forEach(c => consultasCache[c.id] = c);
}

// ---------------------------------------------------------------------------
// Grade semanal
// ---------------------------------------------------------------------------
const ALTURA_HORA = 60;   // pixels por hora na grade

/** Distribui consultas que se sobrepõem (médicos diferentes no mesmo horário)
 *  lado a lado, em "faixas", para nenhuma ficar escondida atrás da outra. */
function distribuirEmFaixas(consultas) {
  const eventos = consultas.map(c => {
    const ini = paraData(c.data_hora);
    return { c, ini: ini.getHours() * 60 + ini.getMinutes(), fim: ini.getHours() * 60 + ini.getMinutes() + c.duracao_min };
  }).sort((a, b) => a.ini - b.ini || b.fim - a.fim);

  let grupo = [], fimGrupo = -1;
  const fecharGrupo = () => {
    const faixas = [];
    grupo.forEach(e => {
      let f = faixas.findIndex(fimFaixa => fimFaixa <= e.ini);
      if (f === -1) { f = faixas.length; faixas.push(0); }
      faixas[f] = e.fim; e.faixa = f;
    });
    grupo.forEach(e => e.totalFaixas = faixas.length);
    grupo = [];
  };
  eventos.forEach(e => {
    if (e.ini >= fimGrupo && grupo.length) fecharGrupo();
    grupo.push(e); fimGrupo = Math.max(fimGrupo, e.fim);
  });
  if (grupo.length) fecharGrupo();
  return eventos;
}

function desenharSemana(segunda, lista) {
  lista.forEach(c => consultasCache[c.id] = c);
  const dias = [];
  for (let i = 0; i < 7; i++) { const d = new Date(segunda); d.setDate(d.getDate() + i); dias.push(d); }
  // domingo só aparece se tiver consulta nele
  const visiveis = dias.filter((d, i) => i < 6 || lista.some(c => c.data_hora.startsWith(isoDia(d))));

  // horário da grade: das 8h às 19h, ou mais se tiver consulta fora disso
  let horaIni = 8, horaFim = 19;
  lista.forEach(c => {
    const d = paraData(c.data_hora);
    horaIni = Math.min(horaIni, d.getHours());
    horaFim = Math.max(horaFim, Math.ceil(d.getHours() + (d.getMinutes() + c.duracao_min) / 60));
  });
  horaFim = Math.min(horaFim, 24);
  const altura = (horaFim - horaIni) * ALTURA_HORA;
  const hoje = isoDia(new Date());
  const agora = new Date();

  const sabado = dias[5];
  subtitulo(`Semana de ${segunda.getDate()}/${segunda.getMonth() + 1} a ${sabado.getDate()}/${sabado.getMonth() + 1} · ${lista.length} consulta(s)`);

  const cabecalho = visiveis.map(d => {
    const iso = isoDia(d);
    const qtd = lista.filter(c => c.data_hora.startsWith(iso)).length;
    return `<div class="sem-dia ${iso === hoje ? "hoje" : ""}">
      <small>${DIAS[d.getDay()].slice(0, 3)}</small><b>${d.getDate()}</b>
      <span>${qtd ? qtd + " consulta" + (qtd > 1 ? "s" : "") : "livre"}</span></div>`;
  }).join("");

  const horas = [];
  for (let h = horaIni; h < horaFim; h++) horas.push(`<div class="sem-hora" style="height:${ALTURA_HORA}px">${String(h).padStart(2, "0")}:00</div>`);

  const colunas = visiveis.map(d => {
    const iso = isoDia(d);
    const doDia = distribuirEmFaixas(lista.filter(c => c.data_hora.startsWith(iso)));
    const blocos = doDia.map(e => {
      const c = e.c;
      const topo = (e.ini - horaIni * 60) / 60 * ALTURA_HORA;
      const alt = Math.max(c.duracao_min / 60 * ALTURA_HORA - 3, 24);
      const largura = 100 / e.totalFaixas;
      const pequeno = alt < 48;
      return `<div class="sem-bloco ${c.status} ${c.status === "realizada" && c.saldo > 0 ? "areceber" : ""} ${c.status === "agendada" && !c.contatado && paraData(c.data_hora) - agora < 864e5 && paraData(c.data_hora) > agora ? "avisar" : ""}"
          style="top:${topo}px;height:${alt}px;left:calc(${e.faixa * largura}% + 2px);width:calc(${largura}% - 4px)"
          title="${esc(`${hora(c.data_hora)} · ${c.paciente}\n${c.procedimento} (${c.duracao_min} min)\n${c.medico}`)}"
          onclick="event.stopPropagation(); detalhesConsulta(${c.id})">
          <b>${hora(c.data_hora)} ${esc(c.paciente.split(" ")[0])}${pequeno ? ` <span style="font-weight:400">· ${esc(c.procedimento)}</span>` : ""}</b>
          ${pequeno ? "" : `<span>${esc(c.procedimento)}</span><span class="medico">${esc(c.medico)}</span>`}
        </div>`;
    }).join("");
    let linhaAgora = "";
    if (iso === hoje && agora.getHours() >= horaIni && agora.getHours() < horaFim) {
      linhaAgora = `<div class="sem-agora" style="top:${((agora.getHours() - horaIni) * 60 + agora.getMinutes()) / 60 * ALTURA_HORA}px"></div>`;
    }
    return `<div class="sem-coluna ${iso === hoje ? "hoje" : ""}" style="height:${altura}px" data-dia="${iso}" data-hora-ini="${horaIni}"
              onclick="cliqueNaGrade(event, this)">${blocos}${linhaAgora}</div>`;
  }).join("");

  document.getElementById("tabelaConsultas").innerHTML = `
    <div class="semana" style="--colunas:${visiveis.length}">
      <div class="sem-canto"></div>${cabecalho}
      <div class="sem-horas">${horas.join("")}</div>${colunas}
    </div>
    <div class="sem-legenda">
      <span><i class="agendada"></i> Agendada</span><span><i class="avisar"></i> Agendada, falta avisar (24h)</span>
      <span><i class="realizada"></i> Realizada</span><span><i class="areceber"></i> Realizada, a receber</span>
      <span class="mudo">Clique num horário vazio para agendar, ou numa consulta para ver as opções.</span>
    </div>`;
}

/** Clicou num espaço vazio da grade: abre "Nova consulta" já com dia e hora */
function cliqueNaGrade(ev, coluna) {
  const y = ev.clientY - coluna.getBoundingClientRect().top;
  const minutos = Math.floor((y / ALTURA_HORA) * 2) * 30 + Number(coluna.dataset.horaIni) * 60;  // arredonda para :00 ou :30
  const dataHora = `${coluna.dataset.dia}T${String(Math.floor(minutos / 60)).padStart(2, "0")}:${String(minutos % 60).padStart(2, "0")}`;
  if (paraData(dataHora) < new Date()) return aviso("Esse horário já passou.", true);
  modalConsulta(undefined, undefined, dataHora);
}

/** Clicou numa consulta (grade, lista ou financeiro): mostra detalhes, valores e ações */
async function detalhesConsulta(id) {
  const c = await buscarConsulta(id);
  const agendada = c.status === "agendada";
  const podeReceber = c.status !== "cancelada" && c.saldo > 0;
  abrirModal({
    titulo: `${c.paciente}`, soFechar: true, largo: c.pagamentos.length > 0,
    corpo: `
      <div style="display:flex;gap:10px;align-items:center;margin-bottom:14px;flex-wrap:wrap">${etiqueta(c.status)}
        ${agendada ? (c.contatado ? '<span class="etiqueta realizada">Lembrete feito</span>' : '<span class="etiqueta pendente">Lembrete pendente</span>') : ""}
        ${etiquetaPagamento(c)}</div>
      <dl class="detalhes">
        <dt>Quando</dt><dd>${dataExtenso(c.data_hora)}, ${hora(c.data_hora)} (${c.duracao_min} min)</dd>
        <dt>Procedimento</dt><dd>${esc(c.procedimento)}</dd>
        <dt>Médico</dt><dd>${esc(c.medico)}</dd>
        <dt>Telefone</dt><dd>${c.telefone ? esc(formatarTelefone(c.telefone)) : '<span class="mudo">não cadastrado</span>'}</dd>
        <dt>CPF</dt><dd>${c.cpf ? formatarCpf(c.cpf) : '<span class="mudo">não informado</span>'}</dd>
        <dt>Endereço</dt><dd>${esc(c.endereco)}</dd>
        ${c.observacao ? `<dt>Observação</dt><dd>${esc(c.observacao)}</dd>` : ""}
        <dt>Agendado por</dt><dd>${esc(c.criado_por_nome || "—")}</dd>
      </dl>
      <div class="caixa-valores">
        <div><small>Valor</small><b>${dinheiro(c.valor)}</b></div>
        <div><small>Pago</small><b class="verde">${dinheiro(c.pago)}</b></div>
        <div><small>Falta pagar</small><b class="${c.saldo > 0 ? "vermelho" : ""}">${dinheiro(c.saldo)}</b></div>
      </div>
      ${c.pagamentos.length ? `<div class="tabela-wrap" style="margin-top:6px">${tabela(["Data", "Forma", { t: "Valor", classe: "num" }, "Recebido por", ""],
        c.pagamentos.map(pg => `<tr class="${pg.estornado ? "apagada" : ""}">
          <td>${dataHoraBR(pg.data_hora)}</td><td><span class="nome">${esc(pg.forma)}</span>${pg.parcelas > 1 ? ` <small>${pg.parcelas}x de ${dinheiro(pg.valor / pg.parcelas)}</small>` : ""}${pg.estornado ? ' <span class="etiqueta cancelada">Estornado</span>' : ""}</td>
          <td class="num"><b>${dinheiro(pg.valor)}</b></td><td><small>${esc(pg.recebido_por || "—")}</small></td>
          <td><div class="acoes">${eu.admin && !pg.estornado ? botaoIcone("x", "Estornar pagamento", `estornarPagamento(${pg.id}, ${c.id})`, "vermelho") : ""}</div></td></tr>`))}</div>` : ""}
      <div class="detalhes-acoes" ${!podeReceber && !agendada ? "hidden" : ""}>
        ${podeReceber ? `<button type="button" class="btn verde" onclick="modalPagamento(${c.id})">${ic("dinheiro")} Receber pagamento</button>` : ""}
        ${agendada ? `
          ${c.telefone ? `<button type="button" class="btn whatsapp" onclick="abrirWhatsApp(${c.id})">${ic("whatsapp")} WhatsApp</button>` : ""}
          ${!c.contatado ? `<button type="button" class="btn" onclick="fecharModal(); marcarContatado(${c.id})">${ic("ok")} Já contatei</button>` : ""}
          <button type="button" class="btn ${podeReceber ? "" : "verde"}" onclick="concluirConsulta(${c.id})">${ic("check")} Realizada</button>
          <button type="button" class="btn" onclick="modalConsulta(${c.id})">${ic("editar")} Editar</button>
          <button type="button" class="btn" onclick="cancelarConsulta(${c.id})">${ic("x")} Cancelar</button>` : ""}
      </div>`,
  });
}

let consultasCache = {};
/** Busca uma consulta no servidor, com os pagamentos dela */
async function buscarConsulta(id) {
  const c = await api("GET", `/api/consultas/${id}`);
  consultasCache[id] = c;
  return c;
}

async function modalConsulta(id, pacienteId, dataHora) {
  await carregarBase();
  const c = id ? await buscarConsulta(id) : {};
  const valorData = c.data_hora || dataHora || (modoAgenda === "dia" && filtroData.value > isoDia(new Date()) ? filtroData.value + "T09:00" : "");
  abrirModal({
    titulo: id ? "Editar consulta" : "Nova consulta",
    botao: id ? "Salvar alterações" : "Agendar",
    corpo: `
      <div class="form-grade">
        <label class="campo inteiro"><span>Paciente <em>*</em></span>
          <select name="paciente_id" required>${opcoes(pacientes, p => p.nome + (p.cpf ? " · CPF " + formatarCpf(p.cpf) : ""), c.paciente_id || pacienteId)}</select></label>
        <div class="inteiro" style="margin-top:-6px"><button type="button" class="btn pequeno" onclick="novoPacienteDaConsulta(${id || 0})">+ Cadastrar paciente novo</button></div>
        <label class="campo"><span>Médico <em>*</em></span>
          <select name="medico_id" required>${opcoes(medicos, m => m.nome + (m.especialidade ? " — " + m.especialidade : ""), c.medico_id)}</select></label>
        <label class="campo"><span>Procedimento <em>*</em></span>
          <select name="procedimento_id" id="selProcConsulta" required>${opcoes(procedimentos, p => `${p.nome} (${p.duracao_min} min${p.valor ? " · " + dinheiro(p.valor) : ""})`, c.procedimento_id)}</select></label>
        <label class="campo"><span>Data e hora <em>*</em></span>
          <input type="datetime-local" name="data_hora" value="${valorData}" min="${isoAgora()}" required></label>
        <label class="campo"><span>Valor (R$)</span>
          <input type="number" name="valor" id="valorConsulta" min="0" step="0.01" value="${id ? c.valor : ""}" placeholder="Preço do procedimento"></label>
        <p class="mudo inteiro" style="margin:-6px 0 0">O valor vem do preço do procedimento. Altere se tiver desconto ou combinação diferente.</p>
        <label class="campo inteiro"><span>Observação</span>
          <textarea name="observacao" placeholder="Opcional">${esc(c.observacao || "")}</textarea></label>
      </div>
      ${id && c.pago > 0 ? `<p class="mudo" style="margin:12px 0 0">Já foram pagos ${dinheiro(c.pago)}. O valor não pode ficar menor que isso.</p>` : ""}
      ${id && c.contatado ? '<p class="mudo" style="margin:12px 0 0">Se mudar a data ou hora, o lembrete de 24h volta a ficar pendente.</p>' : ""}`,
    aoSalvar: async dados => {
      await api("POST", id ? `/api/consultas/${id}/editar` : "/api/consultas", dados);
      aviso(id ? "Consulta atualizada." : "Consulta agendada!");
      atualizarPagina();
    },
  });
  // ao escolher o procedimento, o valor vira o preço dele (até a pessoa mudar o valor à mão)
  const campoValor = document.getElementById("valorConsulta");
  const selProc = document.getElementById("selProcConsulta");
  campoValor.oninput = () => campoValor.dataset.editado = "1";
  selProc.onchange = () => {
    const p = procedimentos.find(x => String(x.id) === selProc.value);
    if (p && !campoValor.dataset.editado) campoValor.value = p.valor ? p.valor.toFixed(2) : "";
  };
  if (!id && selProc.value) selProc.onchange();
}

function novoPacienteDaConsulta(idConsulta) {
  modalPaciente(null, novoId => modalConsulta(idConsulta || undefined, novoId));
}

/** Campos do pagamento (forma, parcelas, valor). Usado ao concluir e ao receber depois. */
function camposPagamento(saldo) {
  return `
    <div class="form-grade">
      <label class="campo"><span>Forma de pagamento <em>*</em></span>
        <select name="forma" id="formaPagamento">${FORMAS.formas.map(f => `<option>${esc(f)}</option>`).join("")}</select></label>
      <label class="campo" id="campoParcelas" hidden><span>Parcelas</span>
        <select name="parcelas" id="selParcelas"></select></label>
      <label class="campo"><span>Valor recebido (R$) <em>*</em></span>
        <input type="number" name="valor" id="valorPagamento" min="0.01" max="${saldo}" step="0.01" value="${saldo.toFixed(2)}" required></label>
      <label class="campo inteiro"><span>Observação</span><input name="observacao" placeholder="ex.: autorização do cartão, nº do comprovante"></label>
      <p class="mudo inteiro" style="margin:0">Pode receber só uma parte (ex.: metade no Pix e o resto no cartão): o que faltar fica <b>a receber</b>.</p>
    </div>`;
}

/** Mostra as parcelas só no cartão de crédito, com o valor de cada uma */
function ligarCamposPagamento() {
  const forma = document.getElementById("formaPagamento");
  const parcelas = document.getElementById("selParcelas");
  const valor = document.getElementById("valorPagamento");
  const atualizar = () => {
    const credito = forma.value === "Cartão de crédito";
    document.getElementById("campoParcelas").hidden = !credito;
    const escolhida = parcelas.value || "1";
    const v = Number(valor.value) || 0;
    parcelas.innerHTML = Array.from({ length: FORMAS.max_parcelas }, (_, i) => i + 1)
      .map(n => `<option value="${n}">${n}x de ${dinheiro(v / n)}${n === 1 ? " (à vista)" : ""}</option>`).join("");
    parcelas.value = escolhida;
  };
  forma.onchange = atualizar;
  valor.oninput = atualizar;
  atualizar();
}

/** Receber pagamento de uma consulta (antes, no dia ou depois) */
async function modalPagamento(id) {
  const c = await buscarConsulta(id);
  abrirModal({
    titulo: "Receber pagamento", botao: "Confirmar recebimento", classeBotao: "verde",
    corpo: `
      <p style="margin:0 0 6px"><b>${esc(c.paciente)}</b> · ${esc(c.procedimento)} · ${dataHoraBR(c.data_hora)}</p>
      <div class="caixa-valores">
        <div><small>Valor</small><b>${dinheiro(c.valor)}</b></div>
        <div><small>Já pago</small><b class="verde">${dinheiro(c.pago)}</b></div>
        <div><small>Falta pagar</small><b class="vermelho">${dinheiro(c.saldo)}</b></div>
      </div>
      ${camposPagamento(c.saldo)}`,
    aoSalvar: async dados => {
      const r = await api("POST", `/api/consultas/${id}/pagamento`, dados);
      aviso(`Recebido: ${r.descricao}.` + (r.falta > 0 ? ` Ainda falta ${dinheiro(r.falta)}.` : " Consulta quitada!"));
      atualizarPagina();
    },
  });
  ligarCamposPagamento();
}

async function concluirConsulta(id) {
  await carregarBase();
  const c = await buscarConsulta(id);
  const proc = procedimentos.find(p => p.id === c.procedimento_id);
  const itens = proc?.produtos || [];
  const listaItens = itens.length
    ? `<p style="margin:14px 0 6px">Estes produtos vão sair do estoque automaticamente:</p>
       <div class="chips">${itens.map(i => `<span class="chip">${num(i.quantidade)} ${esc(i.unidade)} · ${esc(i.nome)}</span>`).join("")}</div>`
    : `<p class="mudo" style="margin:14px 0 0">Este procedimento não tem produtos cadastrados, então nada sai do estoque.</p>`;
  const temSaldo = c.saldo > 0;
  abrirModal({
    titulo: "Concluir atendimento", botao: "Concluir atendimento", classeBotao: "verde",
    corpo: `
      <p style="margin:0;line-height:1.6"><b>${esc(c.paciente)}</b> · ${esc(c.procedimento)} com ${esc(c.medico)} · ${dataHoraBR(c.data_hora)}</p>
      ${listaItens}
      <h4 class="secao-modal">${ic("dinheiro")} Pagamento</h4>
      ${c.valor === 0 ? `<p class="mudo" style="margin:0">Esta consulta está sem valor. Se for cobrada, edite a consulta e informe o valor antes de concluir.</p>`
        : !temSaldo ? `<p style="margin:0"><span class="etiqueta realizada">Pago</span> O valor de ${dinheiro(c.valor)} já foi pago.</p>`
        : `<div class="caixa-valores">
             <div><small>Valor</small><b>${dinheiro(c.valor)}</b></div>
             ${c.pago > 0 ? `<div><small>Já pago</small><b class="verde">${dinheiro(c.pago)}</b></div>` : ""}
             <div><small>Falta pagar</small><b class="vermelho">${dinheiro(c.saldo)}</b></div>
           </div>
           <div class="opcoes-pagar">
             <label class="check"><input type="radio" name="quando" value="agora" checked> Receber agora</label>
             <label class="check"><input type="radio" name="quando" value="depois"> Paciente vai pagar depois</label>
           </div>
           <div id="blocoPagamento">${camposPagamento(c.saldo)}</div>`}`,
    aoSalvar: async (dados) => {
      const corpo = { status: "realizada" };
      if (temSaldo && c.valor > 0 && dados.quando === "agora") {
        corpo.pagamento = { forma: dados.forma, parcelas: dados.parcelas, valor: dados.valor, observacao: dados.observacao };
      }
      const r = await api("POST", `/api/consultas/${id}/status`, corpo);
      const partes = ["Atendimento concluído."];
      if (r.pagamento) partes.push(`Recebido: ${r.pagamento.descricao}.` + (r.pagamento.falta > 0 ? ` Falta ${dinheiro(r.pagamento.falta)}.` : ""));
      else if (temSaldo && c.valor > 0) partes.push(`${dinheiro(c.saldo)} ficou a receber.`);
      if (r.baixados.length) partes.push(`Estoque: ${r.baixados.join(", ")}.`);
      aviso(partes.join(" "));
      atualizarPagina();
    },
  });
  if (temSaldo && c.valor > 0) {
    ligarCamposPagamento();
    document.querySelectorAll('input[name="quando"]').forEach(r => r.onchange = () => {
      const agora = document.querySelector('input[name="quando"]:checked').value === "agora";
      document.getElementById("blocoPagamento").hidden = !agora;
      document.querySelectorAll("#blocoPagamento input, #blocoPagamento select").forEach(el => el.disabled = !agora);
    });
  }
}

function estornarPagamento(pagamentoId, consultaId) {
  abrirModal({
    titulo: "Estornar pagamento", botao: "Estornar", classeBotao: "perigo",
    corpo: `<p style="margin:0 0 14px;line-height:1.6">O pagamento fica marcado como <b>estornado</b> (não é apagado) e o valor volta a ficar a receber.
              Use quando o pagamento foi lançado errado ou devolvido ao paciente.</p>
            <label class="campo"><span>Motivo</span><input name="motivo" placeholder="ex.: lançado em duplicidade"></label>`,
    aoSalvar: async dados => {
      await api("POST", `/api/pagamentos/${pagamentoId}/estornar`, dados);
      aviso("Pagamento estornado.");
      atualizarPagina();
    },
  });
}

async function cancelarConsulta(id) {
  const c = await buscarConsulta(id);
  confirmar("Cancelar consulta",
    `Cancelar a consulta de <b>${esc(c.paciente)}</b> em ${dataHoraBR(c.data_hora)}? O horário fica livre para outro paciente.`,
    "Cancelar consulta",
    async () => {
      await api("POST", `/api/consultas/${id}/status`, { status: "cancelada" });
      aviso("Consulta cancelada.");
      atualizarPagina();
    });
}

// ===========================================================================
// 6. Lembretes 24h
// ===========================================================================

/** Número no formato do WhatsApp: 55 + DDD + número, só dígitos. */
function numeroWhatsApp(telefone) {
  const d = String(telefone || "").replace(/\D/g, "");
  if (d.length === 10 || d.length === 11) return "55" + d;   // sem o 55 do Brasil
  if ((d.length === 12 || d.length === 13) && d.startsWith("55")) return d;
  return null;                                                // número incompleto
}

/** Mensagem de lembrete pronta, com os dados da consulta. */
function mensagemLembrete(c) {
  const primeiroNome = c.paciente.split(" ")[0];
  const d = paraData(c.data_hora);
  const amanha = new Date(); amanha.setDate(amanha.getDate() + 1);
  const quando = isoDia(d) === isoDia(new Date()) ? "hoje"
               : isoDia(d) === isoDia(amanha) ? "amanhã" : DIAS[d.getDay()];
  return `Olá, ${primeiroNome}! Aqui é da ${NOME_CLINICA}. 😊\n\n` +
    `Passando para lembrar da sua consulta de *${c.procedimento}* com ${c.medico}, ` +
    `${quando} (${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}) às *${hora(c.data_hora)}*.\n\n` +
    `Você confirma sua presença? Se precisar remarcar, é só responder esta mensagem.`;
}

/** Abre o WhatsApp (aplicativo ou WhatsApp Web) com a mensagem já escrita.
 *  Funciona por link (wa.me): não precisa instalar nada nem pagar nada. */
async function abrirWhatsApp(id) {
  const c = consultasCache[id] || alertas.find(a => a.id === id) || await buscarConsulta(id);
  const numero = numeroWhatsApp(c.telefone);
  if (!numero) return aviso("O telefone deste paciente está incompleto. Corrija em Pacientes (DDD + número).", true);
  window.open(`https://wa.me/${numero}?text=${encodeURIComponent(mensagemLembrete(c))}`, "_blank");
  aviso("WhatsApp aberto com a mensagem pronta. Depois de enviar, clique em Já contatei.");
}
let alertasConhecidos = null;

function bip() {  // som curto para chamar a atenção do recepcionista
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.18].forEach(t => {
      const osc = ctx.createOscillator(), g = ctx.createGain();
      osc.frequency.value = 880; g.gain.value = 0.15;
      osc.connect(g); g.connect(ctx.destination);
      osc.start(ctx.currentTime + t); osc.stop(ctx.currentTime + t + 0.12);
    });
  } catch (e) { }
}

async function carregarAlertas() {
  alertas = await api("GET", "/api/alertas");
  const n = alertas.length;
  const sino = document.getElementById("sino");
  const ponto = document.getElementById("pontoSino");
  const contador = document.getElementById("contadorMenu");
  ponto.hidden = contador.hidden = !n;
  ponto.textContent = contador.textContent = n;
  document.getElementById("faixa").classList.toggle("visivel", n > 0 && paginaAtual !== "lembretes");
  document.getElementById("textoFaixa").textContent =
    `${n} paciente(s) com consulta nas próximas 24 horas ainda não foram avisados.`;

  // novo alerta apareceu? sino balança e toca um bipe
  const ids = new Set(alertas.map(a => a.id));
  if (alertasConhecidos && alertas.some(a => !alertasConhecidos.has(a.id))) {
    bip();
    sino.classList.remove("tocando"); void sino.offsetWidth; sino.classList.add("tocando");
  }
  alertasConhecidos = ids;
}

async function carregarLembretes() {
  await carregarAlertas();
  document.getElementById("faixa").classList.remove("visivel");
  subtitulo(alertas.length ? `${alertas.length} paciente(s) para avisar` : "Tudo em dia");
  document.getElementById("listaLembretes").innerHTML = alertas.length
    ? `<div class="lembretes">${alertas.map(c => `
        <div class="lembrete">
          <div class="lembrete-topo"><h3>${esc(c.paciente)}</h3><span class="quando">${quandoFalta(c.data_hora)}</span></div>
          ${c.telefone
            ? `<a class="telefone" href="tel:${esc(c.telefone.replace(/\D/g, ""))}">${ic("telefone")} ${esc(formatarTelefone(c.telefone))}</a>`
            : `<span class="etiqueta pendente">Sem telefone cadastrado</span>`}
          <dl>
            <dt>Quando</dt><dd>${dataExtenso(c.data_hora)}, ${hora(c.data_hora)}</dd>
            <dt>Procedimento</dt><dd>${esc(c.procedimento)} (${c.duracao_min} min)</dd>
            <dt>Médico</dt><dd>${esc(c.medico)}</dd>
            <dt>Endereço</dt><dd>${esc(c.endereco)}</dd>
          </dl>
          <div class="lembrete-acoes">
            ${c.telefone ? `<button class="btn whatsapp" title="Enviar lembrete pelo WhatsApp" onclick="abrirWhatsApp(${c.id})">${ic("whatsapp")} WhatsApp</button>` : ""}
            <button class="btn verde" onclick="marcarContatado(${c.id})">${ic("ok")} Já contatei</button>
            <div class="acoes" style="margin-left:auto">
              ${botaoIcone("editar", "Remarcar", `modalConsulta(${c.id})`)}
              ${botaoIcone("x", "Paciente cancelou", `cancelarConsulta(${c.id})`, "vermelho")}
            </div>
          </div>
        </div>`).join("")}</div>`
    : `<div class="cartao">${vazio("Nenhum paciente para contatar agora. Assim que uma consulta entrar nas próximas 24 horas, ela aparece aqui.", "check")}</div>`;
}

async function marcarContatado(id) {
  try {
    await api("POST", `/api/consultas/${id}/contatado`);
    aviso("Lembrete registrado.");
    atualizarPagina();
  } catch (e) { aviso(e.message, true); }
}

// ===========================================================================
// 7. Pacientes
// ===========================================================================
document.getElementById("buscaPaciente").oninput = () => desenharPacientes();

async function carregarPacientes() {
  await carregarBase();
  desenharPacientes();
}

function desenharPacientes() {
  const busca = document.getElementById("buscaPaciente").value.toLowerCase().trim();
  const digitos = busca.replace(/\D/g, "");
  const lista = pacientes.filter(p => !busca || p.nome.toLowerCase().includes(busca) ||
    (digitos && ((p.cpf || "").includes(digitos) || (p.telefone || "").replace(/\D/g, "").includes(digitos))));
  document.getElementById("totalPacientes").textContent = `${lista.length} de ${pacientes.length}`;
  subtitulo(`${pacientes.length} paciente(s) cadastrado(s)`);
  document.getElementById("tabelaPacientes").innerHTML = tabela(
    ["Paciente", "Telefone", "Endereço", "Consultas", { t: "", classe: "num" }],
    lista.map(p => `<tr>
      <td><div style="display:flex;gap:12px;align-items:center"><div class="avatar" style="width:34px;height:34px;font-size:13px">${esc(iniciais(p.nome))}</div>
        <div><span class="nome">${esc(p.nome)}</span><br><small>${p.cpf ? "CPF " + formatarCpf(p.cpf) : '<span class="etiqueta repor">CPF não informado</span>'}</small></div></div></td>
      <td>${p.telefone ? esc(formatarTelefone(p.telefone)) : '<span class="mudo">—</span>'}</td>
      <td style="max-width:260px">${esc(p.endereco)}</td>
      <td>${p.total_consultas}<br><small>${p.ultima_visita ? "última: " + dataCurta(p.ultima_visita) : "nenhuma realizada"}</small></td>
      <td><div class="acoes">
        ${botaoIcone("calendario", "Agendar consulta", `modalConsulta(undefined, ${p.id})`)}
        ${botaoIcone("lista", "Ver consultas", `consultasDoPaciente(${p.id})`)}
        ${botaoIcone("editar", "Editar", `modalPaciente(${p.id})`)}
        ${botaoIcone("lixo", "Excluir", `excluirPaciente(${p.id})`, "vermelho")}
      </div></td></tr>`),
    busca ? "Nenhum paciente encontrado com essa busca." : "Nenhum paciente cadastrado ainda."
  );
}

function modalPaciente(id, depois) {
  const p = id ? pacientes.find(x => x.id === id) : {};
  abrirModal({
    titulo: id ? "Editar paciente" : "Novo paciente",
    botao: id ? "Salvar alterações" : "Cadastrar",
    corpo: `
      <div class="form-grade">
        <label class="campo inteiro"><span>Nome completo <em>*</em></span><input name="nome" value="${esc(p.nome || "")}" required></label>
        <label class="campo"><span>CPF <em>*</em></span><input name="cpf" id="campoCpf" value="${formatarCpf(p.cpf || "")}" placeholder="000.000.000-00" maxlength="14" inputmode="numeric" required></label>
        <label class="campo"><span>Telefone</span><input name="telefone" id="campoTel" value="${esc(formatarTelefone(p.telefone || ""))}" placeholder="(11) 99999-9999" inputmode="tel"></label>
        <label class="campo inteiro"><span>Endereço <em>*</em></span><input name="endereco" value="${esc(p.endereco || "")}" placeholder="Rua, número, bairro, cidade" required></label>
      </div>`,
    aoSalvar: async dados => {
      const r = await api("POST", id ? `/api/pacientes/${id}/editar` : "/api/pacientes", dados);
      aviso(id ? "Paciente atualizado." : "Paciente cadastrado!");
      await carregarBase();
      if (depois) setTimeout(() => depois(r.id), 50);
      else atualizarPagina();
    },
  });
  // coloca pontos e traços enquanto digita
  document.getElementById("campoCpf").oninput = ev => ev.target.value = formatarCpf(ev.target.value);
  document.getElementById("campoTel").oninput = ev => ev.target.value = formatarTelefone(ev.target.value);
}

function excluirPaciente(id) {
  const p = pacientes.find(x => x.id === id);
  confirmar("Excluir paciente", `Excluir <b>${esc(p.nome)}</b>? Esta ação não pode ser desfeita.
    ${p.total_consultas ? "<br><br>⚠ Este paciente tem consultas registradas, então o sistema não vai permitir a exclusão." : ""}`,
    "Excluir", async () => {
      await api("POST", `/api/pacientes/${id}/excluir`);
      aviso("Paciente excluído.");
      carregarPacientes();
    });
}

async function consultasDoPaciente(id) {
  const p = pacientes.find(x => x.id === id);
  const lista = await api("GET", `/api/consultas?paciente_id=${id}`);
  abrirModal({
    titulo: `Consultas de ${p.nome}`, largo: true, soFechar: true,
    corpo: `<div class="tabela-wrap">${tabela(["Data e hora", "Procedimento", "Médico", "Status", { t: "Valor", classe: "num" }, ""],
      lista.slice().reverse().map(c => `<tr class="${c.status === "cancelada" ? "apagada" : ""}">
        <td>${dataHoraBR(c.data_hora)}</td><td>${esc(c.procedimento)}</td><td>${esc(c.medico)}</td><td>${etiqueta(c.status)}</td>
        <td class="num" style="white-space:nowrap">${c.valor ? dinheiro(c.valor) : "—"}<br>${etiquetaPagamento(c)}</td>
        <td>${botaoIcone("lista", "Detalhes e pagamentos", `detalhesConsulta(${c.id})`)}</td></tr>`),
      "Este paciente ainda não tem consultas.")}</div>`,
  });
}

// ===========================================================================
// 8. Estoque
// ===========================================================================
document.getElementById("buscaProduto").oninput = () => desenharEstoque();
document.getElementById("soRepor").onchange = () => desenharEstoque();

function atualizarContadorEstoque() {
  const n = produtos.filter(p => p.abaixo_minimo).length;
  const el = document.getElementById("contadorEstoque");
  el.hidden = !n; el.textContent = n;
  el.style.background = "#d08a1f";
}

async function carregarEstoque() {
  await carregarBase();
  desenharEstoque();
}

function desenharEstoque() {
  const busca = document.getElementById("buscaProduto").value.toLowerCase();
  const soRepor = document.getElementById("soRepor").checked;
  const lista = produtos.filter(p => p.nome.toLowerCase().includes(busca) && (!soRepor || p.abaixo_minimo));
  const repor = produtos.filter(p => p.abaixo_minimo).length;
  subtitulo(`${produtos.length} produto(s) · ${repor} para repor`);
  document.getElementById("tabelaProdutos").innerHTML = tabela(
    ["Produto", "Em estoque", "Mínimo", "Situação", { t: "", classe: "num" }],
    lista.map(p => {
      const ref = Math.max(p.estoque_minimo * 3, p.quantidade, 1);   // barra: quanto tem em relação a 3x o mínimo
      return `<tr>
        <td><span class="nome">${esc(p.nome)}</span></td>
        <td><b>${num(p.quantidade)}</b> ${esc(p.unidade)}
          <span class="barra-estoque" title="${num(p.quantidade)} de ${num(ref)}"><i class="${p.abaixo_minimo ? "baixo" : ""}" style="width:${Math.min(100, p.quantidade / ref * 100)}%"></i></span></td>
        <td>${num(p.estoque_minimo)} ${esc(p.unidade)}</td>
        <td>${p.abaixo_minimo ? '<span class="etiqueta repor">Repor</span>' : '<span class="etiqueta realizada">OK</span>'}</td>
        <td><div class="acoes">
          <button class="btn pequeno" onclick="modalMovimento(${p.id}, 'entrada')">${ic("mais")} Entrada</button>
          <button class="btn pequeno" onclick="modalMovimento(${p.id}, 'saida')">${ic("menos")} Saída</button>
          ${botaoIcone("relogio", "Histórico do produto", `historicoProduto(${p.id})`)}
          ${botaoIcone("editar", "Editar", `modalProduto(${p.id})`)}
          ${botaoIcone("lixo", "Excluir", `excluirProduto(${p.id})`, "vermelho")}
        </div></td></tr>`;
    }),
    soRepor ? "Nenhum produto abaixo do mínimo. 👍" : "Nenhum produto cadastrado ainda."
  );
}

const UNIDADES = ["un", "ml", "g", "caixa", "frasco", "ampola", "seringa", "par"];

function modalProduto(id) {
  const p = id ? produtos.find(x => x.id === id) : { unidade: "un" };
  abrirModal({
    titulo: id ? "Editar produto" : "Novo produto",
    botao: id ? "Salvar alterações" : "Cadastrar",
    corpo: `
      <div class="form-grade">
        <label class="campo inteiro"><span>Nome do produto <em>*</em></span><input name="nome" value="${esc(p.nome || "")}" required></label>
        <label class="campo"><span>Unidade</span><select name="unidade">${UNIDADES.map(u => `<option ${u === p.unidade ? "selected" : ""}>${u}</option>`).join("")}</select></label>
        <label class="campo"><span>Estoque mínimo</span><input type="number" name="estoque_minimo" min="0" step="any" value="${p.estoque_minimo ?? 0}"></label>
        ${id ? `<p class="mudo inteiro" style="margin:0">A quantidade em estoque muda pelos botões <b>Entrada</b> e <b>Saída</b>, para o histórico ficar sempre correto.</p>`
             : `<label class="campo inteiro"><span>Quantidade inicial</span><input type="number" name="quantidade" min="0" step="any" value="0"></label>`}
      </div>`,
    aoSalvar: async dados => {
      await api("POST", id ? `/api/produtos/${id}/editar` : "/api/produtos", dados);
      aviso(id ? "Produto atualizado." : "Produto cadastrado!");
      atualizarPagina();
    },
  });
}

function modalMovimento(id, tipo) {
  const p = produtos.find(x => x.id === id);
  abrirModal({
    titulo: `${tipo === "entrada" ? "Entrada" : "Saída"} · ${p.nome}`,
    botao: tipo === "entrada" ? "Registrar entrada" : "Registrar saída",
    classeBotao: tipo === "entrada" ? "verde" : "primario",
    corpo: `
      <p style="margin:0 0 14px">Em estoque agora: <b>${num(p.quantidade)} ${esc(p.unidade)}</b></p>
      <div class="form-grade">
        <label class="campo"><span>Quantidade (${esc(p.unidade)}) <em>*</em></span><input type="number" name="quantidade" min="0" step="any" required></label>
        <label class="campo"><span>Observação</span><input name="observacao" placeholder="${tipo === "entrada" ? "ex.: nota fiscal 1234" : "ex.: produto vencido"}"></label>
      </div>`,
    aoSalvar: async dados => {
      await api("POST", `/api/produtos/${id}/movimentar`, { ...dados, tipo });
      aviso(tipo === "entrada" ? "Entrada registrada." : "Saída registrada.");
      atualizarPagina();
    },
  });
}

async function historicoProduto(id) {
  const p = produtos.find(x => x.id === id);
  const lista = await api("GET", `/api/produtos/${id}/movimentacoes`);
  abrirModal({
    titulo: `Histórico · ${p.nome}`, largo: true, soFechar: true,
    corpo: `<div class="tabela-wrap">${tabela(["Data", "Tipo", { t: "Quantidade", classe: "num" }, "Observação", "Por"],
      lista.map(m => `<tr><td>${dataHoraBR(m.data_hora)}</td>
        <td>${m.tipo === "entrada" ? '<span class="etiqueta realizada">Entrada</span>' : '<span class="etiqueta repor">Saída</span>'}</td>
        <td class="num">${m.tipo === "entrada" ? "+" : "−"}${num(m.quantidade)} ${esc(p.unidade)}</td>
        <td>${esc(m.observacao || "")}</td><td><small>${esc(m.usuario || "—")}</small></td></tr>`),
      "Nenhuma movimentação ainda.")}</div>`,
  });
}

function excluirProduto(id) {
  const p = produtos.find(x => x.id === id);
  confirmar("Excluir produto", `Excluir <b>${esc(p.nome)}</b> e todo o histórico de entradas e saídas dele?`, "Excluir", async () => {
    await api("POST", `/api/produtos/${id}/excluir`);
    aviso("Produto excluído.");
    carregarEstoque();
  });
}

// ===========================================================================
// 9. Médicos e procedimentos
// ===========================================================================
async function carregarCadastros() {
  await carregarBase();
  subtitulo(`${medicos.length} médico(s) · ${procedimentos.length} procedimento(s)`);
  document.getElementById("tabelaMedicos").innerHTML = tabela(
    ["Médico", "Consultas", { t: "", classe: "num" }],
    medicos.map(m => `<tr>
      <td><span class="nome">${esc(m.nome)}</span><br><small>${esc(m.especialidade || "Sem especialidade")}</small></td>
      <td>${m.total_consultas}</td>
      <td><div class="acoes">${botaoIcone("editar", "Editar", `modalMedico(${m.id})`)}${botaoIcone("lixo", "Excluir", `excluirMedico(${m.id})`, "vermelho")}</div></td></tr>`),
    "Nenhum médico cadastrado ainda.");

  document.getElementById("tabelaProcedimentos").innerHTML = tabela(
    ["Procedimento", { t: "Preço", classe: "num" }, "Produtos usados", { t: "", classe: "num" }],
    procedimentos.map(p => `<tr>
      <td><span class="nome">${esc(p.nome)}</span><br><small>${p.duracao_min} min</small></td>
      <td class="num" style="white-space:nowrap">${p.valor ? `<b>${dinheiro(p.valor)}</b>` : '<span class="etiqueta repor">Sem preço</span>'}</td>
      <td>${p.produtos.length ? `<div class="chips">${p.produtos.map(i => `<span class="chip">${num(i.quantidade)} ${esc(i.unidade)} · ${esc(i.nome)}</span>`).join("")}</div>` : '<span class="mudo">Nenhum</span>'}</td>
      <td><div class="acoes">${botaoIcone("editar", "Editar", `modalProcedimento(${p.id})`)}${botaoIcone("lixo", "Excluir", `excluirProcedimento(${p.id})`, "vermelho")}</div></td></tr>`),
    "Nenhum procedimento cadastrado ainda.");
}

function modalMedico(id) {
  const m = id ? medicos.find(x => x.id === id) : {};
  abrirModal({
    titulo: id ? "Editar médico" : "Novo médico",
    botao: id ? "Salvar alterações" : "Cadastrar",
    corpo: `<div class="form-grade">
      <label class="campo inteiro"><span>Nome <em>*</em></span><input name="nome" value="${esc(m.nome || "")}" placeholder="ex.: Dra. Ana Souza" required></label>
      <label class="campo inteiro"><span>Especialidade</span><input name="especialidade" value="${esc(m.especialidade || "")}" placeholder="ex.: Dermatologia"></label></div>`,
    aoSalvar: async dados => {
      await api("POST", id ? `/api/medicos/${id}/editar` : "/api/medicos", dados);
      aviso(id ? "Médico atualizado." : "Médico cadastrado!");
      carregarCadastros();
    },
  });
}

function excluirMedico(id) {
  const m = medicos.find(x => x.id === id);
  confirmar("Excluir médico", `Excluir <b>${esc(m.nome)}</b>?${m.total_consultas ? "<br><br>⚠ Este médico tem consultas registradas, então o sistema não vai permitir a exclusão." : ""}`,
    "Excluir", async () => {
      await api("POST", `/api/medicos/${id}/excluir`);
      aviso("Médico excluído.");
      carregarCadastros();
    });
}

function linhaProdutoProc(item = {}) {
  return `<div class="item-proc">
    <select data-produto>${opcoes(produtos, p => `${p.nome} (${p.unidade})`, item.produto_id, "Escolha o produto...")}</select>
    <input type="number" data-qtd min="0" step="any" placeholder="Qtd." value="${item.quantidade ?? ""}">
    <button type="button" class="icone-btn vermelho" title="Remover" onclick="this.parentElement.remove()">${ic("x")}</button></div>`;
}

function modalProcedimento(id) {
  const p = id ? procedimentos.find(x => x.id === id) : { duracao_min: 60, produtos: [], valor: 0 };
  abrirModal({
    titulo: id ? "Editar procedimento" : "Novo procedimento",
    botao: id ? "Salvar alterações" : "Cadastrar",
    corpo: `
      <div class="form-grade">
        <label class="campo"><span>Nome <em>*</em></span><input name="nome" value="${esc(p.nome || "")}" placeholder="ex.: Limpeza de pele" required></label>
        <label class="campo"><span>Duração (minutos) <em>*</em></span><input type="number" name="duracao_min" min="5" step="5" value="${p.duracao_min}" required></label>
        <label class="campo"><span>Preço (R$) <em>*</em></span><input type="number" name="valor" min="0" step="0.01" value="${p.valor ? p.valor.toFixed(2) : ""}" placeholder="0,00" required></label>
        <p class="mudo" style="margin:0;align-self:end">É o valor sugerido ao agendar. Mudar o preço não altera consultas já marcadas.</p>
        <div class="campo inteiro"><span>Produtos gastos em cada atendimento</span>
          ${produtos.length
            ? `<div class="itens-proc" id="itensProc">${p.produtos.map(linhaProdutoProc).join("")}</div>
               <div><button type="button" class="btn pequeno" onclick="document.getElementById('itensProc').insertAdjacentHTML('beforeend', linhaProdutoProc())">${ic("mais")} Adicionar produto</button></div>`
            : `<p class="mudo" style="margin:0">Cadastre os produtos na página <b>Estoque</b> para poder ligá-los aos procedimentos.</p>`}
        </div>
      </div>`,
    aoSalvar: async (dados, form) => {
      dados.produtos = [...form.querySelectorAll(".item-proc")].map(l => ({
        produto_id: l.querySelector("[data-produto]").value,
        quantidade: l.querySelector("[data-qtd]").value,
      })).filter(i => i.produto_id);
      await api("POST", id ? `/api/procedimentos/${id}/editar` : "/api/procedimentos", dados);
      aviso(id ? "Procedimento atualizado." : "Procedimento cadastrado!");
      carregarCadastros();
    },
  });
}

function excluirProcedimento(id) {
  const p = procedimentos.find(x => x.id === id);
  confirmar("Excluir procedimento", `Excluir <b>${esc(p.nome)}</b>?`, "Excluir", async () => {
    await api("POST", `/api/procedimentos/${id}/excluir`);
    aviso("Procedimento excluído.");
    carregarCadastros();
  });
}

// ===========================================================================
// 10. Relatórios
// ===========================================================================
const mesRelatorio = document.getElementById("mesRelatorio");
mesRelatorio.value = isoDia(new Date()).slice(0, 7);
mesRelatorio.onchange = () => carregarRelatorio();

/** Gráfico de barras horizontal, uma cor só (uma série). */
function barras(lista, rotulo, valor, sufixo = () => "", formatar = num) {
  if (!lista.length) return vazio("Sem dados neste mês.", "grafico");
  const max = Math.max(...lista.map(valor), 1);
  return `<div class="barras ${formatar === dinheiro ? "largo" : ""}">${lista.map(x => `
    <div class="barra-linha" title="${esc(rotulo(x))}: ${formatar(valor(x))}${sufixo(x)}">
      <span class="rotulo">${esc(rotulo(x))}</span>
      <div class="trilho"><div class="preenchimento" style="width:${valor(x) / max * 100}%"></div></div>
      <span class="valor">${formatar(valor(x))}${sufixo(x)}</span>
    </div>`).join("")}</div>`;
}

async function carregarRelatorio() {
  const r = await api("GET", `/api/relatorios?mes=${mesRelatorio.value}`);
  const [a, m] = r.mes.split("-");
  const nomeMes = `${MESES[+m - 1]} de ${a}`;
  subtitulo(nomeMes.replace(/^./, c => c.toUpperCase()));
  const s = r.resumo;
  const taxa = s.total ? Math.round(s.canceladas / s.total * 100) : 0;

  document.getElementById("conteudoRelatorio").innerHTML = `
    <h2 style="margin:0 0 14px;font-size:18px">Relatório de ${nomeMes}</h2>
    <div class="numeros">
      <div class="numero"><div class="icone">${ic("calendario")}</div><div><small>Consultas no mês</small><b>${s.total}</b><span class="detalhe">${s.agendadas} ainda agendada(s)</span></div></div>
      <div class="numero"><div class="icone verde">${ic("ok")}</div><div><small>Realizadas</small><b>${s.realizadas}</b></div></div>
      <div class="numero"><div class="icone vermelho">${ic("x")}</div><div><small>Canceladas</small><b>${s.canceladas}</b><span class="detalhe">${taxa}% do total</span></div></div>
      <div class="numero"><div class="icone">${ic("pessoas")}</div><div><small>Pacientes diferentes</small><b>${s.pacientes_atendidos}</b></div></div>
    </div>
    <div class="cartao">
      <div class="cartao-topo"><h2>Consultas por médico</h2></div>
      <div class="tabela-wrap">${tabela(["Médico", { t: "Agendadas", classe: "num" }, { t: "Realizadas", classe: "num" }, { t: "Canceladas", classe: "num" }, { t: "Total", classe: "num" }],
        r.por_medico.map(x => `<tr><td class="nome">${esc(x.medico)}</td><td class="num">${x.agendadas}</td>
          <td class="num"><b>${x.realizadas}</b></td><td class="num">${x.canceladas}</td><td class="num">${x.total}</td></tr>`),
        "Nenhuma consulta neste mês.")}</div>
    </div>
    <div class="grade-2">
      <div class="cartao"><div class="cartao-topo"><h2>Procedimentos mais realizados</h2><span class="sub">atendimentos</span></div>
        ${barras(r.procedimentos, x => x.nome, x => x.realizadas, () => "")}</div>
      <div class="cartao"><div class="cartao-topo"><h2>Produtos mais usados</h2><span class="sub">saídas do estoque no mês</span></div>
        <div class="tabela-wrap">${tabela(["Produto", { t: "Quantidade usada", classe: "num" }],
          r.produtos.map(x => `<tr><td class="nome">${esc(x.nome)}</td><td class="num"><b>${num(x.usado)}</b> ${esc(x.unidade)}</td></tr>`),
          "Nenhuma saída de estoque neste mês.")}</div></div>
    </div>`;
}

// ===========================================================================
// 10b. Financeiro
// ===========================================================================
const mesFinanceiro = document.getElementById("mesFinanceiro");
mesFinanceiro.value = isoDia(new Date()).slice(0, 7);
mesFinanceiro.onchange = () => carregarFinanceiro();

function atualizarContadorFinanceiro(qtd) {
  const el = document.getElementById("contadorFinanceiro");
  el.hidden = !qtd; el.textContent = qtd;
  el.style.background = "#d08a1f";
}

async function carregarFinanceiro() {
  const f = await api("GET", `/api/financeiro?mes=${mesFinanceiro.value}`);
  const [a, m] = f.mes.split("-");
  const nomeMes = `${MESES[+m - 1]} de ${a}`;
  const r = f.resumo;
  subtitulo(nomeMes.replace(/^./, c => c.toUpperCase()));
  atualizarContadorFinanceiro(f.a_receber.length);

  document.getElementById("conteudoFinanceiro").innerHTML = `
    <div class="numeros">
      <div class="numero"><div class="icone verde">${ic("dinheiro")}</div><div><small>Recebido em ${MESES[+m - 1]}</small>
        <b class="valor-grande">${dinheiro(r.recebido_mes)}</b><span class="detalhe">${r.pagamentos_mes} pagamento(s) · hoje ${dinheiro(r.recebido_hoje)}</span></div></div>
      <div class="numero"><div class="icone">${ic("grafico")}</div><div><small>Ticket médio</small>
        <b class="valor-grande">${dinheiro(r.ticket_medio)}</b><span class="detalhe">por atendimento pago no mês</span></div></div>
      <div class="numero"><div class="icone ${r.a_receber > 0 ? "laranja" : "verde"}">${ic("relogio")}</div><div><small>A receber</small>
        <b class="valor-grande">${dinheiro(r.a_receber)}</b><span class="detalhe">${f.a_receber.length} atendimento(s) já realizados</span></div></div>
      <div class="numero"><div class="icone">${ic("calendario")}</div><div><small>Previsto (agendadas)</small>
        <b class="valor-grande">${dinheiro(r.previsto)}</b><span class="detalhe">consultas daqui para frente</span></div></div>
    </div>

    ${f.a_receber.length ? `<div class="cartao">
      <div class="cartao-topo"><h2>A receber</h2><span class="sub">atendimentos realizados que ainda não foram pagos (todos os meses)</span></div>
      <div class="tabela-wrap">${tabela(["Atendimento", "Paciente", "Procedimento", { t: "Valor", classe: "num" }, { t: "Falta", classe: "num" }, { t: "", classe: "num" }],
        f.a_receber.map(c => `<tr>
          <td>${dataHoraBR(c.data_hora)}</td>
          <td><span class="nome">${esc(c.paciente)}</span><br><small>${c.telefone ? esc(formatarTelefone(c.telefone)) : "sem telefone"}</small></td>
          <td>${esc(c.procedimento)}<br><small>${esc(c.medico)}</small></td>
          <td class="num">${dinheiro(c.valor)}</td>
          <td class="num"><b style="color:var(--perigo)">${dinheiro(c.saldo)}</b></td>
          <td><div class="acoes"><button class="btn verde pequeno" onclick="modalPagamento(${c.id})">${ic("dinheiro")} Receber</button>
            ${botaoIcone("lista", "Detalhes", `detalhesConsulta(${c.id})`)}</div></td></tr>`))}</div>
    </div>` : ""}

    <div class="grade-2">
      <div class="cartao"><div class="cartao-topo"><h2>Por forma de pagamento</h2><span class="sub">recebido no mês</span></div>
        ${barras(f.por_forma, x => x.forma, x => x.total, () => "", dinheiro)}
        ${f.por_forma.length ? `<p class="mudo" style="margin:14px 0 0">${f.por_forma.map(x => `${esc(x.forma)}: ${x.quantidade} pagamento(s)`).join(" · ")}</p>` : ""}</div>
      <div class="cartao"><div class="cartao-topo"><h2>Por procedimento</h2><span class="sub">recebido no mês</span></div>
        ${barras(f.por_procedimento, x => x.nome, x => x.total, () => "", dinheiro)}</div>
    </div>

    <div class="cartao" style="margin-top:20px">
      <div class="cartao-topo"><h2>Pagamentos de ${nomeMes}</h2><span class="sub">${f.pagamentos.length} lançamento(s)</span></div>
      <div class="tabela-wrap">${tabela(["Data", "Paciente", "Procedimento", "Forma", { t: "Valor", classe: "num" }, "Recebido por", { t: "", classe: "num" }],
        f.pagamentos.map(pg => `<tr class="${pg.estornado ? "apagada" : ""}">
          <td style="white-space:nowrap">${dataHoraBR(pg.data_hora)}</td>
          <td><span class="nome">${esc(pg.paciente)}</span></td>
          <td>${esc(pg.procedimento)}</td>
          <td>${esc(pg.forma)}${pg.parcelas > 1 ? `<br><small>${pg.parcelas}x de ${dinheiro(pg.valor / pg.parcelas)}</small>` : ""}${pg.estornado ? '<br><span class="etiqueta cancelada">Estornado</span>' : ""}</td>
          <td class="num"><b>${dinheiro(pg.valor)}</b></td>
          <td><small>${esc(pg.recebido_por || "—")}</small></td>
          <td><div class="acoes">${botaoIcone("lista", "Detalhes", `detalhesConsulta(${pg.consulta_id})`)}
            ${eu.admin && !pg.estornado ? botaoIcone("x", "Estornar", `estornarPagamento(${pg.id}, ${pg.consulta_id})`, "vermelho") : ""}</div></td></tr>`),
        "Nenhum pagamento neste mês.")}</div>
    </div>`;
}

// ===========================================================================
// 11. Usuários, minha senha e histórico (auditoria)
// ===========================================================================
async function carregarUsuarios() {
  const lista = await api("GET", "/api/usuarios");
  subtitulo(`${lista.filter(u => u.ativo).length} usuário(s) ativo(s)`);
  carregarBackups().catch(e => aviso(e.message, true));
  document.getElementById("tabelaUsuarios").innerHTML = tabela(
    ["Usuário", "Login", "Perfil", "Situação", { t: "", classe: "num" }],
    lista.map(u => `<tr class="${u.ativo ? "" : "apagada"}">
      <td><div style="display:flex;gap:12px;align-items:center"><div class="avatar" style="width:34px;height:34px;font-size:13px">${esc(iniciais(u.nome))}</div>
        <span class="nome">${esc(u.nome)}</span>${u.id === eu.id ? ' <small>(você)</small>' : ""}</div></td>
      <td>${esc(u.login)}</td>
      <td>${u.admin ? '<span class="etiqueta admin">Administrador</span>' : '<span class="etiqueta agendada">Recepcionista</span>'}</td>
      <td>${u.ativo ? '<span class="etiqueta realizada">Ativo</span>' : '<span class="etiqueta cancelada">Desativado</span>'}</td>
      <td><div class="acoes">${u.id === eu.id ? "" : `
        <button class="btn pequeno" onclick="modalRedefinir(${u.id}, '${esc(u.login)}')">${ic("chave")} Redefinir senha</button>
        <button class="btn pequeno" onclick="ativarUsuario(${u.id}, ${u.ativo ? 0 : 1}, '${esc(u.login)}')">${u.ativo ? "Desativar" : "Reativar"}</button>`}
      </div></td></tr>`));
}

async function carregarBackups() {
  const b = await api("GET", "/api/backups");
  const ultimo = b.backups[0];
  document.getElementById("painelBackup").innerHTML = `
    <p style="margin:0 0 14px;line-height:1.6">
      ${ultimo ? `Último backup: <b>${dataHoraBR(ultimo.data_hora)}</b>.` : "<b>Nenhum backup feito ainda.</b>"}
      O sistema guarda as últimas <b>${b.guardados}</b> cópias na pasta:<br><code>${esc(b.pasta)}</code></p>
    <details><summary class="mudo" style="cursor:pointer">Ver cópias (${b.backups.length}) e como restaurar</summary>
      <p class="mudo" style="line-height:1.6">Para restaurar: desligue o servidor, renomeie o <code>clinica.db</code> atual (por segurança),
        copie o backup desejado para a pasta do sistema com o nome <code>clinica.db</code> e ligue o servidor de novo.</p>
      <div class="tabela-wrap">${tabela(["Arquivo", "Data", { t: "Tamanho", classe: "num" }],
        b.backups.map(x => `<tr><td><code>${esc(x.nome)}</code></td><td>${dataHoraBR(x.data_hora)}</td><td class="num">${num(x.tamanho_kb)} KB</td></tr>`),
        "Nenhuma cópia ainda.")}</div>
    </details>`;
}

async function fazerBackupAgora() {
  try {
    const r = await api("POST", "/api/backup");
    aviso("Backup criado: " + r.nome);
    carregarBackups();
  } catch (e) { aviso(e.message, true); }
}

function modalUsuario() {
  abrirModal({
    titulo: "Novo usuário", botao: "Criar usuário",
    corpo: `<div class="form-grade">
      <label class="campo inteiro"><span>Nome <em>*</em></span><input name="nome" required></label>
      <label class="campo"><span>Login <em>*</em></span><input name="login" placeholder="ex.: maria.silva" autocomplete="off" required></label>
      <label class="campo"><span>Senha inicial <em>*</em></span><input name="senha" type="password" minlength="6" autocomplete="new-password" required></label>
      <label class="check inteiro"><input type="checkbox" name="admin" value="1"> Administrador (pode criar usuários e ver o histórico)</label>
      <p class="mudo inteiro" style="margin:0">Login: 3 a 30 letras minúsculas, números, ponto, hífen ou _. Senha: mínimo 6 caracteres. A pessoa pode trocar a senha depois, no ícone de chave do menu.</p></div>`,
    aoSalvar: async dados => {
      await api("POST", "/api/usuarios", dados);
      aviso("Usuário criado!");
      carregarUsuarios();
    },
  });
}

function modalRedefinir(id, login) {
  abrirModal({
    titulo: `Redefinir senha de ${login}`, botao: "Redefinir",
    corpo: `<label class="campo"><span>Nova senha <em>*</em></span><input name="senha" type="password" minlength="6" autocomplete="new-password" required></label>
      <p class="mudo" style="margin:12px 0 0">A pessoa sai do sistema em todos os computadores e entra de novo com esta senha.</p>`,
    aoSalvar: async dados => {
      await api("POST", `/api/usuarios/${id}/senha`, dados);
      aviso("Senha redefinida.");
    },
  });
}

function ativarUsuario(id, ativo, login) {
  const acao = async () => {
    await api("POST", `/api/usuarios/${id}/ativo`, { ativo });
    aviso(ativo ? "Usuário reativado." : "Usuário desativado.");
    carregarUsuarios();
  };
  if (ativo) return acao().catch(e => aviso(e.message, true));
  confirmar("Desativar usuário", `Desativar <b>${esc(login)}</b>? A pessoa perde o acesso na hora.`, "Desativar", acao);
}

function modalMinhaSenha() {
  abrirModal({
    titulo: "Trocar minha senha", botao: "Trocar senha",
    corpo: `<div class="form-grade">
      <label class="campo inteiro"><span>Senha atual <em>*</em></span><input name="senha_atual" type="password" autocomplete="current-password" required></label>
      <label class="campo"><span>Nova senha <em>*</em></span><input name="senha_nova" type="password" minlength="6" autocomplete="new-password" required></label>
      <label class="campo"><span>Repita a nova senha <em>*</em></span><input name="repetir" type="password" autocomplete="new-password" required></label></div>`,
    aoSalvar: async dados => {
      if (dados.senha_nova !== dados.repetir) throw new Error("As senhas novas não conferem.");
      await api("POST", "/api/minha-senha", dados);
      aviso("Senha alterada! Os outros computadores onde você estava logado foram desconectados.");
    },
  });
}

async function sairDoSistema() {
  try { await api("POST", "/api/logout"); } catch (e) { }
  window.location.href = "/login.html";
}

let esperaBusca;
document.getElementById("buscaHistorico").oninput = () => { clearTimeout(esperaBusca); esperaBusca = setTimeout(carregarHistorico, 300); };
document.getElementById("dataHistorico").onchange = () => carregarHistorico();

async function carregarHistorico() {
  const p = new URLSearchParams({ busca: document.getElementById("buscaHistorico").value, data: document.getElementById("dataHistorico").value });
  const lista = await api("GET", "/api/auditoria?" + p);
  subtitulo("Quem fez o quê e quando");
  document.getElementById("tabelaHistorico").innerHTML = tabela(
    ["Quando", "Usuário", "Ação", "Detalhes"],
    lista.map(a => `<tr><td style="white-space:nowrap">${dataHoraBR(a.data_hora)}</td>
      <td style="white-space:nowrap"><b>${esc(a.usuario_nome)}</b></td><td>${esc(a.acao)}</td><td><small>${esc(a.detalhe || "")}</small></td></tr>`),
    "Nenhuma ação encontrada.");
}

// ===========================================================================
// 12. Inicialização e atualização automática
// ===========================================================================
function atualizarPagina() {
  PAGINAS[paginaAtual].carregar().catch(e => aviso(e.message, true));
  if (paginaAtual !== "lembretes" && paginaAtual !== "inicio") carregarAlertas().catch(() => { });
}

function relogio() {
  const d = new Date();
  document.getElementById("hora").textContent = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  document.getElementById("data").textContent = d.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" });
}

(async () => {
  try {
    eu = await api("GET", "/api/eu");
  } catch (e) { return; }  // sem login: api() já mandou para a tela de login
  document.getElementById("nomeUsuario").textContent = eu.nome;
  document.getElementById("perfilUsuario").textContent = eu.admin ? "Administrador" : "Recepcionista";
  document.getElementById("avatar").textContent = iniciais(eu.nome);
  document.getElementById("menuAdmin").hidden = !eu.admin;
  FORMAS = await api("GET", "/api/formas-pagamento");

  relogio();
  setInterval(relogio, 1000);
  irPara("inicio");

  // Mantém os 3 computadores sincronizados:
  // lembretes a cada 1 minuto; a página aberta a cada 30 segundos
  // (não atualiza enquanto uma janela de formulário estiver aberta).
  setInterval(() => carregarAlertas().catch(() => { }), 60 * 1000);
  setInterval(() => { if (!modalAberto && !["relatorios", "historico"].includes(paginaAtual)) atualizarPagina(); }, 30 * 1000);
})();
