# Live Word Search — caça-palavras automático para lives

Caça-palavras em tela cheia que roda sozinho: o servidor lê os comentários da live, valida as coordenadas
(`A1-A7`), pinta o caminho da palavra e troca de rodada automaticamente. Frontend (React + TypeScript + Tailwind)
e backend (Python + FastAPI + SQLite) ficam no mesmo projeto.

## Instalação e execução (Ubuntu)

Requisitos: **Python 3.10+** (com `python3-venv`) e **Node.js 18+** (necessário para a conexão com o TikTok, que usa
a biblioteca `tiktok-live-connector`; o `frontend/dist` já vem compilado).

```bash
sudo apt install python3 python3-venv nodejs npm   # se ainda não tiver (Node 18+)
./run.sh                                  # cria o venv, instala dependências e inicia
```

- Tela do jogo (use em tela cheia / captura no OBS): `http://localhost:8000/`
- Painel administrativo: `http://localhost:8000/#/admin`
- Outra porta: `PORT=9000 ./run.sh`
- Proteger o painel: `ADMIN_TOKEN=minhasenha ./run.sh` (o painel pedirá o token)

Os dados ficam em `data/lws.sqlite3`. Fechar ou atualizar o navegador não afeta o jogo nem a conexão com a live:
tudo roda no servidor. Se o servidor for reiniciado, a rodada, os acertos, o tempo restante e a conexão com a live
são restaurados.

## Como conectar uma transmissão (TikTok)

1. Inicie a live no TikTok (a conexão só funciona com a conta **ao vivo**).
2. Abra `http://localhost:8000/#/admin`, seção **Transmissão**.
3. Digite o `@usuario` da live e clique em **Conectar**. O estado aparece como `connecting` → `connected`.
4. Se a live cair ou a rede falhar, o serviço reconecta sozinho (espera 2 s, 4 s, 8 s … até 60 s) e registra o motivo
   nos logs. **Desconectar** interrompe e desliga a reconexão automática.

A integração usa a biblioteca Node [`tiktok-live-connector`](https://www.npmjs.com/package/tiktok-live-connector) (v2).
Como ela é Node e o backend é Python, o serviço de live inicia uma ponte (`backend/app/live/node_bridge/bridge.mjs`)
como subprocesso e lê os comentários como JSON linha a linha; se o Python parar, a ponte encerra junto. Por não ser
uma API oficial, o TikTok pode mudar ou limitar o acesso; nesses casos o erro aparece nos logs do painel e a biblioteca
precisa ser atualizada (`cd backend/app/live/node_bridge && npm update`).

> **Importante:** a conexão real com o TikTok **não foi testada** durante o desenvolvimento (o ambiente de build não
> tinha acesso à internet; a biblioteca tentou conectar e falhou por falta de rede, e o erro chegou aos logs). Foi
> verificado: carga da biblioteca, leitura dos eventos da ponte (com uma ponte falsa nos testes), propagação de erros,
> reconexão com espera progressiva, retomada da live salva e o fluxo comentário → validação (via teste manual).
> Os nomes dos campos do evento de chat foram lidos dos tipos da biblioteca v2.5, não de um comentário real.
> Faça um teste curto com uma live real antes de usar em público.

## Como jogar (espectadores)

Colunas são **letras**, linhas são **números**. Comente o início e o fim da palavra:
`A1-A7` = começa na coluna A, linha 1 e termina na coluna A, linha 7. Aceita também `a1 a7`, `A1 até A7`,
`A1:A7`, `A1->A7`. Vale em qualquer direção (horizontal, vertical, diagonal) e tanto início→fim quanto fim→início.
Respostas erradas não alteram nada; palavra já achada não conta duas vezes.

## Painel administrativo

Iniciar/pausar, nova rodada, tema, linhas × colunas, quantidade de palavras, duração, tamanho das letras,
espaçamento, intervalo entre rodadas, título, conexão da live, palavras achadas, participantes, histórico e logs.
Tamanho do tabuleiro, palavras, tema e duração valem na **próxima** rodada (ou use "Salvar e iniciar nova rodada").
O **teste manual** envia uma tentativa como se fosse um espectador e fica registrado como `[teste manual]`; não é
apresentado como comentário da live.

## Regras da rodada

- Temporizador de 30 min (configurável). Ao achar todas as palavras ou ao zerar, a rodada termina, mostra por alguns
  segundos (padrão 8 s) as palavras que faltaram em cinza e começa outra, com contadores e tempo zerados.
- Comentários recebidos antes do início da rodada atual nunca são contabilizados nela.
- Cada palavra recebe uma cor diferente; as marcações ficam até o fim da rodada.
- A lista de palavras escondidas nunca é enviada aos navegadores.

## Palavras e dicionário

Cada tema tem uma lista curada de palavras reais em português (singular, sem nomes próprios). Antes de usar, cada
palavra é conferida na API gratuita [Dicionário Aberto](https://api.dicionario-aberto.net) (sem chave), com **cache em
SQLite**; se a API estiver fora do ar, as palavras curadas são usadas direto (modo offline). No tema "Conhecimentos
gerais" também são sorteadas algumas palavras do endpoint `/random` da API quando disponível. Acentos e caracteres
especiais são removidos antes de entrar no tabuleiro; palavras com hífen ou espaço são descartadas, assim como
palavras contidas em outras (evita ocorrências duplicadas). O tabuleiro só é liberado depois de validado: cada palavra
precisa estar no caminho registrado e aparecer **exatamente uma vez** em qualquer direção.
Para adicionar temas, edite `backend/app/dictionary.py`.

> A API do Dicionário Aberto também não foi consultada de verdade durante os testes (sem internet no build); o
> caminho offline é o que foi exercitado. Se o formato de resposta da API for diferente do esperado, o sistema cai
> no modo offline sem quebrar.

## Arquitetura

```
backend/app/
  main.py          API REST, WebSocket (/ws), servidor do frontend
  engine.py        rodadas, temporizador, validação, estado, difusão em tempo real
  generator.py     geração/validação do tabuleiro (8 direções, letras de preenchimento)
  dictionary.py    temas, API de dicionário, cache, fallback offline
  coords.py        interpretação de coordenadas
  live/            serviço de monitoramento (independente da interface)
    base.py          contrato LiveProvider (adicione YouTube/Twitch aqui)
    tiktok.py        provedor TikTok (lê a ponte Node)
    node_bridge/     bridge.mjs + package.json (tiktok-live-connector)
    manager.py       dedupe, filtro de coordenadas, fila, reconexão, estado
frontend/src/      Game.tsx (tela), Board.tsx (tabuleiro), Admin.tsx (painel), useGame.ts (WebSocket)
```

O serviço de live conversa com o jogo apenas por uma fila de tentativas, então ele não depende de nenhum navegador.
Para **adicionar YouTube ou Twitch**: crie `live/youtube.py` com uma classe que herde `LiveProvider`
(`run()` chama `emit(ChatMessage(...))` para cada comentário; `stop()` encerra), registre em `PROVIDERS` em
`live/manager.py` e acrescente a opção no seletor do `Admin.tsx`.

## Testes

```bash
source .venv/bin/activate && pip install -r requirements-dev.txt
cd backend && python -m pytest -q
```

Cobrem: formatos de coordenadas; geração de tabuleiros de vários tamanhos (validade, todas as palavras presentes,
ocorrência única); uso das 8 direções; validação de tentativas nas duas ordens; cores distintas e caminho colorido;
palavra repetida; participantes; reinício automático e zeragem de contadores; descarte de comentários da rodada
anterior; temporizador (timeout, intervalo, pausa/retomada); restauração após reinício; WebSocket com dois clientes
recebendo a mesma atualização; token de administrador.

Para alterar o frontend: `cd frontend && npm install && npm run dev` (proxy para o backend na porta 8000) e
`npm run build` para gerar o `dist`.
# live-ca-a-palavras
