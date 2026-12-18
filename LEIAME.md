# Sistema da Clínica de Estética

Programa de recepção para uma clínica de estética: agenda semanal de consultas, cadastro
de pacientes, valores e formas de pagamento com página financeira, controle de estoque com baixa automática, lembrete 24 horas antes de cada
consulta (com mensagem pronta para WhatsApp), relatórios mensais, controle de acesso com
histórico de ações, backup automático e testes automatizados.

## Requisitos

- Python 3.8 ou mais novo (https://www.python.org) **somente no computador servidor**.
- Nos outros computadores basta um navegador (Chrome, Edge, Firefox).
- Os 3 computadores precisam estar na mesma rede da clínica.
- Não é preciso instalar nenhuma biblioteca: o sistema usa só o que já vem com o Python.

## Arquivos

```
clinica\
├── servidor.py        ← o servidor (Python): regras, banco de dados e segurança
├── testes.py          ← testes automáticos (python testes.py)
├── popular_demo.py    ← dados de demonstração (python popular_demo.py)
├── LEIAME.md
├── clinica.db         ← o banco de dados (criado sozinho na primeira vez)
├── backups\           ← cópias diárias do banco (criada sozinha)
└── static\            ← as telas (precisam ficar DENTRO desta pasta)
    ├── login.html     ← tela de login
    ├── index.html     ← estrutura da tela principal
    ├── app.js         ← lógica da tela principal (JavaScript)
    └── estilo.css     ← visual (cores, fontes, layout)
```

Se faltar algum arquivo na pasta `static`, o servidor avisa no terminal assim que liga.

## Como rodar

1. Copie a pasta `clinica` para o computador que vai ser o servidor.
2. Abra o terminal nessa pasta e rode:

   ```
   python servidor.py
   ```

3. **Só na primeira vez**, o terminal pede os dados do **administrador** (nome, login e
   senha). A senha não aparece enquanto você digita, isso é normal.
4. O terminal mostra dois endereços:
   - **Neste computador:** `http://localhost:8000`
   - **Nos outros computadores:** `http://192.168.x.x:8000` (o IP desse PC na rede)
5. Abra esse endereço no navegador de cada um dos 3 computadores.

> No Windows, na primeira vez o Firewall pode perguntar se o Python pode usar a rede.
> Marque **Redes privadas** e clique em **Permitir**, senão os outros PCs não conseguem acessar.

### Os dados ficam salvos?

Sim. Tudo fica no arquivo `clinica.db`, que continua lá depois de fechar o servidor ou
desligar o computador.

**Backup automático:** com o servidor ligado, uma vez por dia ele copia o banco para a pasta
`backups` (ex.: `clinica-2026-11-25_0800.db`) e guarda as **últimas 30 cópias**, apagando as
mais antigas. O administrador também pode clicar em **Fazer backup agora** na página Usuários,
onde aparecem a data do último backup e a lista de cópias. A cópia usa a função de backup do
próprio SQLite, que é segura mesmo com o sistema em uso.

**Restaurar um backup:** desligue o servidor, renomeie o `clinica.db` atual (por segurança),
copie o backup escolhido para a pasta do sistema com o nome `clinica.db` e ligue de novo.
Vale guardar de vez em quando uma cópia da pasta `backups` num pendrive ou na nuvem, porque se
o computador estragar, os backups vão junto.
**Atualizar o sistema:** troque o `servidor.py` e a pasta `static` e mantenha o `clinica.db`.
Ao ligar, o servidor atualiza o banco sozinho (cria tabelas e colunas novas sem perder dados).

## Dados de demonstração (para a apresentação)

O script `popular_demo.py` deixa o sistema como se a clínica estivesse funcionando há 2 meses:
4 médicos com dias e turnos próprios, 10 procedimentos com preço e produtos, 14 produtos no
estoque (alguns para repor), 42 pacientes, centenas de consultas passadas (realizadas, canceladas,
pagas e a receber), consultas de hoje e das próximas 2 semanas, lembretes de 24h pendentes,
pagamentos em todas as formas, um estorno e o histórico de ações de cada recepcionista.

```
python popular_demo.py
```

- **Desligue o servidor antes** (Ctrl + C). O script pede confirmação.
- O `clinica.db` que existir **não é apagado**: é guardado como `clinica-antes-da-demo-AAAAMMDD-HHMM.db`.
  Para voltar a ele, desligue o servidor e renomeie esse arquivo para `clinica.db`.
- As datas são calculadas a partir de **agora**, então rode no dia da apresentação, de preferência
  pouco antes: o resto do dia de hoje fica com consultas para concluir ao vivo, e as de amanhã
  aparecem nos Lembretes 24h.
- Logins criados: `admin` / `admin123` (administrador), `mariana` e `pedro` / `recepcao123`
  (recepcionistas). Para mudar, edite a lista `USUARIOS` no começo do script.
- Nomes, CPFs, telefones e endereços são todos **inventados**.

## Primeiro uso

1. Entre com o administrador. Em **Usuários**, crie um login para cada recepcionista.
2. Em **Estoque**, cadastre os produtos com a quantidade inicial e o estoque mínimo.
3. Em **Médicos e procedimentos**, cadastre os médicos e os procedimentos. Em cada
   procedimento, informe o **preço** e **quais produtos ele gasta** (ex.: Botox = R$ 1.200,00,
   1 frasco de toxina + 1 par de luvas).
4. Em **Pacientes**, cadastre os pacientes (nome, CPF, telefone, endereço).
5. Na **Agenda**, clique em **+ Nova consulta**.

## Páginas

| Página | Para que serve |
|---|---|
| **Início** | Resumo do dia: consultas de hoje, lembretes pendentes, produtos para repor. |
| **Agenda** | Três formas de ver: **Semana** (grade com dias e horários, uma cor para cada situação), **Dia** (lista) e **Próximas**. Na grade, clicar num horário vazio abre o agendamento já com dia e hora; clicar numa consulta mostra os detalhes e as ações. Filtrando por médico, aparecem os horários livres dele. |
| **Lembretes 24h** | Pacientes com consulta nas próximas 24 h que ainda não foram avisados, com telefone, endereço, o botão **WhatsApp** e o botão **Já contatei**. |
| **Pacientes** | Cadastro com busca por nome, CPF ou telefone. Editar, excluir, ver as consultas do paciente e agendar direto. |
| **Estoque** | Produtos com barra de nível, aviso de **Repor**, entrada, saída, histórico de cada produto, editar e excluir. |
| **Médicos e procedimentos** | Cadastros, com o preço e a lista de produtos de cada procedimento. |
| **Financeiro** | Recebido no mês e no dia, ticket médio, **a receber** (atendimentos realizados sem pagamento, com botão Receber), previsto das consultas agendadas, totais por forma de pagamento e por procedimento, e a lista de pagamentos do mês. Botão para imprimir ou salvar em PDF. |
| **Relatórios** | Por mês: total de consultas, realizadas, canceladas, consultas por médico, procedimentos mais feitos e produtos mais usados. Botão para imprimir ou salvar em PDF. |
| **Usuários** *(admin)* | Criar usuários, redefinir senha de quem esqueceu, desativar ou reativar, e ver ou fazer backups. |
| **Histórico de ações** *(admin)* | Quem fez o quê e quando: agendamentos, cancelamentos, baixas de estoque, logins etc. |

O ícone de **chave** no canto inferior esquerdo serve para cada pessoa trocar a própria senha.

### Valores e pagamentos

- **Preço do procedimento:** é cadastrado em Médicos e procedimentos e vira o valor sugerido ao agendar.
- **Valor da consulta:** no agendamento, o campo **Valor** já vem com o preço do procedimento. Pode
  ser alterado, por exemplo para desconto. Mudar o preço de um procedimento não altera consultas já marcadas.
- **Formas de pagamento:** Dinheiro, Pix, Cartão de débito, Cartão de crédito (de 1 a 12 vezes) e
  Transferência bancária. Para mudar a lista, edite `FORMAS_PAGAMENTO` no começo do `servidor.py`.
- **Ao concluir o atendimento**, a janela já pede o pagamento: forma, parcelas e valor. Também dá para
  marcar **Paciente vai pagar depois**, e o valor fica em **A receber** no Financeiro.
- **Pagamento dividido ou sinal:** uma consulta aceita vários pagamentos (ex.: R$ 500 no Pix antes do
  dia e o resto no cartão). O sistema mostra Valor, Pago e Falta pagar, e não aceita receber mais do que falta.
- **Situação na agenda:** *Sinal de R$ X*, *Pago*, *Falta R$ X* ou *A receber*. Na agenda semanal, os
  atendimentos realizados e não pagos aparecem em laranja.
- **Estorno:** só o administrador pode estornar um pagamento (lançado errado ou devolvido). O registro
  não é apagado: fica marcado como estornado, com quem fez e quando.
- **Regras de segurança:** consulta com pagamento não pode ser cancelada sem estorno; o valor da
  consulta não pode ficar menor do que já foi pago; se o pagamento tiver erro ao concluir, nada é gravado
  (nem a conclusão, nem a baixa no estoque).
- **Centavos:** os valores são guardados em **centavos, como números inteiros** (R$ 1.200,50 = 120050).
  É a prática certa para dinheiro, porque evita os erros de arredondamento de números decimais.
- Consultas criadas antes desta versão ficam "sem valor" e não aparecem como dívida.

### Lembrete por WhatsApp

O botão **WhatsApp** (nos Lembretes, no Início, na Agenda e nos detalhes da consulta) abre o
WhatsApp Web ou o aplicativo do computador já na conversa com o paciente, com a mensagem
escrita, por exemplo:

> Olá, Maria! Aqui é da Clínica de Estética. 😊
> Passando para lembrar da sua consulta de **Botox** com Dra. Ana Souza, amanhã (26/11) às **14:00**.
> Você confirma sua presença? Se precisar remarcar, é só responder esta mensagem.

O recepcionista só confere e aperta Enviar, e depois clica em **Já contatei**. Funciona por link
(`wa.me`), sem custo e sem instalar nada. Para trocar o nome da clínica na mensagem, mude a
linha `const NOME_CLINICA = "Clínica de Estética";` no começo do `static/app.js`. O telefone
precisa ter DDD; o sistema coloca o 55 do Brasil sozinho.

## Testes automáticos

Na pasta do projeto, rode:

```
python testes.py
```

O script liga um servidor de teste com um **banco temporário** (o `clinica.db` de verdade não é
tocado), roda **45 testes** e mostra um a um, em português, o que foi verificado. No final,
`OK` quer dizer que tudo passou. Eles cobrem:

- **CPF:** dígitos verificadores, com e sem pontuação, repetido.
- **Login e segurança:** acesso sem login, senha errada, bloqueio após 5 erros, senha guardada só
  como hash, recepcionista sem acesso à área do administrador, troca de senha, desativação na hora.
- **Pacientes:** cadastrar, editar, excluir, campos obrigatórios, CPF duplicado, não excluir quem tem consulta.
- **Agenda:** agendar, não agendar no passado, conflito de horário do mesmo médico, médicos
  diferentes no mesmo horário, cancelamento liberando o horário, filtro por período.
- **Lembrete 24h:** aparece nas próximas 24 h, some depois do contato e volta se a consulta for remarcada.
- **Estoque:** entrada e saída, nunca negativo, estoque mínimo, baixa automática, falta de produto
  bloqueando a conclusão sem baixar nada, não excluir produto em uso.
- **Pagamentos:** valor vindo do procedimento, desconto, centavos sem erro, pagamento dividido,
  não receber mais que o saldo, formas e parcelas válidas, concluir com pagamento, pagamento com erro
  não concluir nem baixar estoque, pagar depois, não cancelar consulta paga, estorno só pelo
  administrador, valor não ficar abaixo do pago e soma do financeiro.
- **Relatórios, histórico e backup.**

## Requisitos do trabalho e como o sistema atende

| Requisito | Como o sistema atende |
|---|---|
| Marcar consulta com médico, procedimento, data, nome e endereço do paciente | Página Agenda. Paciente (com CPF e endereço) vem do cadastro. |
| Não marcar dois pacientes no mesmo horário com o mesmo médico | O servidor recusa horários que se sobrepõem, usando a duração do procedimento. |
| Registrar estoque | Entradas, saídas, histórico, estoque mínimo e **baixa automática**: quando a consulta é marcada como realizada, os produtos do procedimento saem do estoque. Se faltar algum, o sistema avisa e não baixa nada. |
| Alerta 24h antes da consulta | Faixa vermelha no topo, contador no sino e no menu, e um bipe quando aparece um alerta novo. Atualiza a cada minuto nos 3 computadores. Se a consulta for remarcada, o lembrete volta a ficar pendente. |
| 3 computadores ao mesmo tempo | Um servidor central com um único banco. As telas se atualizam sozinhas a cada 30 s, e as gravações passam por uma trava para dois recepcionistas não gravarem ao mesmo tempo. |
| Só pessoas cadastradas têm acesso | Tela de login. Sem login, as páginas voltam para o login e a API responde 401. Só o administrador cria usuários. |
| Pacientes sem acesso | Login obrigatório, acesso só pela rede interna e nenhuma área do paciente. |

## Segurança

- **Senhas não ficam guardadas.** O banco guarda só um hash PBKDF2-SHA256 (200 mil repetições)
  com um "sal" aleatório por usuário.
- **Sessão por cookie** `HttpOnly` e `SameSite=Strict`, válida por 12 horas.
- **Bloqueio** de 5 minutos depois de 5 senhas erradas seguidas.
- Mensagem genérica "Usuário ou senha incorretos", para não revelar quais logins existem.
- **Perfis:** Administrador (tudo + Usuários + Histórico) e Recepcionista.
- Desativar um usuário ou redefinir a senha dele encerra o acesso na hora.
- Ninguém consegue desativar a si mesmo, e o sistema não deixa desativar o último administrador.
- **Auditoria:** toda alteração fica registrada com usuário, data e hora.
- O que já tem histórico não pode ser apagado: paciente, médico ou procedimento com consultas
  não pode ser excluído; consultas não são excluídas, são canceladas.

## Arquitetura (para a apresentação)

```
 PC Recepção 1 ──┐
 PC Recepção 2 ──┼──(rede local, navegador)──►  servidor.py  ──►  clinica.db (SQLite)
 PC Recepção 3 ──┘                               (HTTP + API JSON)
```

- **Front-end:** `static/` (HTML, CSS e JavaScript puro). Conversa com o servidor por `fetch`, usando JSON.
- **Back-end:** `servidor.py` (`http.server` do Python), com controle de acesso, regras de negócio e validações.
- **Banco:** SQLite, com 11 tabelas:

```
usuarios(id, nome, login, senha_hash, sal, admin, ativo)
sessoes(token, usuario_id→usuarios, expira)
medicos(id, nome, especialidade)
procedimentos(id, nome, duracao_min, valor_centavos)
procedimento_produtos(procedimento_id→procedimentos, produto_id→produtos, quantidade)
pacientes(id, nome, cpf UNIQUE, telefone, endereco)
consultas(id, paciente_id→pacientes, medico_id→medicos, procedimento_id→procedimentos,
          data_hora, status[agendada|realizada|cancelada], contatado, observacao, criado_por→usuarios,
          valor_centavos)
pagamentos(id, consulta_id→consultas, valor_centavos, forma, parcelas, data_hora, usuario_id→usuarios,
           observacao, estornado, estornado_em, estornado_por→usuarios)
produtos(id, nome, unidade, quantidade, estoque_minimo)
movimentacoes(id, produto_id→produtos, tipo[entrada|saida], quantidade, data_hora, observacao, usuario_id→usuarios)
auditoria(id, data_hora, usuario_id, usuario_nome, acao, detalhe)
```

### Rotas da API

Todas as rotas, menos `/api/login`, exigem login. As marcadas com *(admin)* exigem administrador.

| Método | Rota | O que faz |
|---|---|---|
| POST | `/api/login` · `/api/logout` | entrar / sair |
| GET | `/api/eu` | quem está logado |
| POST | `/api/minha-senha` | trocar a própria senha |
| GET/POST | `/api/usuarios` | listar / criar usuário *(admin)* |
| POST | `/api/usuarios/{id}/ativo` · `/senha` | desativar ou reativar / redefinir senha *(admin)* |
| GET | `/api/auditoria?busca=&data=` | histórico de ações *(admin)* |
| GET/POST | `/api/medicos` · `/api/procedimentos` · `/api/pacientes` · `/api/produtos` | listar / cadastrar |
| POST | `/api/{medicos,procedimentos,pacientes,produtos}/{id}/editar` | editar |
| POST | `/api/{medicos,procedimentos,pacientes,produtos}/{id}/excluir` | excluir |
| GET | `/api/consultas?data=&de=&ate=&medico_id=&paciente_id=&status=&a_partir=` | listar consultas com filtros (`de`/`ate` = período, usado pela agenda semanal) |
| POST | `/api/consultas` · `/api/consultas/{id}/editar` | agendar / remarcar |
| POST | `/api/consultas/{id}/status` | marcar como realizada (com baixa no estoque e, opcionalmente, o pagamento) ou cancelada |
| POST | `/api/consultas/{id}/contatado` | registrar que o paciente foi avisado |
| GET | `/api/consultas/{id}` | uma consulta com valor, pago, saldo e lista de pagamentos |
| POST | `/api/consultas/{id}/pagamento` | receber pagamento (forma, parcelas, valor) |
| POST | `/api/pagamentos/{id}/estornar` | estornar pagamento *(admin)* |
| GET | `/api/formas-pagamento` | formas aceitas e parcelamento máximo |
| GET | `/api/financeiro?mes=AAAA-MM` | resumo financeiro do mês, a receber e previsto |
| GET | `/api/alertas` | consultas nas próximas 24 h ainda sem contato |
| POST | `/api/produtos/{id}/movimentar` | entrada ou saída de estoque |
| GET | `/api/produtos/{id}/movimentacoes` | histórico do produto |
| GET | `/api/relatorios?mes=AAAA-MM` | relatório do mês |
| GET | `/api/backups` | lista os backups *(admin)* |
| POST | `/api/backup` | faz um backup agora *(admin)* |
