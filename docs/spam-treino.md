# Treino do classificador de spam (Stalwart 1.2) — plano

> **12/12/2026 (fim do dia): o Leo desistiu do treino. Alerta `correio:spam-model` desligado; o filtro fica só com as regras.**
> Plano abaixo = histórico. As 4 amostras de spam (movidas para Junk) ficam como estão; nada mais é treinado.
> Check desligado no n8n (repo n8n-workflows 828eb88; M1 reimportado; linha `mail:spam-model` apagada de `monitor_state`;
> backup do M1 anterior em `/root/backups/n8n-m1-spam-model-20261212/M1.json`).
> Reativar: `SPAM_MODEL_CHECK = true` em `src/m1_mail.js` (n8n-workflows), `python3 build.py`, copiar `workflows/M1.json`
> para `/root/n8n-workflows/workflows/` e `bash /root/n8n-workflows/deploy.sh /root/n8n-workflows/workflows M1`; o treino
> retoma-se com `scripts/spam-treino.py` e o ponto 1 de «O que falta ao Leo».

Estado: **à espera do spam exportado do Gmail** (ver «O que falta ao Leo», ponto 1). O Leo já deu o sim
ao treino. A 12/12 foram movidas 4 mensagens para Junk (triagem abaixo); nada foi treinado nem apagado.
O script `scripts/spam-treino.py` está pronto, com dry-run por omissão.

## Triagem das Inbox a 2026-12-12 (com o sim do Leo)

- Revistas 174 mensagens na Inbox e 2 em Junk, nas 9 contas. Classificadas 4 como spam (prospeção comercial
  não pedida): 2 na conta `d` e 2 na conta `g`. Na dúvida ficou como normal: newsletters de um serviço que o
  Leo subscreveu e um pedido de airplay para a rádio.
- **Mover para Junk cria amostra de spam** (provado 12/12): `Email/set` com `mailboxIds` = Junk, feito pelo
  admin com `accountId` de outra conta, sem impersonar. `SpamTrainingSample` passou de 1/0 a 1/4 (ham/spam),
  uma amostra por mensagem, criada no momento. O servidor não pôs a keyword `$junk`.
- As 2 mensagens que já estavam em Junk na conta `c` ficaram lá. Uma é um teste de receção (falso positivo
  das regras); tirá-la de Junk criaria uma amostra ham.
- Desfazer está em `/root/backups/spam-triagem-20261212/`: `movidos.jsonl` tem conta, id, blobId,
  Message-ID e caixas de origem e destino; `samples.log` tem as contagens e os ids das amostras novas.
  Para desfazer, repor `mailboxIds` = Inbox e apagar as 4 amostras
  (`/root/.stw-cli.sh delete SpamTrainingSample --ids …`). Atenção: tirar de Junk cria amostras ham.
- Dry-run a 12/12 13:18 UTC (`--ham-account c --ham-account d --ham-before` agora): `samples now: ham=1 spam=4`,
  ham a juntar 133 (c) + 20 (d), `after: ham=154 spam=4 … NOT ENOUGH`. **Faltam 96 spam.** O ham da conta `c`
  é quase todo relatórios DMARC/TLS e alertas próprios: ham pouco variado. Não corri o `--apply`.

## Situação a 2026-12-12 (só leitura, contagens sem conteúdo)

- Stalwart `v1.2.4`. `SpamClassifier` igual ao de 27/11 (100 + 100, treino a cada 12 h).
- `SpamTrainingSample`: **1 ham, 0 spam**, as mesmas de 27/11. Em 15 dias, com a auto-aprendizagem
  ligada, não nasceu nenhuma amostra. A opção A (orgânica) sozinha não chega lá.
- Pastas das 9 contas: Inbox 173 (eram 121 a 27/11), Junk 2 (era 1). As duas mensagens em Junk estão
  na conta `c` (leo@) e chegaram lá pelas regras do filtro (`message-ingest.spam` no log de 08/12 20:15).
  Ninguém as moveu, por isso não criaram amostra. Isto bate com o doc.
- O log da 1.2.4 já mostra `spam.train-started` (11/12 16:45), a seguir a `model-not-ready`. Fica
  provado que os eventos de treino chegam ao log.
- O CLI 1.0.14 tem a variante `Task/SpamFilterMaintenance`; `maintenanceType` aceita
  `train | retrain | abort | reset | updateRules`.
- Por JMAP (`urn:stalwart:jmap`): `x:SpamTrainingSample/query|get|set`. O upload para a conta do admin
  funciona. Também funciona o `Blob/copy` de um blob de outra conta para a do admin (precisa de
  `urn:ietf:params:jmap:blob` em `using`). Testei os dois a 12/12 sem criar amostras.
  **Por ensaiar**: o `x:SpamTrainingSample/set` (create), porque cria dados de treino em produção.

## O que falta ao Leo (12/12/2026)

1. **Spam, obrigatório (~15 min).** Exportar ~120 spams recentes do Gmail. Escolhe uma via:
   - Google Takeout, só o Mail, com a etiqueta «Spam» → um `.mbox`. O script usa só as mensagens
     com `X-Gmail-Labels: Spam`.
   - Thunderbird com o Gmail por IMAP: selecionar a pasta Spam e «Guardar como» → `.eml`.

   O Gmail apaga o spam ao fim de 30 dias. Se houver menos de 100, repetir daí a umas semanas e juntar.
   Depois copiar para a VPS, para `/root/spam-treino/` (pasta sem espaços).
   O conector do Gmail não vê a pasta Spam, por isso tem de ser à mão.
   Sem isto o alerta semanal continua e o filtro fica só com as regras, como até hoje.
2. **Ham (feito pela triagem de 12/12; o Leo pode só confirmar).** No webmail, passar os olhos pelas Inbox de leo@ (conta `c`)
   e de contact@ (conta `d`), cerca de 155 mensagens no total. O que for spam vai para Junk: segundo a doc do Stalwart, isso também cria
   amostras de spam (aqui ainda não visto). Depois dizer «o resto é ham» com a hora em que acabou. Essa hora é o
   `--ham-before`; o que chegar depois dela fica de fora.
3. **Sim ao treino.** Dar o sim na sessão principal para correr o script com `--apply` e treinar.

Com isto: ham ≈ 155, spam ≥ 100. O script recusa avançar se faltar algum dos dois.

## Situação a 2026-11-27 (só leitura, histórico)

- Stalwart `v1.2.0` em produção (imagem `stalwartlabs/stalwart:v1.2.0`, `stalwart --version` = 1.2.0).
- `SpamClassifier`: modelo `FtrlFh`, `minHamSamples=100`, `minSpamSamples=100`, `trainInterval=12h`,
  `holdSamplesFor=180 dias`, `reservoirCapacity=1024`, auto-aprendizagem ligada (contactos, respostas,
  ≥ 2 hits RBL, spam traps).
- Amostras de treino (`SpamTrainingSample`): **1 ham, 0 spam**. Por isso o log diz
  `spam.model-not-ready … details = [1, 0], limit = [100, 100]` 12 h depois de cada arranque e
  `spam.model-not-found` a cada arranque (o `backup.sh` reinicia o Stalwart às 04:45 UTC).
- Correio existente: poucas contas e volume baixo. A Inbox tem ham que chegaria em potência;
  em Junk quase nada; nada recebido foi classificado como spam.

**O correio que já está nas pastas não conta.** O limite de 100 + 100 é sobre `SpamTrainingSample`,
não sobre pastas. Uma amostra nasce quando alguém move uma mensagem para Junk (spam) ou para fora de
Junk (ham), marca junk / not junk por IMAP ou JMAP, ou pela auto-aprendizagem. Também se pode criar
pela API. Mensagens que já estavam na Inbox não criam nada (documentação do Stalwart,
`spamfilter/classifier/training`).

**Conclusão: não chega para treinar.** Há ham suficiente em potência na Inbox, mas cada mensagem
teria de ser confirmada como legítima e virar amostra. Spam quase não há. Ao ritmo atual, o spam
orgânico não chega às 100 amostras em tempo útil.

## Opções (escolha do Leo)

| | Spam (faltam 100) | Ham (faltam 99) | Custo / risco |
|---|---|---|---|
| A. Orgânico | marcar como spam no webmail o que chegar | «não é spam» / mover de Junk | zero; meses ou nunca |
| B. Correio próprio | ~100 spams recentes exportados do Gmail (pasta Spam) em `.eml` | mensagens legítimas da Inbox confirmadas pelo Leo | 1 sessão; spam real e atual |
| C. Corpus público | SpamAssassin public corpus (spam antigo, 2002–2005) | como em B | rápido; spam antigo, modelo pior |
| D. Baixar `minSpamSamples` | — | — | não recomendado: modelo com poucos exemplos marca correio bom como spam |

Recomendação: **B**. Usa spam atual e é o que o filtro vai ver.

## Procedimento (B ou C) — com `scripts/spam-treino.py`

Antes:
- confirmar que o backup das 04:45 desse dia correu (`/opt/mail/logs/backup.log`, «backup done»);
- pôr o script na VPS sem mexer no resto do checkout (o `docker-compose.yml` de `/opt/mail` tem
  alterações locais): `git -C /opt/mail fetch && git -C /opt/mail checkout origin/main -- scripts/spam-treino.py`.

1. Dry-run, que só mostra contagens:
   `python3 -I /opt/mail/scripts/spam-treino.py --spam /root/spam-treino/<ficheiro.mbox ou pasta> --ham-account c --ham-account d --ham-before <hora UTC do Leo>`
   → tem de dizer `after: ham≥100 spam≥100 … ok`.
2. Com o sim do Leo: o mesmo comando com `--apply`. O script:
   - guarda `samples-antes.json` em `/root/backups/spam-treino-<ts>/`;
   - envia o spam como blob para a conta do admin;
   - copia por `Blob/copy` os blobs das mensagens ham (o correio não muda);
   - cria as amostras (`x:SpamTrainingSample/set`);
   - grava `ids-novos.txt` (a lista para desfazer) e `samples-depois.json`.
   Se algum blob falhar, sai antes de criar amostras.
3. Treinar já: `/root/.stw-cli.sh create Task/SpamFilterMaintenance --field maintenanceType=train`.
4. Verificar: `docker logs stalwart | grep -E 'spam.train-(started|completed)|spam.model-loaded'`.
   Depois o check diário do correio deixa de avisar e envia um aviso de recuperação. Salvaguarda: um
   arranque nas 24 h sem `model-not-found` também conta como modelo presente.

Desfazer:
1. `Task/SpamFilterMaintenance` com `maintenanceType=reset` (apaga o modelo).
2. Apagar só as amostras novas:
   `/root/.stw-cli.sh delete SpamTrainingSample --ids $(paste -sd, /root/backups/spam-treino-<ts>/ids-novos.txt)`.

O treino não toca no correio. Mas o correio que o modelo já tiver posto em Junk fica lá depois do
reset: tem de ser revisto e movido à mão (e mover para fora de Junk cria amostras ham).

Por confirmar no 1.º `--apply`: o create de `SpamTrainingSample` com um blob copiado e com
`accountId` de outra conta, e o efeito de `train`/`reset` (só confirmado pelo `describe`).

## Aviso enquanto não houver modelo

O check diário do correio corre todos os dias. Enquanto não houver modelo, avisa **1 vez por
semana**, e o aviso de recuperação sai no próprio dia em que o modelo aparece (`spam.model-loaded` ou
`spam.train-completed` no log, ou um arranque sem `spam.model-not-found`).
