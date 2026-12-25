
# 🐭 Tico — Seu Companheiro Virtual com Inteligência Artificial

> Um pequeno companheiro digital, com personalidade própria, que vive na sua área de trabalho!

---

## 💜 Sobre o Tico

O Tico é um projeto open source que busca trazer uma nova experiência de companhia virtual para o computador.

Inspirado nos antigos bichinhos virtuais, o Tico vai além de um simples mascote animado. A proposta é desenvolver um companheiro digital com personalidade, memória e inteligência artificial, capaz de interagir com o usuário e acompanhar seu dia a dia no computador.

O Tico terá um jeito próprio de ser: brincalhão, curioso, às vezes apreensivo e, de vez em quando, um pouco irritado de maneira divertida.

Ele será desenvolvido para se movimentar pela tela, reagir aos cliques, conversar e lembrar de informações importantes.

## 🧠 Inteligência e personalidade

- Personalidade brincalhona, curiosa e espontânea.
- Memória para guardar informações importantes.
- Conversas por texto e futuramente por voz.
- Reações de acordo com as interações.
- Inteligência artificial integrada.

## 🐾 Funcionalidades planejadas

- Mascote animado na área de trabalho.
- Movimentos pela tela e reações aos cliques.
- Animações e expressões.
- Sistema de conversação com IA.
- Memória persistente.
- Interação por voz.
- Baixo consumo de recursos.

## 🛠️ Tecnologias

- Python 3.10+
- PySide6 (Qt) para a janela e as animações
- pytest e ruff para testes e qualidade de código
- Git e GitHub
- Inteligência artificial

## 🌎 Projeto Open Source

O Tico está sendo desenvolvido como um projeto de código aberto.

Qualquer pessoa poderá acompanhar sua evolução, estudar seu funcionamento, sugerir melhorias e contribuir com novas funcionalidades.

## 🚧 Status do projeto

**v0.8 — o Tico cuida de você!**

![Os humores do Tico](docs/estados.png)

O que já funciona:

- Janela transparente, sem borda e sempre por cima das outras.
- O Tico anda pelo "chão" da tela (logo acima da barra de tarefas), para, fica curioso quando o cursor chega perto, se espreguiça e dorme quando cansa.
- **Humor de verdade:** ele tem energia, fome, felicidade e irritação, e decide o que fazer com base nisso. Com fome, come um queijinho; muito feliz, pula de alegria; irritado, não quer brincar.
- **Hora do dia:** ele cumprimenta conforme a hora ("Bom dia!", "Boa noite!") e de madrugada fica com sono mais rápido.
- Clique nele: ele fica feliz. Clique demais, acorde ele ou atrapalhe a comida: ele fica irritado! 😤
- Arraste ele com o mouse: ao soltar, ele cai de volta no chão.
- Passe o mouse por cima para ver o humor dele (energia, fome, felicidade, irritação).
- **Conversa com IA:** clique duas vezes no Tico (ou botão direito → Conversar 💬) e escreva. Ele responde com a personalidade e o humor do momento, e a emoção da resposta aparece na animação (fica feliz, pula, resmunga...).
- **Memória:** o Tico lembra do que você conta sobre você (nome, gostos, bichos...), guarda as conversas e continua com o mesmo humor quando você abre ele de novo. Se ficou dias fechado, ele sente saudade (e fome!).
- **Companheiro:** ele lembra você de fazer pausa e beber água, percebe quando você some e volta, e fica quietinho no "não perturbe". [Veja como funciona](#-lembretes-e-não-perturbe).
- Botão direito: menu com Conversar 💬, Dar queijo 🧀, Dormir/Acordar, lembretes, Não perturbe 🤫, Configurar IA…, Memória do Tico… e Sair.

![Conversando com o Tico](docs/conversa.png)

## ☕ Lembretes e não perturbe

Tudo aqui usa frases prontas: **não chama a IA e não gasta nada**. As opções ficam no botão direito:

- **Lembrar de pausa ☕:** a cada 50 minutos de uso, por padrão. Se você sair por 5 minutos, ele entende que você já descansou e recomeça a contar.
- **Lembrar de água 💧:** a cada 60 minutos de uso, por padrão. Se os dois lembretes estiverem perto um do outro, ele junta em um só.
- **Não perturbe 🤫:** ele para de andar e não puxa assunto nem lembra de nada até você desligar. Clicar nele e conversar continuam funcionando.

Nos dois lembretes dá para trocar o intervalo ou escolher "Desligado". A opção de 1 minuto serve para testar.

![Lembretes, cochilo, boas-vindas e o menu](docs/lembretes.png)

**Sumiu e voltou:** depois de 5 minutos sem você mexer no mouse ou teclado, ele tira um cochilo. Quando você volta, ele te recebe.

**Tela cheia:** durante jogo, vídeo ou apresentação em tela cheia ele fica quieto. Se um lembrete vencer nessa hora, ele espera você sair da tela cheia.

**Privacidade:** o Tico só pergunta ao Windows *há quanto tempo* você não mexe no mouse ou teclado e *se* há algo em tela cheia. Ele nunca vê o que você digita, onde clica ou o que está na tela, e não guarda nem envia essa informação.

No Mac e no Linux os lembretes contam o tempo com o Tico aberto; perceber ausência e tela cheia só funciona no Windows por enquanto.

## 🧠 Memória e privacidade

A memória fica num arquivo só seu, em `~/.tico/memoria.sqlite3`. Ela guarda:

- **O que ele sabe de você:** frases curtas que a própria IA marca como importantes na resposta (sem chamada extra, então não gasta mais). Guarda até 50 e manda só as 15 mais recentes junto das mensagens, para gastar pouco.
- **Conversas:** o registro do que foi dito, só para você ver.
- **Humor:** energia, fome, felicidade e irritação, e quando ele foi aberto pela última vez.

Pelo botão direito → **Memória do Tico…** você vê tudo, esquece fatos específicos, apaga toda a memória ou desliga a memória.

![Memória do Tico](docs/memoria.png)

## 📥 Baixar e instalar (Windows)

1. Vá na página de [**Releases**](https://github.com/JorgeLucas2003/Tico-Amigo-Virtual/releases) e baixe o `TicoSetup-<versão>.exe`.
2. Abra o instalador. Ele não pede senha de administrador e não precisa de Python.
3. Pronto: o Tico aparece na sua área de trabalho! Dá para criar atalho e fazer ele abrir junto com o Windows.

Prefere sem instalar? Baixe o `Tico-<versão>-portatil.zip`, extraia e abra o `Tico.exe`.

> O Windows pode mostrar um aviso de "editor desconhecido" porque o instalador ainda não é assinado digitalmente. Clique em **Mais informações → Executar assim mesmo**.

A memória e as configurações ficam em `%USERPROFILE%\.tico` e continuam lá se você desinstalar e instalar de novo.

## ▶️ Como rodar pelo código

Precisa de Python 3.10 ou mais novo.

```bash
git clone https://github.com/JorgeLucas2003/Tico-Amigo-Virtual.git
cd Tico-Amigo-Virtual
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -e ".[dev]"
tico            # ou: python -m tico   ou: python src/main.py
```

### 🧠 Ligando a IA (qualquer uma!)

Sem configurar nada, o Tico funciona offline com frases prontas. Para ele conversar de verdade, clique com o botão direito → **Configurar IA…** e escolha a IA que preferir:

| IA | Precisa de chave? | Custo |
|---|---|---|
| **Anthropic (Claude)** | sim | pago (o padrão é o Haiku, o mais barato) |
| **OpenAI (ChatGPT)** | sim | pago |
| **Google Gemini** | sim | tem plano gratuito |
| **Groq** | sim | tem plano gratuito |
| **OpenRouter** | sim | vários modelos, alguns grátis |
| **DeepSeek** | sim | pago |
| **Ollama** | não | **grátis, roda no seu computador** |
| **LM Studio** | não | **grátis, roda no seu computador** |
| **Outro** | depende | qualquer serviço compatível com a API da OpenAI |

![Configurar a IA do Tico](docs/configurar-ia.png)

Na janela você escolhe a IA, digita o nome do modelo (cada provedor lista os seus no próprio site) e cola a chave. Tudo fica salvo só no seu computador, em `~/.tico/config.json`.

**IA local, grátis e privada:** instale o [Ollama](https://ollama.com/download), baixe um modelo (por exemplo `ollama pull llama3.2`), deixe o Ollama aberto e escolha "Ollama" no Tico. Nada sai do seu computador.

Para quem desenvolve com Claude: sem chave salva, o Tico também usa a variável `ANTHROPIC_API_KEY` ou o login feito com `ant auth login`.

**O Tico foi feito para gastar pouco:**

- O modelo padrão é o **Claude Haiku 5.5** (`claude-haiku-5-5`), o mais barato da Anthropic, com esforço baixo e respostas de até 2 frases. Cada mensagem custa uma fração de centavo de dólar.
- **Limite diário de gasto:** US$ 0,50 por dia por padrão (vale para a Anthropic, cujos preços o Tico conhece; nas outras IAs ele conta os tokens). Ao chegar no limite, o Tico avisa e para de chamar a IA até o dia seguinte. Dá para mudar em `"daily_limit_usd"` no `~/.tico/config.json` (0 = sem limite).
- **Contador de gasto:** a caixinha de conversa, o menu do botão direito e a dica ao passar o mouse mostram quanto foi gasto hoje e no total. Os números ficam em `~/.tico/usage.json` e são uma estimativa pela tabela de preços pública; a cobrança real aparece no painel da Anthropic.
- O histórico da conversa recomeça a cada 20 trocas, para as mensagens não ficarem cada vez mais caras.

Para trocar de modelo, edite `"model"` no `config.json` (por exemplo `claude-sonnet-5-5` ou `claude-opus-5-5`, mais caros). Nesses modelos, se a IA recusar alguma mensagem, a API tenta automaticamente outro modelo recomendado.

O uso da API é cobrado pela Anthropic na conta de quem configurou a chave.

Para rodar os testes: `pytest`. Para checar o estilo do código: `ruff check . && ruff format --check .`

### Gerar o instalador

O instalador é gerado sozinho pelo GitHub Actions (`.github/workflows/build.yml`): em todo PR que mexe no empacotamento ele gera e testa o `Tico.exe`, e quando uma tag `v*` é criada (por exemplo `v0.8.0`) ele publica o instalador na página de Releases. Para gerar na sua máquina:

```bash
pip install -e ".[build]"
python scripts/build.py          # cria dist/Tico/
iscc /DAppVersion=0.8.0 packaging\tico.iss   # (Windows, com Inno Setup) cria dist/TicoSetup-0.8.0.exe
```

## 🗂️ Estrutura do código

```
src/tico/
├── brain.py     # cérebro: estados, humor e movimento (Python puro, testável)
├── companion.py # lembretes e "sumiu e voltou" (Python puro, testável)
├── presence.py  # pergunta ao Windows há quanto tempo você não mexe no PC
├── sprite.py    # desenho do ratinho e do balão de fala (QPainter)
├── window.py    # janela transparente, mouse e loop de animação (PySide6)
├── chat.py      # conversa com a IA (Python puro, testável com cliente falso)
├── providers.py # IAs suportadas (Anthropic e compatíveis com OpenAI)
├── settings_dialog.py # janela "Configurar IA"
├── chat_window.py # caixinha de conversa
├── config.py    # configurações locais (~/.tico/config.json)
├── usage.py     # contador de gasto e limite diário da IA
├── memory.py    # memória local (SQLite): fatos, conversas e humor
├── memory_dialog.py # janela "Memória do Tico"
├── icon.py      # ícone do Tico (desenhado por código)
└── __main__.py  # ponto de entrada
tests/           # testes automáticos (pytest)
scripts/build.py # gera o programa com PyInstaller
packaging/       # instalador do Windows (Inno Setup)
```

A regra principal: **a personalidade fica no `brain.py`, sem nada de interface**. A janela só lê o estado do cérebro e desenha. Assim dá para evoluir o comportamento (e no futuro ligar IA e memória) com testes, sem abrir janela nenhuma.

## 🗺️ Próximos passos

1. **Visual:** trocar o desenho por sprites em pixel art feitos pela comunidade.
2. **Mais sistemas:** instalador para Mac e Linux.
3. **Voz:** conversar falando, como prometido no início do projeto.

## 🤝 Como contribuir

Ideias, sugestões, relatos de problemas e contribuições de código são bem-vindos! Veja o [guia de contribuição](CONTRIBUTING.md).

## 🔒 Privacidade

A privacidade é considerada desde o início. O usuário terá controle sobre as informações armazenadas e as permissões concedidas ao Tico.

Hoje: as mensagens da conversa só saem do computador quando você configura a IA, e vão direto para a API da Anthropic. A chave fica só no seu computador. A memória (fatos, conversas e humor) fica só no seu computador e pode ser apagada ou desligada a qualquer momento.

## ❤️ Nossa missão

Criar mais do que um assistente: um companheiro virtual divertido, acessível e personalizável, que evolua junto com seus usuários.

**O Tico está apenas começando — e você pode fazer parte dessa história!** 🚀

## 📄 Licença

[MIT](LICENSE): use, estude, modifique e distribua à vontade.
